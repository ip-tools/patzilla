# -*- coding: utf-8 -*-

# (c) 2014 Andreas Motl, Elmyra UG
"""
Generate and verify JSON Web Tokens for opaque links.

This module uses `jwcrypto` directly, after `python-jwt` was deprecated.
"""

import calendar
import json
import logging
import secrets
import time
from datetime import datetime, timedelta, timezone

from jwcrypto import jwk, jwt
from jwcrypto.common import JWException, base64url_decode, json_decode

log = logging.getLogger(__name__)

ALGORITHM = "RS256"
ALLOWED_ALGORITHMS = ["HS256", ALGORITHM, "ES256", "PS256"]
IAT_SKEW = timedelta(minutes=5)
REQUIRED_CLAIMS = ("iat", "nbf", "exp")


class JwtSigner:
    """
    Generate and verify JSON Web Tokens using `jwcrypto`.

    - https://en.wikipedia.org/wiki/JSON_Web_Token
    - https://github.com/latchset/jwcrypto
    - https://jwcrypto.readthedocs.io/
    """

    def __init__(self, key=None, ttl=None):
        self.key = key
        #self.ttl = ttl or timedelta(seconds=1)
        #self.ttl = ttl or timedelta(minutes=60)
        self.ttl = ttl or timedelta(hours=24)
        #self.ttl = ttl or timedelta(days=30 * 12 * 5)   # 5 years

    def genkey(self, keysize=1024):
        """
        Generate RSA key using jwcrypto.

        TODO: `keysize=512` would be fine, but `cryptography` doesn't allow it.
        """
        self.key = jwk.JWK.generate(kty='RSA', size=keysize)
        return self.key

    def readkey(self, pemfile):
        """
        Read RSA key using jwcrypto.
        """
        with open(pemfile, "rb") as pemfile:
            self.key = jwk.JWK.from_pem(pemfile.read())
            return self.key

    def sign(self, data, ttl=None):
        """
        Sign the given data into a JSON Web Token.

        The token contains the `data` payload, a unique token identifier, and
        the `iat`, `nbf`, and `exp` claims. The expiry time is derived from
        `ttl`, which can be a `datetime.timedelta` or a `datetime.datetime`.
        """
        # TODO: handle error conditions
        if self.key is None:
            raise ValueError("Can't sign JSON Web Token without a key")

        ttl = ttl or self.ttl
        now = datetime.now(timezone.utc)
        if isinstance(ttl, timedelta):
            expires = now + ttl
        elif isinstance(ttl, datetime):
            expires = ttl
        else:
            raise ValueError("value={}, type={} is an invalid JWT expiration date, "
                             "use `datetime.datetime` or `datetime.timedelta`".format(ttl, type(ttl)))

        claims = {
            'data': data,
            'jti': secrets.token_urlsafe(16),
            'iat': _timestamp(now),
            'nbf': _timestamp(now),
            'exp': _timestamp(expires),
        }
        token = jwt.JWT(
            header={'alg': ALGORITHM, 'typ': 'JWT'},
            claims=claims,
            algs=[ALGORITHM],
        )
        token.make_signed_token(self.key)
        return token.serialize()

    def unsign(self, token):
        """
        Verify a JSON Web Token and return its `data` payload and metadata.

        Raises `JwtExpiryError` when the token has expired, and
        `JwtVerifyError` for malformed, tampered, or otherwise invalid tokens.
        """
        token = str(token)
        header_future, payload_future = _decode_unverified(token)

        if self.key is None:
            raise JwtVerifyError({
                'location': 'JSON Web Signature',
                'name': self.__class__.__name__,
                'description': "Can't verify JSON Web Token without a key",
                'jwt_header': header_future,
                'jwt_payload': payload_future,
            })

        try:
            verified = jwt.JWT(
                jwt=token,
                key=self.key,
                algs=ALLOWED_ALGORITHMS,
                check_claims=False,
                expected_type='JWS',
            )
        except (JWException, ValueError, TypeError) as ex:
            error_payload = {
                'location': 'JSON Web Signature',
                'name': ex.__class__.__name__,
                'description': str(ex),
                'jwt_header': header_future,
                'jwt_payload': payload_future,
            }
            raise JwtVerifyError(error_payload) from ex

        header = json.loads(verified.header)
        payload = json.loads(verified.claims)

        try:
            _check_header(header)
            _check_claims(payload)
        except JwtExpiryError as ex:
            error_payload = ex.args[0]
            error_payload['jwt_header'] = header
            error_payload['jwt_expiry'] = payload['exp']
            raise
        except JwtVerifyError as ex:
            error_payload = ex.args[0]
            error_payload['jwt_header'] = header
            error_payload['jwt_payload'] = payload
            raise

        if 'data' not in payload:
            error_payload = {
                'location': 'JSON Web Token',
                'name': self.__class__.__name__,
                'description': 'No "data" attribute in payload/claims',
                'jwt_header': header,
                'jwt_payload': payload,
                }
            raise JwtVerifyError(error_payload)

        # compute metadata without payload data
        metadata = payload.copy()
        del metadata['data']

        return payload['data'], metadata


