# -*- coding: utf-8 -*-
import pytest

from patzilla.access.depatech.client import LoginException as DepaTechLoginException
from patzilla.access.ificlaims.client import LoginException as IfiClaimsLoginException
from patzilla.access.sip.client import LoginException as SipLoginException


@pytest.mark.parametrize("exception_class", [
    DepaTechLoginException,
    IfiClaimsLoginException,
    SipLoginException,
])
def test_login_exception_reports_forbidden(exception_class):
    assert exception_class("login failed").status_code == 403
