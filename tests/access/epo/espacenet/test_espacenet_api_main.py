# -*- coding: utf-8 -*-
import io
import runpy
from contextlib import redirect_stdout

from patzilla.boot import cache as boot_cache


def test_espacenet_api_main_module(monkeypatch):
    from patzilla.access.epo.espacenet import client_html

    def maybe_fail(prefix, failing_number, number):
        if number == failing_number:
            raise RuntimeError("{} unavailable".format(prefix))
        return "{}:{}".format(prefix, number)

    monkeypatch.setattr(
        client_html,
        "espacenet_abstract",
        lambda number: maybe_fail("abstract", "US5770123A", number),
    )
    monkeypatch.setattr(
        client_html,
        "espacenet_claims",
        lambda number: maybe_fail("claims", "US6269530B1", number),
    )

    def broken_description(number):
        raise RuntimeError("description unavailable")

    monkeypatch.setattr(client_html, "espacenet_description", broken_description)
    monkeypatch.setattr(boot_cache, "configure_cache_backend", lambda: None)

    output = io.StringIO()
    with redirect_stdout(output):
        runpy.run_module("patzilla.access.epo.espacenet.api", run_name="__main__")

    stdout = output.getvalue()
    assert "## US5770123A" in stdout
    assert "ERROR: abstract unavailable" in stdout
    assert "ERROR: claims unavailable" in stdout
    assert "ERROR: description unavailable" in stdout
    # All example numbers were processed.
    assert stdout.count("### Abstract") == 5