class JwtVerifyError(Exception):
    """Raised when a JSON Web Token can't be verified."""


class JwtExpiryError(Exception):
    """Raised when a JSON Web Token has expired."""


def _timestamp(value):
    """
    Convert a `datetime` to a UNIX timestamp, treating naive values as UTC.
    """
    if value.tzinfo is None:
        return calendar.timegm(value.utctimetuple())
    return int(value.timestamp())


def _decode_unverified(token):
    """
    Decode a JSON Web Token without verifying its signature.

    The unverified header and payload are used for diagnostics only.
    """
    try:
        parts = token.split('.')
        if len(parts) != 3:
            raise ValueError('invalid JWT format')
        header = json_decode(base64url_decode(parts[0]))
        payload = json_decode(base64url_decode(parts[1]))
        if not isinstance(header, dict) or not isinstance(payload, dict):
            raise ValueError('invalid JWT format')
        return header, payload
    except (JWException, TypeError, ValueError) as ex:
        raise JwtVerifyError({
            'location': 'JSON Web Signature',
            'name': ex.__class__.__name__,
            'description': str(ex),
        }) from ex


def _check_header(header):
    """
    Check that the token uses the expected JWT header.
    """
    if header.get('typ') != 'JWT':
        raise JwtVerifyError({
            'location': 'JSON Web Token',
            'name': 'JwtSigner',
            'description': 'typ header is not JWT',
        })


def _check_claims(payload):
    """
    Check the required time claims of a token.

    This mirrors the behaviour of the previous `python-jwt` implementation:
    `iat`, `nbf`, and `exp` are required, `iat` may be at most five minutes in
    the future, and `nbf` and `exp` are checked without any leeway.
    """
    now = time.time()
    for name in REQUIRED_CLAIMS:
        value = payload.get(name)
        if value is None:
            raise JwtVerifyError({
                'location': 'JSON Web Token',
                'name': 'JwtSigner',
                'description': '{} claim not present'.format(name),
            })
        if isinstance(value, bool) or not isinstance(value, (int, float)):
            raise JwtVerifyError({
                'location': 'JSON Web Token',
                'name': 'JwtSigner',
                'description': '{} claim is not a number'.format(name),
            })

    if payload['iat'] > now + IAT_SKEW.total_seconds():
        raise JwtVerifyError({
            'location': 'JSON Web Token',
            'name': 'JwtSigner',
            'description': 'issued in the future',
        })

    if payload['nbf'] > now:
        raise JwtVerifyError({
            'location': 'JSON Web Token',
            'name': 'JwtSigner',
            'description': 'not yet valid',
        })

    if payload['exp'] <= now:
        raise JwtExpiryError({
            'location': 'JSON Web Token',
            'name': 'JWTExpired',
            'description': 'expired',
        })
