# -*- coding: utf-8 -*-
import pytest

from patzilla.access.generic.exceptions import ServiceError


@pytest.mark.parametrize("status_code", [400, 401, 403, 404, 500])
def test_service_error_preserves_status_code(status_code):
    error = ServiceError("ops-search", "http-response", "upstream failed", status_code=status_code)

    assert error.status_code == status_code


def test_service_error_envelope():
    error = ServiceError("ops-search", "expression", "invalid query", status_code=400)

    assert error.envelope == {
        "status": "error",
        "errors": [
            {"location": "ops-search", "name": "expression", "description": "invalid query"}
        ],
    }
