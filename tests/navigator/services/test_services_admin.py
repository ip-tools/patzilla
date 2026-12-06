# -*- coding: utf-8 -*-
from types import SimpleNamespace
from unittest.mock import Mock

import arrow
import pytest
from fastapi import HTTPException

from patzilla.navigator.services import admin


def test_admin_users_emails(monkeypatch):
    users = [
        SimpleNamespace(username="Jane@Example.org", tags=[]),
        SimpleNamespace(username="invalid", tags=[]),
        SimpleNamespace(username="hidden@example.org", tags=["email:invalid"]),
        SimpleNamespace(username="optout@example.org", tags=["newsletter:opt-out"]),
        SimpleNamespace(username="trial@example.org", tags=["trial"]),
    ]
    monkeypatch.setattr(admin, "User", SimpleNamespace(objects=lambda: users))

    response = admin.admin_users_emails_handler()
    assert response.body.decode().splitlines() == ["jane@example.org", "trial@example.org"]

    response = admin.admin_users_emails_handler(tag="trial")
    assert response.body.decode() == "trial@example.org"


def test_ops_usage_handler(monkeypatch):
    now = arrow.get("2024-06-15T12:00:00")

    class FakeNow:
        def replace(self, **kwargs):
            return now.shift(**kwargs)

        def __sub__(self, other):
            return now - other

        def __getattr__(self, name):
            return getattr(now, name)

    monkeypatch.setattr(admin.arrow, "utcnow", lambda: FakeNow())
    usage = Mock(return_value={"ok": True})
    monkeypatch.setattr(admin, "ops_service_usage", usage)

    response = admin.ops_usage_handler("ago", "day", client="client")
    assert response.media_type == "application/json"
    assert usage.call_args.args[2] == "15/06/2024"

    admin.ops_usage_handler("current", "week", client="client")
    assert usage.call_args.args[1].endswith("/2024")

    admin.ops_usage_handler("current", "month", client="client")
    admin.ops_usage_handler("current", "year", client="client")
    admin.ops_usage_handler("ago", "week", client="client")
    admin.ops_usage_handler("ago", "month", client="client")
    admin.ops_usage_handler("ago", "year", client="client")

    with pytest.raises(HTTPException) as exc_info:
        admin.ops_usage_handler("unknown", "day", client="client")
    assert exc_info.value.status_code == 404
