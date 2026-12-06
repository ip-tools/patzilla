# -*- coding: utf-8 -*-
# (c) 2026 Andreas Motl <andreas.motl@ip-tools.org>
"""
Passwordless email magic-link authentication workflow.

Security properties:
- Tokens use 256-bit cryptographic entropy (`secrets.token_urlsafe(32)`).
- Only SHA-256 hashes are persisted in MongoDB.
- Tokens are short-lived (default: 15 minutes) and single-use via atomic MongoDB update.
- Users are provisioned in MongoDB only upon successful link verification, never on request.
- Per-email and per-IP rate limits protect against email flooding.
- Redirect targets (`came_from`) are strictly validated against open redirects.
"""
from __future__ import annotations

import datetime
import logging
import re
from dataclasses import dataclass, field
from typing import Any, Callable, Optional
from urllib.parse import quote, urlsplit

from mongoengine.errors import NotUniqueError
from mongoengine.queryset.visitor import Q

from patzilla.util.config import asbool
from patzilla.util.email.message import EmailMessage
from patzilla.util.web.identity.config import AuthSettings, is_valid_public_base_url
from patzilla.util.web.identity.session import generate_token, hash_token
from patzilla.util.web.identity.store import MagicLinkToken, User, UserHistory, ensure_utc_naive, utcnow

log = logging.getLogger(__name__)

# Practical, strict email validation regex (rejects whitespace, control chars, missing TLD).
_EMAIL_RE = re.compile(
    r"^[a-zA-Z0-9.!#$%&'*+/=?^_`{|}~-]+"
    r"@[a-zA-Z0-9](?:[a-zA-Z0-9-]{0,61}[a-zA-Z0-9])?"
    r"(?:\.[a-zA-Z0-9](?:[a-zA-Z0-9-]{0,61}[a-zA-Z0-9])?)+$"
)
_MAX_EMAIL_LENGTH = 254


# ------------------------------------------
#   Exceptions
# ------------------------------------------
class MagicLinkError(Exception):
    """Base exception for magic-link authentication failures."""

    code: str = "magic-link-error"

    def __init__(self, message: str, code: Optional[str] = None):
        super().__init__(message)
        self.message = message
        if code is not None:
            self.code = code


class InvalidEmailError(MagicLinkError):
    code = "invalid-email"


class MagicLinkDisabledError(MagicLinkError):
    code = "magic-link-disabled"


class RateLimitExceededError(MagicLinkError):
    code = "rate-limit-exceeded"


class InvalidTokenError(MagicLinkError):
    code = "invalid-token"


class ExpiredTokenError(MagicLinkError):
    code = "expired-token"


class ConsumedTokenError(MagicLinkError):
    code = "consumed-token"


class SignupDisabledError(MagicLinkError):
    code = "signup-disabled"


class UserDisabledError(MagicLinkError):
    code = "login-disabled"


class AmbiguousAccountError(MagicLinkError):
    code = "ambiguous-account"


# ------------------------------------------
#   Data structures
# ------------------------------------------
@dataclass(frozen=True)
class MagicLinkRequestResult:
    email: str
    verify_url: str
    expires_at: datetime.datetime
    delivered: bool


# ------------------------------------------
#   Validation & URL helpers
# ------------------------------------------
def normalize_email(email: Optional[str]) -> str:
    """
    Normalize and validate an email address.
    Raises `InvalidEmailError` if the address is missing or malformed.
    """
    if not isinstance(email, str):
        raise InvalidEmailError("Please provide a valid email address.")

    cleaned = email.strip().lower()
    if not cleaned or len(cleaned) > _MAX_EMAIL_LENGTH or not _EMAIL_RE.match(cleaned):
        raise InvalidEmailError("Please provide a valid email address.")

    return cleaned


def sanitize_redirect_url(came_from: Optional[str], default: str = "/") -> str:
    """
    Ensure `came_from` is a safe relative application path (prevents open redirects).
    """
    if not came_from or not isinstance(came_from, str):
        return default

    candidate = came_from.strip()
    if not candidate or any(ch in candidate for ch in ("\r", "\n", "\x00")):
        return default

    try:
        parsed = urlsplit(candidate)
    except ValueError:
        # Malformed authority, e.g. unbalanced brackets.
        return default
    if parsed.scheme or parsed.netloc:
        return default

    if not candidate.startswith("/") or candidate.startswith("//") or candidate.startswith("/\\"):
        return default

    return candidate


