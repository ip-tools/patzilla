import epo_ops
from requests.exceptions import HTTPError


def _make_request(self, url, data, extra_headers=None, params=None, use_get=False, is_retry=False):
    """Make an OPS request while leaving HTTP errors to downstream handling."""
    token = "Bearer {0}".format(self.access_token.token)
    headers = {
        "Accept": self.accept_type,
        "Content-Type": "text/plain",
        "Authorization": token,
    }
    headers.update(extra_headers or {})
    request_method = self.request.post
    if use_get:
        request_method = self.request.get

    response = request_method(url, data=data, headers=headers, params=params)
    if not is_retry and self._is_token_expired(response):
        self._acquire_token()
        return self._make_request(
            url,
            data,
            extra_headers,
            params=params,
            use_get=use_get,
            is_retry=True,
        )
    try:
        response = self._check_for_rejection(response)
    except HTTPError as ex:
        # Keep downstream error formatting intact. Quota and throttling
        # exceptions carry the OPS response with its full fault details.
        if ex.response is None:
            raise
        response = ex.response

    # !!! PATCH !!!
    # Let errors propagate. Don't croak on anything status >= 400.
    # response.raise_for_status()

    return response


# Monkeypatch original `epo_ops_client` not to use `response.raise_for_status()`
# by default. This enables downstream error handling.
epo_ops.Client._make_request = _make_request
