import pytest

from tests.util.test_magic_link import _make_request


def test_verify_rejects_cross_site_post_before_consuming(monkeypatch):
    import patzilla.navigator.views as views

    request = _make_request(post={"token": "***REDACTED_SECRET_ASSIGNMENT***"})
    request.method = "POST"

    monkeypatch.setattr(views, "is_same_site_request", lambda request, settings: False)

    def unexpected_consume(*args, **kwargs):
        pytest.fail("A rejected request must not consume the token")

    monkeypatch.setattr(views, "consume_magic_link", unexpected_consume)

    result = views.auth_magic_verify(request)

    assert result["valid"] is False
    assert result["error_code"] == "cross-site-request"
