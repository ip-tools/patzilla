# -*- coding: utf-8 -*-
"""Test the USPTO Open Data Portal command line interface."""
from unittest.mock import Mock

import pytest
from click.testing import CliRunner

from patzilla.access.uspto import commands


@pytest.fixture
def cli_environment(monkeypatch):
    """Install a fake application environment for CLI invocations."""
    calls = {}

    def install(client):
        """Return a setup function yielding an environment with the given client."""
        class FakeState:
            """Provide the configured upstream client."""
            def client(self, name):
                """Return the fake USPTO client."""
                assert name == "uspto"
                return client

        def setup_environment(**kwargs):
            """Record boot configuration and return the fake environment."""
            calls.update(kwargs)
            return {"state": FakeState()}

        monkeypatch.setattr(commands, "setup_environment", setup_environment)
        monkeypatch.setattr(commands, "get_configfile_from_commandline", lambda: None)
        return calls

    return install


def test_cli_search_prints_results(cli_environment):
    """Test the search command prints JSON results."""
    client = Mock()
    client.search.return_value = {"count": 1, "documents": []}
    calls = cli_environment(client)

    result = CliRunner().invoke(
        commands.uspto_cli,
        ["search", "applicationMetaData.patentNumber:11646472", "--limit", "5"],
    )

    assert result.exit_code == 0, result.output
    assert '"count": 1' in result.output
    query, options = client.search.call_args.args
    assert query.expression == "applicationMetaData.patentNumber:11646472"
    assert options.offset == 0
    assert options.limit == 5
    assert calls["bootconfiguration"].datasources == ["uspto"]


def test_cli_search_requires_configuration(cli_environment):
    """Test the search command reports a missing configuration."""
    cli_environment(None)

    result = CliRunner().invoke(commands.uspto_cli, ["search", "applicationMetaData.patentNumber:1"])

    assert result.exit_code == 1
    assert "Data source not configured" in result.output


def test_cli_document_prints_results(cli_environment):
    """Test the document command prints JSON results."""
    client = Mock()
    client.get_document.return_value = {"application_number": "18045436"}
    cli_environment(client)

    result = CliRunner().invoke(commands.uspto_cli, ["document", "US11646472"])

    assert result.exit_code == 0, result.output
    assert '"application_number": "18045436"' in result.output
    client.get_document.assert_called_once_with("US11646472")


def test_cli_document_reports_missing_document(cli_environment):
    """Test the document command reports unknown documents."""
    client = Mock()
    client.get_document.return_value = None
    cli_environment(client)

    result = CliRunner().invoke(commands.uspto_cli, ["document", "US0"])

    assert result.exit_code == 1
    assert "Document not found: US0" in result.output


def test_cli_document_reports_invalid_document(cli_environment):
    """Test the document command reports invalid document numbers."""
    client = Mock()
    client.get_document.side_effect = ValueError("USPTO ODP only supports US documents: EP1234567")
    cli_environment(client)

    result = CliRunner().invoke(commands.uspto_cli, ["document", "EP1234567"])

    assert result.exit_code == 1
    assert "only supports US documents" in result.output


def test_cli_document_requires_configuration(cli_environment):
    """Test the document command reports a missing configuration."""
    cli_environment(None)

    result = CliRunner().invoke(commands.uspto_cli, ["document", "US11646472"])

    assert result.exit_code == 1
    assert "Data source not configured" in result.output
