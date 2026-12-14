# -*- coding: utf-8 -*-
# (c) 2026 Andreas Motl <andreas.motl@ip-tools.org>
"""
Integration tests for opaque links, see `patzilla.navigator.opaquelinks`.
"""
import datetime

from patzilla.navigator.opaquelinks import decode_opaque_parameters
from patzilla.util.date import datetime_iso, unixtime_to_datetime


def test_opaquelinks_roundtrip(web_client):
    """
    Sign request parameters and verify the resulting token through the API.
    """
    response = web_client.post("/api/opaquelinks/token?foo=bar", json={"baz": "qux"})
    assert response.status_code == 200
    token = response.json()
    assert token.count(".") == 2

    response = web_client.post("/api/opaquelinks/token/verify", json=token)
    assert response.status_code == 200
    assert response.json() == {"baz": "qux", "foo": "bar"}


def test_opaquelinks_expired(web_client):
    """
    Decode an expired token and make sure its expiry time is reported in a
    structured format, so the frontend can render a user-friendly message.
    """
    signer = web_client.app.state.patzilla.signer
    token = signer.sign({"foo": "bar"}, ttl=datetime.datetime(2022, 1, 1))
    opaque = decode_opaque_parameters(signer, token)
    assert opaque.meta["status"] == "error"
    error = opaque.meta["errors"][0]
    assert error["location"] == "JSON Web Token"
    assert error["description"] == "expired"
    assert error["jwt_expiry"] == int(datetime.datetime(2022, 1, 1, tzinfo=datetime.timezone.utc).timestamp())
    assert error["jwt_expiry_iso"] == datetime_iso(unixtime_to_datetime(error["jwt_expiry"]))


def test_opaquelinks_invalid(web_client):
    """
    Decode an invalid token and make sure the error is reported in the same
    structured format as an expired one.
    """
    signer = web_client.app.state.patzilla.signer
    opaque = decode_opaque_parameters(signer, "invalid-token")
    assert opaque.meta["status"] == "error"
    error = opaque.meta["errors"][0]
    assert error["location"] == "JSON Web Signature"
    assert error["description"] == "invalid JWT format"