def build_verify_url(raw_token: str, base_url: str) -> str:
    """
    Build the full verification URL sent in the magic-link email.
    """
    base = base_url.rstrip("/")
    return f"{base}/auth/magic/verify?token={quote(raw_token, safe='')}"


def resolve_base_url(request: Any, settings: AuthSettings) -> str:
    """
    Determine the public base URL used to construct magic links.
    Requires `[auth] public_base_url`. The `Host` header is controlled by the client,
    so it must never be used to build links that are sent by email.
    """
    if not settings.public_base_url:
        raise MagicLinkError("Sign-in links cannot be sent, the public base URL is not configured.",
                             code="base-url-not-configured")
    if not is_valid_public_base_url(settings.public_base_url):
        raise MagicLinkError("Sign-in links cannot be sent, the public base URL is invalid.",
                             code="base-url-invalid")
    return settings.public_base_url


def _origin_of(url: str) -> Optional[tuple[str, str, Optional[int]]]:
    """Return the scheme, hostname, and effective port of an absolute URL."""
    try:
        parts = urlsplit(url)
        port = parts.port
    except ValueError:
        return None
    hostname = parts.hostname
    if not parts.scheme or not hostname or parts.username is not None:
        return None
    scheme = parts.scheme.lower()
    if port is None:
        port = {"http": 80, "https": 443}.get(scheme)
    return scheme, hostname.lower(), port


def to_local_path(came_from: Any, request: Any, settings: AuthSettings) -> Any:
    """
    Convert an absolute `came_from` URL pointing to this site (e.g. from a `Referer`) into a local path.
    Other values are returned unchanged and validated by `sanitize_redirect_url`.
    """
    if not came_from or not isinstance(came_from, str):
        return came_from

    candidate = came_from.strip()
    origin = _origin_of(candidate)
    if origin is None:
        return came_from

    application_url = (
        getattr(request, "application_url", "")
        or str(getattr(request, "base_url", "") or "")
    )
    own_origins = {
        item for item in (
            _origin_of(settings.public_base_url),
            _origin_of(str(application_url)),
        ) if item is not None
    }
    if origin not in own_origins:
        return came_from

    parts = urlsplit(candidate)
    path = parts.path or "/"
    return f"{path}?{parts.query}" if parts.query else path


def get_client_ip(request: Any, trusted_proxies: tuple[str, ...] = ()) -> Optional[str]:
    """
    Extract the client IP address from a request.

    The transport peer decides whether `X-Forwarded-For` is honored. It is only honored when the peer is
    a trusted proxy, then the client is the right-most address that is not a trusted proxy itself.
    """
    if request is None:
        return None
    peer = getattr(request, "remote_addr", None)
    if peer is None:
        client = getattr(request, "client", None)
        peer = getattr(client, "host", None)
    forwarded = getattr(request, "headers", {}).get("X-Forwarded-For")
    if forwarded and peer in trusted_proxies:
        hops = [hop.strip() for hop in forwarded.split(",") if hop.strip()]
        for hop in reversed(hops):
            if hop not in trusted_proxies:
                return hop
    return peer


def is_same_site_request(request: Any, settings: AuthSettings) -> bool:
    """
    Whether a state-changing request provably originates from this site (login CSRF protection).

    The check fails closed: A request is accepted only when the browser positively identifies it as
    coming from this site, by sending a matching `Origin` or `Sec-Fetch-Site: same-origin`. Requests
    carrying neither header, contradicting headers, a cross-site value, or a malformed value are rejected,
    as well as every request when `[auth] public_base_url` is not usable.

    All current browsers send `Origin` with form submissions via POST, so signing in is only refused for
    non-browser clients and legacy browsers. They need to request a new link using a current browser.
    """
    expected = _origin_of(settings.public_base_url or "")
    if expected is None or not is_valid_public_base_url(settings.public_base_url):
        return False

    headers = getattr(request, "headers", {}) or {}
    fetch_site = headers.get("Sec-Fetch-Site")
    origin = headers.get("Origin")

    if fetch_site is not None and fetch_site.strip().lower() != "same-origin":
        return False

    if origin is not None:
        # An origin is `scheme://host[:port]` only. Anything else, including `null`, is rejected.
        origin = origin.strip()
        try:
            parts = urlsplit(origin)
            if parts.path or parts.query or parts.fragment or _origin_of(origin) != expected:
                return False
        except ValueError:
            return False

    return origin is not None or fetch_site is not None


