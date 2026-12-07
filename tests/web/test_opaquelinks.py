# -*- coding: utf-8 -*-
# (c) 2026 Andreas Motl <andreas.motl@ip-tools.org>
"""
Integration tests for opaque links, see `patzilla.navigator.opaquelinks`.
"""
import datetime

from patzilla.navigator.opaquelinks import decode_opaque_parameters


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
    Decode an expired token and make sure its expiry time is reported.
    """
    signer = web_client.app.state.patzilla.signer
    token = signer.sign({"foo": "bar"}, ttl=datetime.datetime(2022, 1, 1))
    opaque = decode_opaque_parameters(signer, token)
    assert opaque.meta["status"] == "error"
    assert "Opaque parameter token expired" in opaque.meta["errors"][0]
