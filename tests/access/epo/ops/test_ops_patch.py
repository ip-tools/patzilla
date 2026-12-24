# -*- coding: utf-8 -*-
from types import SimpleNamespace
from unittest.mock import Mock

import pytest
from requests.exceptions import HTTPError

from patzilla.access.epo.ops import _make_request


def make_self(use_get=False, token_expired=False, quota=None):
    """Build a minimal OPS client stub for request boundary tests."""
    fake = SimpleNamespace()
    fake.access_token = SimpleNamespace(token="token-value")
    fake.accept_type = "application/json"
    fake.request = SimpleNamespace(post=Mock(), get=Mock())
    fake._is_token_expired = Mock(return_value=token_expired)
    fake._acquire_token = Mock()
    fake._check_for_rejection = Mock(
        side_effect=lambda response: quota if quota is not None else response
    )
    return fake


def test_make_request_post_with_extra_headers():
    fake = make_self()
    fake.request.post.return_value = "raw-response"

    result = _make_request(
        fake,
        "https://ops.example/search",
        data={"q": "pn=EP666666"},
        extra_headers={"X-OPS-Range": "1-10"},
        params={"pagesize": 10},
    )

    assert result == "raw-response"
    fake.request.post.assert_called_once_with(
        "https://ops.example/search",
        data={"q": "pn=EP666666"},
        headers={
            "Accept": "application/json",
            "Content-Type": "text/plain",
            "Authorization": "Bearer token-value",
            "X-OPS-Range": "1-10",
        },
        params={"pagesize": 10},
    )
    fake.request.get.assert_not_called()
    fake._is_token_expired.assert_called_once_with("raw-response")
    fake._check_for_rejection.assert_called_once_with("raw-response")
    fake._acquire_token.assert_not_called()


def test_make_request_get_returns_quota_check_result():
    fake = make_self(quota="quota-response")
    fake.request.get.return_value = "expired-response"

    result = _make_request(
        fake,
        "https://ops.example/usage",
        data=None,
        use_get=True,
    )

    assert result == "quota-response"
    fake.request.get.assert_called_once_with(
        "https://ops.example/usage",
        data=None,
        headers={
            "Accept": "application/json",
            "Content-Type": "text/plain",
            "Authorization": "Bearer token-value",
        },
        params=None,
    )
    fake.request.post.assert_not_called()


def test_make_request_retries_once_after_expired_token():
    """Verify an expired token triggers one authenticated request retry."""
    fake = make_self(token_expired=True)
    fake.request.post.return_value = "raw-response"
    fake._make_request = lambda *args, **kwargs: _make_request(fake, *args, **kwargs)

    result = _make_request(fake, "https://ops.example/search", data={"q": "pn=EP666666"})

    assert result == "raw-response"
    fake._acquire_token.assert_called_once_with()
    fake._is_token_expired.assert_called_once_with("raw-response")
    assert fake.request.post.call_count == 2
    assert fake._check_for_rejection.call_count == 1


def test_make_request_returns_quota_rejection_response():
    response = SimpleNamespace(status_code=403, text="<fault/>")
    fake = make_self()
    fake.request.post.return_value = response
    fake._check_for_rejection.side_effect = HTTPError(
        "403 Client Error", response=response
    )

    result = _make_request(fake, "https://ops.example/search", data={"q": "pn=EP666666"})

    assert result is response


def test_make_request_propagates_quota_error_without_response():
    fake = make_self()
    fake.request.post.return_value = "raw-response"
    fake._check_for_rejection.side_effect = HTTPError("quota error")

    with pytest.raises(HTTPError):
        _make_request(fake, "https://ops.example/search", data={"q": "pn=EP666666"})