# ------------------------------------------
#   Rate limiting
# ------------------------------------------
def is_rate_limited(
    email: str,
    settings: AuthSettings,
    request_ip: Optional[str] = None,
    reserved: bool = False,
) -> bool:
    """
    Check whether magic-link requests for `email` (or `request_ip`) exceed configured limits.

    With `reserved=True`, the record of the current request is already stored and included in the
    counts. Then the limit is exceeded only above the threshold. Inserting first and counting afterwards
    keeps concurrent requests from passing the check together.
    """
    window_start = utcnow() - datetime.timedelta(seconds=settings.magic_link_rate_limit_window_seconds)

    def exceeded(count: int, limit: int) -> bool:
        return count > limit if reserved else count >= limit

    email_limit = settings.magic_link_rate_limit_count
    email_count = MagicLinkToken.objects(  # ty: ignore[unresolved-attribute]
        email=email,
        created_at__gte=window_start,
    ).count()
    if exceeded(email_count, email_limit):
        return True

    if request_ip:
        # Allow a higher threshold per IP to avoid blocking shared office NATs.
        ip_limit = email_limit * 3
        ip_count = MagicLinkToken.objects(  # ty: ignore[unresolved-attribute]
            request_ip=request_ip,
            created_at__gte=window_start,
        ).count()
        if exceeded(ip_count, ip_limit):
            return True

    return False


# ------------------------------------------
#   Email delivery
# ------------------------------------------
def _is_smtp_configured(smtp_settings: dict[str, Any]) -> bool:
    hostname = str(smtp_settings.get("hostname", "")).strip()
    if not hostname or hostname.startswith("{"):
        return False
    return True


@dataclass(frozen=True)
class MagicLinkMail:
    """
    Email delivery context: SMTP settings, and the vendor's product name and email settings.
    """

    smtp: dict = field(default_factory=dict)
    addressbook: dict = field(default_factory=dict)
    content: dict = field(default_factory=dict)
    productname: str = "PatZilla"
    development_mode: bool = True

    @classmethod
    def from_settings(cls, application_settings: Any, vendor: Any = None) -> "MagicLinkMail":
        vendor = vendor or {}
        vendor_email = vendor.get("email") or {}
        navigator = (application_settings.get("ip_navigator") if application_settings else None) or {}
        return cls(
            smtp=dict((application_settings.get("smtp") if application_settings else None) or {}),
            addressbook=dict(vendor_email.get("addressbook", {}) or {}),
            content=dict(vendor_email.get("content", {}) or {}),
            productname=vendor.get("productname", "PatZilla"),
            development_mode=asbool(navigator.get("development_mode", False)),
        )


def send_magic_link_email(
    email: str,
    verify_url: str,
    ttl_minutes: int,
    mail: Optional[MagicLinkMail] = None,
    settings: Optional[AuthSettings] = None,
) -> bool:
    """
    Send a magic-link sign-in email using PatZilla's `EmailMessage` subsystem.
    In development mode with unconfigured SMTP, logs the link instead of raising.
    """
    auth_settings = settings or AuthSettings()
    mail = mail or MagicLinkMail()
    smtp_settings = dict(mail.smtp)
    email_settings: dict[str, Any] = {"addressbook": dict(mail.addressbook), "content": dict(mail.content)}
    productname = mail.productname

    if not _is_smtp_configured(smtp_settings):
        if auth_settings.log_magic_link_in_dev and mail.development_mode:
            log.warning(
                "SMTP is not configured; logging magic link for %s (valid %d min): %s",
                email,
                ttl_minutes,
                verify_url,
            )
            return False
        raise MagicLinkError("Email delivery is not configured.", code="email-not-configured")

    email_settings["content"]["body"] = (
        "Hello,\n\n"
        f"Use the link below to sign in to {productname}:\n\n"
        "{{ message }}\n\n"
        f"This link is valid for {ttl_minutes} minutes and can only be used once.\n"
        "If you did not request this sign-in link, you can safely ignore this email."
    )

    msg = EmailMessage(smtp_settings, email_settings)
    msg.add_recipient(email)
    msg.send(
        subject=f"Sign in to {productname}",
        message=verify_url,
    )
    return True


