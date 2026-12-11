# -*- coding: utf-8 -*-
"""Test the convenience aliases of the USPTO Open Data Portal adapter."""
from patzilla.access.uspto import client, opendata, ppubs


def test_client_module_provides_short_aliases():
    """Test the client module re-exports the adapter under short names."""
    assert client.UsptoClient is opendata.UsptoOpendataClient
    assert client.UsptoClientPool is opendata.UsptoOpendataClientPool
    assert client.UsptoCredentialsGetter is opendata.UsptoOpendataCredentialsGetter
    assert client.UsptoSearchResponse is opendata.UsptoOpendataSearchResponse
    assert client.PpubsSession is ppubs.PpubsSession
    assert client.build_pdf_url is ppubs.build_pdf_url
    assert client.document_candidates is ppubs.document_candidates
    assert client.uspto_opendata_search is opendata.uspto_opendata_search
    assert "UsptoClient" in client.__all__
