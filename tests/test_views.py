import pytest

import patzilla.util.web.identity.views as views
import patzilla.util.web.identity.magic_link as magic_link_module
from tests.util.web.identity.test_magic_link_core import _make_request


def test_verify_rejects_cross_site_post_before_consuming(monkeypatch):

    request = _make_request(post={"token": "***REDACTED_SECRET_ASSIGNMENT***"})
    request.method = "POST"

    monkeypatch.setattr(magic_link_module, "is_same_site_request", lambda request, settings: False)

    def unexpected_consume(*args, **kwargs):
        pytest.fail("A rejected request must not consume the token")

    monkeypatch.setattr(magic_link_module, "consume_magic_link", unexpected_consume)

    result = views.auth_magic_verify(request)

    assert result["valid"] is False
    assert result["error_code"] == "cross-site-request"