# ------------------------------------------
#   Core workflow
# ------------------------------------------
def request_magic_link(
    email: Optional[str],
    settings: AuthSettings,
    base_url: str,
    came_from: Optional[str] = None,
    request_ip: Optional[str] = None,
    user_agent: Optional[str] = None,
    mail: Optional[MagicLinkMail] = None,
    send_mail_fn: Optional[Callable[..., bool]] = None,
) -> MagicLinkRequestResult:
    """
    Create a single-use magic-link token and dispatch it via email.
    Does not create a `User` document yet to prevent unverified account spam.
    """
    if not settings.magic_link_enabled:
        raise MagicLinkDisabledError("Magic-link authentication is currently disabled.")

    normalized_email = normalize_email(email)

    if is_rate_limited(normalized_email, settings=settings, request_ip=request_ip):
        raise RateLimitExceededError(
            "Too many sign-in links requested. Please wait a few minutes and try again."
        )

    now = utcnow()
    expires_at = now + datetime.timedelta(seconds=settings.magic_link_ttl_seconds)
    raw_token = generate_token()
    safe_came_from = sanitize_redirect_url(came_from)

    # Keep the record for the complete rate-limit window, even when the token itself expires earlier.
    purge_at = now + datetime.timedelta(
        seconds=max(settings.magic_link_ttl_seconds, settings.magic_link_rate_limit_window_seconds))

    token_doc = MagicLinkToken(
        token_hash=hash_token(raw_token),
        email=normalized_email,
        purpose="login",
        came_from=safe_came_from,
        created_at=now,
        expires_at=expires_at,
        purge_at=purge_at,
        request_ip=request_ip,
        user_agent=user_agent[:512] if user_agent else None,
    )
    # Reserve quota before delivery: store the record, then count it. Concurrent requests see each other's
    # records, so no more than the configured number of links is admitted per window.
    token_doc.save()
    if is_rate_limited(normalized_email, settings=settings, request_ip=request_ip, reserved=True):
        token_doc.delete()
        raise RateLimitExceededError(
            "Too many sign-in links requested. Please wait a few minutes and try again."
        )

    verify_url = build_verify_url(raw_token, base_url=base_url)
    ttl_minutes = max(1, round(settings.magic_link_ttl_seconds / 60))

    sender = send_mail_fn or send_magic_link_email
    try:
        delivered = sender(
            email=normalized_email,
            verify_url=verify_url,
            ttl_minutes=ttl_minutes,
            mail=mail,
            settings=settings,
        )
    except MagicLinkError:
        raise
    except Exception as ex:
        # The record stays: delivery may have succeeded despite the error.
        log.exception("Sending magic link failed: %s", ex)
        raise MagicLinkError("Sign-in link could not be sent. Please try again later.",
                             code="email-delivery-failed")

    # The link is sent at this point, so auditing must not turn a successful delivery into an error.
    try:
        existing_user = find_unique_user_by_email(normalized_email)
        if existing_user is not None:
            UserHistory(userid=existing_user.userid, action="magic-link-requested").save()
    except AmbiguousAccountError:
        pass
    except Exception:
        log.exception("Failed to record magic-link request in user history")

    return MagicLinkRequestResult(
        email=normalized_email,
        verify_url=verify_url,
        expires_at=expires_at,
        delivered=bool(delivered),
    )


def _account_query(email: str):
    """
    Accounts matching a normalized mailbox. The explicit `email` takes precedence. The legacy `username`
    is only a fallback for records without an explicit email.
    """
    return User.objects(  # ty: ignore[unresolved-attribute]
        Q(email__iexact=email) | (Q(username__iexact=email) & (Q(email=None) | Q(email="")))
    )


def find_user_by_email(email: str) -> Optional[User]:
    """
    Find an existing user by normalized `email`, see `_account_query`.
    """
    return _account_query(email).first()


def find_unique_user_by_email(email: str) -> Optional[User]:
    """
    Resolve a mailbox to exactly one account. Two accounts matching the mailbox are rejected instead of
    signing in whichever account is found first. Only a single read is used, so the result is consistent.
    """
    matches = list(_account_query(email).limit(2))
    if len(matches) > 1:
        raise AmbiguousAccountError("Sign-in is not possible for this email address, please contact support.")
    return matches[0] if matches else None


