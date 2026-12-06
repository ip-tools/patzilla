# -*- coding: utf-8 -*-
from email import message_from_string
from unittest.mock import Mock

import pytest

from patzilla.util.email import core


def test_build_email_with_headers_and_attachments():
    attachments = {
        "document.xml": "<document/>",
        "document.json": '{"value": 1}',
        "notes.txt": "hello",
        "image.png": b"\x89PNG\r\n\x1a\n",
        "sound.mp3": b"ID3",
        "archive.bin": b"\x00\x01",
    }

    payload = core.build_email(
        "jane@example.org",
        "A subject with umlauts: äöü",
        "Hello Jane",
        mail_from="sender@example.org",
        reply_to="reply@example.org",
        attachments=attachments,
        mime_headers={"X-Test": "yes", "X-Empty": ""},
    )

    message = message_from_string(payload)
    assert message["To"] == "jane <jane@example.org>"
    assert message["From"] == "sender@example.org"
    assert message["Reply-To"] == "reply@example.org"
    assert message["X-Test"] == "yes"
    assert message["X-Empty"] is None
    assert message["Subject"] is not None

    attachment_names = []
    for part in message.walk():
        filename = part.get_filename()
        if filename:
            attachment_names.append(filename)
    assert sorted(attachment_names) == sorted(attachments)
    assert "document.xml" in attachment_names


@pytest.mark.parametrize("mail_to", ["", None])
def test_build_email_without_recipient(mail_to):
    payload = core.build_email(mail_to, "Subject", "Body")
    message = message_from_string(payload)
    assert message["To"] is None
    assert message["Reply-To"] is None


def test_format_and_fix_addresslist():
    from email._parseaddr import AddressList

    addresslist = AddressList("Jane <jane@example.org>, john@example.org")
    assert core.format_addresslist(addresslist) == [
        "Jane <jane@example.org>",
        "john@example.org",
    ]

    fixed = core.fix_addresslist(AddressList("jane@example.org"))
    assert fixed.addresslist == [("jane", "jane@example.org")]


def test_send_email_with_tls_and_authentication(monkeypatch):
    smtp = Mock()
    factory = Mock(return_value=smtp)
    monkeypatch.setattr(core.smtplib, "SMTP", factory)

    result = core.send_email(
        "jane@example.org",
        "message payload",
        {
            "hostname": "mail.example.org",
            "port": 2525,
            "tls": True,
            "username": "user",
            "password": "secret",
        },
        mail_from="sender@example.org",
    )

    assert result is True
    factory.assert_called_once_with(host="mail.example.org", port=2525)
    smtp.starttls.assert_called_once_with()
    smtp.login.assert_called_once_with("user", "secret")
    smtp.sendmail.assert_called_once_with(
        "sender@example.org", ["jane <jane@example.org>"], "message payload"
    )
    smtp.quit.assert_called_once_with()


def test_send_email_with_defaults(monkeypatch):
    smtp = Mock()
    monkeypatch.setattr(core.smtplib, "SMTP", Mock(return_value=smtp))

    assert core.send_email("jane@example.org", "message") is True
    assert smtp.starttls.call_count == 0
    assert smtp.login.call_count == 0
    smtp.quit.assert_called_once_with()


@pytest.mark.parametrize(
    "mail_to,message,smtp_settings",
    [
        (None, "message", None),
        ("jane@example.org", None, None),
        ("jane@example.org", "message", {"hostname": None}),
        ("jane@example.org", "message", {"hostname": "mail", "port": None}),
    ],
)
def test_send_email_rejects_invalid_input(mail_to, message, smtp_settings):
    with pytest.raises(ValueError):
        core.send_email(mail_to, message, smtp_settings=smtp_settings)
