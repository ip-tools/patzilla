"""Validate MyST include expansion in the documentation extension."""

import importlib.util
from pathlib import Path
from types import SimpleNamespace

import pytest


DOCS_ROOT = Path(__file__).resolve().parent.parent / "docs"


@pytest.fixture(autouse=True)
def isolated_docutils_config(tmp_path, monkeypatch):
    """Ignore user docutils configuration files during tests."""
    monkeypatch.setenv("DOCUTILSCONFIG", str(tmp_path / "docutils.conf"))


def _load_extension():
    """Load the MyST include expansion Sphinx extension."""
    module_path = DOCS_ROOT / "myst_includes.py"
    spec = importlib.util.spec_from_file_location(
        "patzilla_myst_includes", module_path
    )
    assert spec and spec.loader
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


def _expand(extension, tmp_path, text, *, file_insertion_enabled=True):
    """Expand include directives for a page rendered from *tmp_path*."""
    app = SimpleNamespace(
        srcdir=str(tmp_path),
        env=SimpleNamespace(
            note_dependency=lambda path: None,
            settings={"file_insertion_enabled": file_insertion_enabled},
        ),
    )
    source = [text]
    extension._expand_myst_includes(app, "index", source)
    return source[0]


def test_expand_myst_includes_rejects_self_cycle(tmp_path):
    """A self-include raises ValueError naming the repeated path."""
    extension = _load_extension()
    page = tmp_path / "page.md"
    page.write_text("```{include} page.md\n```\n", encoding="utf-8")

    with pytest.raises(ValueError) as error:
        _expand(extension, tmp_path, "```{include} page.md\n```\n")
    assert str(page) in str(error.value)


def test_expand_myst_includes_rejects_indirect_cycle(tmp_path):
    """An indirect cycle raises ValueError naming the repeated path."""
    extension = _load_extension()
    first = tmp_path / "first.md"
    second = tmp_path / "second.md"
    first.write_text("```{include} second.md\n```\n", encoding="utf-8")
    second.write_text("```{include} first.md\n```\n", encoding="utf-8")

    with pytest.raises(ValueError) as error:
        _expand(extension, tmp_path, "```{include} first.md\n```\n")
    assert str(first) in str(error.value)


def test_expand_myst_includes_skips_disabled_file_insertion(tmp_path):
    """Disabled file insertion leaves directives unexpanded without reading."""
    extension = _load_extension()
    text = "```{include} missing.md\n```\n"

    result = _expand(extension, tmp_path, text, file_insertion_enabled=False)

    assert result == text


@pytest.mark.parametrize(
    "section",
    ["parsers", "myst parser", "readers", "writers"],
)
def test_expand_myst_includes_honors_docutils_file_insertion_setting(
    tmp_path, section
):
    """A docutils.conf restriction prevents reading include targets."""
    extension = _load_extension()
    (tmp_path / "docutils.conf").write_text(
        f"[{section}]\nfile_insertion_enabled: false\n", encoding="utf-8"
    )
    text = "```{include} missing.md\n```\n"

    result = _expand(extension, tmp_path, text)

    assert result == text


def test_expand_myst_includes_ignores_html_comment_example(tmp_path):
    """Include directives inside HTML comments remain untouched."""
    extension = _load_extension()
    text = "<!--\n```{include} missing.md\n```\n-->\n"

    result = _expand(extension, tmp_path, text)

    assert result == text