def record_login(user: User) -> None:
    """
    Record a successful magic-link sign-in. Call this only after the session has been created.
    """
    try:
        UserHistory(userid=user.userid, action="magic-link-login").save()
    except Exception:
        # The session exists already, a failing audit record must not block the sign-in.
        log.exception("Failed to record magic-link login in user history")


def inspect_magic_link_token(raw_token: Optional[str]) -> MagicLinkToken:
    """
    Read-only validation of a magic-link token for the GET confirmation page.
    Does NOT consume the token (protects against email link scanners / prefetchers).
    """
    if not raw_token or not isinstance(raw_token, str):
        raise InvalidTokenError("Sign-in link is missing or invalid.")

    token_doc = MagicLinkToken.objects(  # ty: ignore[unresolved-attribute]
        token_hash=hash_token(raw_token.strip())
    ).first()

    if token_doc is None:
        raise InvalidTokenError("This sign-in link is invalid.")

    if token_doc.consumed_at is not None:
        raise ConsumedTokenError("This sign-in link has already been used. Please request a new one.")

    if ensure_utc_naive(token_doc.expires_at) <= utcnow():
        raise ExpiredTokenError("This sign-in link has expired. Please request a new one.")

    return token_doc


def consume_magic_link(
    raw_token: Optional[str],
    settings: AuthSettings,
) -> tuple[User, str]:
    """
    Atomically consume a magic-link token and return `(user, redirect_url)`.
    Creates a verified `User` document if none exists yet and self-signup is allowed.
    """
    if not settings.magic_link_enabled:
        raise MagicLinkDisabledError("Magic-link authentication is currently disabled.")

    if not raw_token or not isinstance(raw_token, str):
        raise InvalidTokenError("Sign-in link is missing or invalid.")

    token_hash = hash_token(raw_token.strip())
    now = utcnow()

    # Atomic single-use consumption prevents race conditions and replay attacks.
    token_doc = MagicLinkToken.objects(  # ty: ignore[unresolved-attribute]
        token_hash=token_hash,
        consumed_at=None,
        expires_at__gt=now,
    ).modify(set__consumed_at=now, new=True)

    if token_doc is None:
        existing = MagicLinkToken.objects(token_hash=token_hash).first()  # ty: ignore[unresolved-attribute]
        if existing is None:
            raise InvalidTokenError("This sign-in link is invalid.")
        if existing.consumed_at is not None:
            raise ConsumedTokenError("This sign-in link has already been used. Please request a new one.")
        raise ExpiredTokenError("This sign-in link has expired. Please request a new one.")

    email = normalize_email(token_doc.email)
    user = find_unique_user_by_email(email)

    if user is not None:
        if not user.is_active:
            raise UserDisabledError("Your account is disabled. Please contact support.")

        user.email = email
        user.email_verified = True
        if not user.email_verified_at:
            user.email_verified_at = now
        user.last_login_at = now
        user.modified = now
        user.save()
    else:
        if not settings.magic_link_allow_signup:
            raise SignupDisabledError("No account found for this email address.")

        user = User(
            username=email,
            email=email,
            fullname="",
            email_verified=True,
            email_verified_at=now,
            last_login_at=now,
            status="active",
            tags=list(settings.magic_link_default_tags),
            modules=list(settings.magic_link_default_modules),
        )
        try:
            user.save()
        except NotUniqueError:

            # Handle rare concurrent creation for the same email gracefully.
            user = find_unique_user_by_email(email)
            if user is None:
                raise

            # The account may have been disabled by a concurrent writer.
            if not user.is_active:
                raise UserDisabledError("Your account is disabled. Please contact support.")

            # Verify the account loaded after a conflicting insert.
            user.email = email
            user.email_verified = True
            if not user.email_verified_at:
                user.email_verified_at = now
            user.last_login_at = now
            user.modified = now
            user.save()

        else:
            try:
                UserHistory(userid=user.userid, action="user-created").save()
            except Exception:
                log.exception("Failed to record magic-link signup in user history")

    redirect_url = sanitize_redirect_url(token_doc.came_from)
    return user, redirect_url
