# -*- coding: utf-8 -*-
from types import SimpleNamespace
from unittest.mock import Mock

from patzilla.util.data.container import SmartMunch
from patzilla.util.web.email import submit


def make_vendor():
    return SmartMunch.munchify(
        {
            "email": {
                "addressbook": {
                    "from": "from@example.org",
                    "reply": "reply@example.org",
                    "support": "support@example.org",
                    "sales": ["sales1@example.org", "sales2@example.org"],
                }
            }
        }
    )


def test_message_factory_support_recipient_and_user():
    user = SimpleNamespace(username="jane@example.org", fullname="Jane Doe")

    message = submit.message_factory(
        {"hostname": "mail.example.org"},
        make_vendor(),
        user,
        recipients=["support", "sales", "unknown"],
    )

    assert message.recipients == [
        "support@example.org",
        "sales1@example.org",
        "sales2@example.org",
        "Jane Doe <jane@example.org>",
    ]
    assert message.reply_to == ["reply@example.org", "Jane Doe <jane@example.org>"]


def test_message_factory_without_fullname_and_without_user():
    user = SimpleNamespace(username="jane@example.org", fullname="")
    message = submit.message_factory({}, make_vendor(), user, recipients=["support"])
    assert message.reply_to == ["reply@example.org", "jane@example.org"]
    assert message.recipients == ["support@example.org", "jane@example.org"]

    message = submit.message_factory({}, make_vendor(), None)
    assert message.recipients == []
    assert message.reply_to == ["reply@example.org"]

    user = SimpleNamespace(username="", fullname="")
    message = submit.message_factory({}, make_vendor(), user)
    assert message.recipients == []


def test_message_factory_invalid_username():
    user = SimpleNamespace(username="not-an-email", fullname="Jane")
    message = submit.message_factory({}, make_vendor(), user)
    assert message.recipients == []


def test_message_factory_formataddr_failure(monkeypatch):
    def broken_formataddr(pair):
        raise ValueError("bad address")

    monkeypatch.setattr(submit, "formataddr", broken_formataddr)
    user = SimpleNamespace(username="jane@example.org", fullname="Jane")
    message = submit.message_factory({}, make_vendor(), user, recipients=["support"])
    assert message.recipients == ["support@example.org"]
    assert message.reply_to == ["reply@example.org"]


def test_email_issue_report_with_dialog(monkeypatch):
    report = SmartMunch.munchify(
        {
            "meta": {"id": "report-42"},
            "dialog": {"what": "PDF", "remark": "The document is broken"},
        }
    )
    email = Mock()
    factory = Mock(return_value=email)
    monkeypatch.setattr(submit, "message_factory", factory)

    submit.email_issue_report(report, ["support"], {}, make_vendor(), None)

    factory.assert_called_once()
    assert factory.call_args.kwargs["recipients"] == ["support"]
    email.send.assert_called_once_with(
        subject="[PDF] Product issue #report-42",
        message="The document is broken",
        files={"report.json": report.pretty()},
    )


def test_email_issue_report_without_dialog(monkeypatch):
    report = SmartMunch.munchify({"meta": {"id": None}})
    email = Mock()
    factory = Mock(return_value=email)
    monkeypatch.setattr(submit, "message_factory", factory)

    submit.email_issue_report(report, ["support", "sales"], {}, make_vendor(), None)

    factory.assert_called_once()
    assert factory.call_args.kwargs["recipients"] == ["support", "sales"]
    email.send.assert_called_once_with(
        subject="Product issue",
        message="",
        files={"report.json": report.pretty()},
    )
