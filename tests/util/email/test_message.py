# -*- coding: utf-8 -*-
from unittest.mock import Mock

import pytest

from patzilla.util.email.message import EmailMessage


def make_message(options=None, content=None):
    smtp_settings = {"hostname": "mail.example.org", "port": 25, "password": "secret"}
    email_settings = {
        "addressbook": {"from": "from@example.org"},
        "content": content or {
            "body": "Subject: {{ subject }}\nMessage: {{ message }}\nRecipients: {{ recipients }}\nFiles:\n{{ filenames }}",
            "signature": "The PatZilla team",
        },
    }
    return EmailMessage(smtp_settings, email_settings, options)


def test_init_merges_options():
    message = make_message(options={"subject_prefix": "ACME", "signature": "Custom"})
    assert message.email_settings["content"]["subject_prefix"] == "ACME"
    assert message.email_settings["content"]["signature"] == "Custom"
    assert message.smtp_settings["hostname"] == "mail.example.org"
    assert message.options == {"subject_prefix": "ACME", "signature": "Custom"}


def test_add_recipients_and_replies():
    message = make_message()
    message.add_recipient("jane@example.org")
    message.add_recipient(["john@example.org", "jim@example.org"])
    message.add_reply("reply@example.org")
    message.add_reply(["reply2@example.org"])

    assert message.recipients == ["jane@example.org", "john@example.org", "jim@example.org"]
    assert message.reply_to == ["reply@example.org", "reply2@example.org"]


def test_send_builds_and_submits_message(monkeypatch):
    build_email = Mock(return_value="MIME payload")
    send_email = Mock()
    monkeypatch.setattr("patzilla.util.email.message.build_email", build_email)
    monkeypatch.setattr("patzilla.util.email.message.send_email", send_email)

    message = make_message(options={"subject_prefix": "ACME", "signature": "Custom signature"})
    message.add_recipient(["jane@example.org", "john@example.org"])
    message.add_reply("reply@example.org")

    message.send(subject="Test subject", message="Test body", files={"report.txt": "payload"})

    send_email.assert_called_once()
    args, kwargs = send_email.call_args
    assert args == ("jane@example.org, john@example.org", "MIME payload")
    assert kwargs["smtp_settings"] == {
        "hostname": "mail.example.org",
        "port": 25,
        "password": "secret",
    }
    assert kwargs["mail_from"] == "from@example.org"

    build_email.assert_called_once()
    _, build_kwargs = build_email.call_args
    assert build_kwargs["subject"] == "ACME Test subject"
    assert "Test body" in build_kwargs["body_text"]
    assert "Custom signature" in build_kwargs["body_text"]
    assert "report.txt" in build_kwargs["body_text"]
    assert build_kwargs["reply_to"] == "reply@example.org"
    assert build_kwargs["attachments"] == {"report.txt": "payload"}


def test_send_without_prefix_and_signature(monkeypatch):
    build_email = Mock(return_value="MIME payload")
    send_email = Mock()
    monkeypatch.setattr("patzilla.util.email.message.build_email", build_email)
    monkeypatch.setattr("patzilla.util.email.message.send_email", send_email)

    message = make_message(content={"body": "Plain body"})
    message.add_recipient("jane@example.org")

    message.send(subject="Subject")

    _, build_kwargs = build_email.call_args
    assert build_kwargs["subject"] == "Subject"
    assert build_kwargs["body_text"] == "Plain body"
    assert build_kwargs["attachments"] == {}


def test_send_with_prefix_containing_space(monkeypatch):
    build_email = Mock(return_value="MIME payload")
    monkeypatch.setattr("patzilla.util.email.message.build_email", build_email)
    monkeypatch.setattr("patzilla.util.email.message.send_email", Mock())

    message = make_message(options={"subject_prefix": "ACME "})
    message.add_recipient("jane@example.org")
    message.send(subject="Subject")

    _, build_kwargs = build_email.call_args
    assert build_kwargs["subject"] == "ACME Subject"


def test_send_propagates_errors(monkeypatch):
    monkeypatch.setattr("patzilla.util.email.message.build_email", Mock(return_value="MIME payload"))
    monkeypatch.setattr(
        "patzilla.util.email.message.send_email", Mock(side_effect=RuntimeError("smtp offline"))
    )

    message = make_message()
    message.add_recipient("jane@example.org")

    with pytest.raises(RuntimeError, match="smtp offline"):
        message.send(subject="Subject", message="Body")


def test_send_without_password_and_recipients(monkeypatch):
    send_email = Mock()
    monkeypatch.setattr("patzilla.util.email.message.build_email", Mock(return_value="MIME payload"))
    monkeypatch.setattr("patzilla.util.email.message.send_email", send_email)

    message = EmailMessage(
        {"hostname": "mail.example.org", "port": 25},
        {"addressbook": {}, "content": {}},
    )
    message.send(subject="Subject")

    assert send_email.call_args.args[0] == ""
    assert send_email.call_args.kwargs["mail_from"] == "test@example.org"
