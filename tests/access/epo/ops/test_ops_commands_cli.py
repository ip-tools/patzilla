# -*- coding: utf-8 -*-
import io
import json
from contextlib import redirect_stdout
from datetime import date, datetime
from types import SimpleNamespace
from unittest.mock import Mock

import click
import pytest

from patzilla.access.epo.ops import commands


def make_context(client=None, verbose=False):
    ctx = Mock()
    root = ctx.find_root.return_value
    root.params = {"verbose": verbose}
    root.meta = {"app_env": {"state": SimpleNamespace(client=Mock(return_value=client))}}
    return ctx


def make_response(status=200, content_type="text/xml", text="<xml/>", json_data=None):
    return SimpleNamespace(
        status_code=status,
        headers={"content-type": content_type},
        text=text,
        json=Mock(return_value=json_data),
        request=SimpleNamespace(method="GET", url="https://ops.example/resource"),
    )


def command_callback(command):
    callback = command.callback
    assert callback is not None
    return callback


def test_group_callback(monkeypatch):
    env = {"state": object()}
    setup = Mock(return_value=env)
    monkeypatch.setattr(commands, "setup_environment", setup)
    monkeypatch.setattr(commands, "get_configfile_from_commandline", lambda: "config.ini")
    ctx = click.Context(commands.ops_cli)
    ctx.meta.clear()

    with ctx:
        command_callback(commands.ops_cli)()

    setup.assert_called_once()
    assert setup.call_args.kwargs["configfile"] == "config.ini"
    assert ctx.meta["app_env"] is env


def test_usage_command(monkeypatch):
    send_request = Mock(return_value="usage response")
    monkeypatch.setattr(commands, "send_request", send_request)
    client = object()
    ctx = click.Context(commands.usage)
    ctx.meta["app_env"] = {"state": SimpleNamespace(client=Mock(return_value=client))}

    output = io.StringIO()
    with ctx, redirect_stdout(output):
        command_callback(commands.usage)(
            date_start=datetime(2024, 4, 16),
            date_end=datetime(2024, 4, 20),
        )

    assert output.getvalue().strip() == "usage response"
    args, kwargs = send_request.call_args
    assert args == (client, commands.OPS_DEVELOPERS_URI + "/me/stats/usage?timeRange=16/04/2024~20/04/2024")
    assert kwargs == {"use_get": True, "accept_json": True, "verbose": False}


def test_search_command(monkeypatch):
    send_request = Mock(return_value="search response")
    monkeypatch.setattr(commands, "send_request", send_request)
    ctx = click.Context(commands.search)
    ctx.meta["app_env"] = {"state": SimpleNamespace(client=Mock(return_value=object()))}

    output = io.StringIO()
    with ctx, redirect_stdout(output):
        command_callback(commands.search)(expression="pn=EP666666", request_json=True)

    assert output.getvalue().strip() == "search response"
    args, kwargs = send_request.call_args
    assert args[1] == commands.OPS_API_URI + "/published-data/search/biblio"
    assert kwargs == {
        "parameters": {"q": "pn=EP666666", "Range": "1-100"},
        "accept_json": True,
        "verbose": False,
    }


def test_image_info_command(monkeypatch):
    payload = {"images": ["one"]}
    monkeypatch.setattr(commands, "inquire_images", Mock(return_value=payload))
    ctx = click.Context(commands.image_info)
    ctx.meta["app_env"] = {"state": SimpleNamespace(client=Mock(return_value=object()))}

    output = io.StringIO()
    with ctx, redirect_stdout(output):
        command_callback(commands.image_info)(document="EP666666")

    assert json.loads(output.getvalue()) == payload


def test_image_command(monkeypatch):
    monkeypatch.setattr(commands, "get_ops_image", Mock(return_value=b"PDF"))
    ctx = click.Context(commands.image)
    ctx.meta["app_env"] = {"state": SimpleNamespace(client=Mock(return_value=object()))}

    stdout = SimpleNamespace(buffer=io.BytesIO())
    monkeypatch.setattr(commands.sys, "stdout", stdout)
    with ctx:
        command_callback(commands.image)(document="EP666666", page=1, kind="FullDocument", format="pdf")

    assert stdout.buffer.getvalue() == b"PDF"


def test_mangle_range_parameter():
    assert commands.mangle_range_parameter({}) == "1-10"

    parameters = {"Range": "1-25", "q": "x"}
    assert commands.mangle_range_parameter(parameters) == "1-25"
    assert parameters == {"q": "x"}


def test_ops_client_success_and_failure():
    client = object()
    ctx = make_context(client=client)
    assert commands.ops_client(ctx) is client

    ctx = make_context(client=None)
    with pytest.raises(click.ClickException, match="Data source not configured"):
        commands.ops_client(ctx)


def test_send_request_xml():
    client = Mock()
    client._make_request.return_value = make_response(text="<result/>")
    parameters = {"Range": "1-25", "q": "x"}

    result = commands.send_request(client, "https://ops.example/search", parameters=parameters)

    assert result == "<result/>"
    assert parameters == {"q": "x"}
    client._make_request.assert_called_once_with(
        "https://ops.example/search",
        data={"q": "x"},
        extra_headers={"X-OPS-Range": "1-25", "Accept": "text/xml"},
        use_get=False,
    )


def test_send_request_json_verbose():
    client = Mock()
    client._make_request.return_value = make_response(
        content_type="application/json; charset=utf-8",
        json_data={"ok": True},
    )

    result = commands.send_request(
        client,
        "https://ops.example/search",
        accept_json=True,
        verbose=True,
    )

    assert json.loads(result) == {"ok": True}
    client._make_request.assert_called_once_with(
        "https://ops.example/search",
        data={},
        extra_headers={"X-OPS-Range": "1-10", "Accept": "application/json"},
        use_get=False,
    )


def test_send_request_not_found():
    client = Mock()
    client._make_request.return_value = make_response(status=404, text="not found")

    with pytest.raises(IOError, match="Resource not found"):
        commands.send_request(client, "https://ops.example/missing")


def test_send_request_unexpected_status():
    client = Mock()
    client._make_request.return_value = make_response(status=500, text="upstream error")

    with pytest.raises(IOError, match="Status code was: 500"):
        commands.send_request(client, "https://ops.example/failing")


def test_send_request_bad_request_reports_ops_fault():
    client = Mock()
    client._make_request.return_value = make_response(
        status=400,
        text=(
            '<fault xmlns="http://ops.epo.org">'
            "<code>CLIENT.InvalidIndex</code>"
            "<message>The query provided is invalid. Invalid index name foo</message>"
            "</fault>"
        ),
    )

    with pytest.raises(IOError) as ex:
        commands.send_request(client, "https://ops.example/search")

    message = str(ex.value)
    assert "An error happened while requesting data from EPO/OPS. Status code was: 400" in message
    assert "CLIENT.InvalidIndex" in message
