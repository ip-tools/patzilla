import pytest


@pytest.fixture
def dossier_data():
    return {
        "project": {
            "name": "Test project",
            "created": "2024-01-01T12:00:00Z",
            "modified": "2024-01-02T12:00:00Z",
            "queries": [{}],
        },
        "user": {"fullname": "Test User", "username": "test@example.org"},
        "queries": [{
            "query_data": {"criteria": {"title": "battery"}},
            "query_expression": "battery",
            "result_count": "12",
            "datasource": "OPS",
            "created": "2024-01-01",
        }],
        "collections": {
            "rated": [{"number": "EP0007054A1", "score": 2}],
            "dismissed": [],
            "seen": [],
        },
        "comments": [{
            "parent": "EP0007054A1",
            "text": "Relevant document",
            "modified": "2024-01-02",
        }],
    }
