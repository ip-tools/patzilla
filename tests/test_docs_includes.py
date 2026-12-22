"""Validate MyST include expansion in the documentation configuration."""

import importlib.util
from pathlib import Path
from types import SimpleNamespace

import pytest


DOCS_ROOT = Path(__file__).resolve().parent.parent / "docs"


def _load_config():
    """Load the Sphinx documentation configuration module."""
    module_path = DOCS_ROOT / "conf.py"
    spec = importlib.util.spec_from_file_location("patzilla_docs_conf", module_path)
    assert spec and spec.loader
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


def _expand(config, tmp_path, text):
    """Expand include directives for a page rendered from *tmp_path*."""
    app = SimpleNamespace(
        srcdir=str(tmp_path),
        env=SimpleNamespace(note_dependency=lambda path: None),
    )
    source = [text]
    config._expand_myst_includes(app, "index", source)
    return source[0]


def test_expand_myst_includes_rejects_self_cycle(tmp_path):
    """A self-include raises ValueError naming the repeated path."""
    config = _load_config()
    page = tmp_path / "page.md"
    page.write_text("```{include} page.md\n```\n", encoding="utf-8")

    with pytest.raises(ValueError) as error:
        _expand(config, tmp_path, "```{include} page.md\n```\n")
    assert str(page) in str(error.value)


def test_expand_myst_includes_rejects_indirect_cycle(tmp_path):
    """An indirect cycle raises ValueError naming the repeated path."""
    config = _load_config()
    first = tmp_path / "first.md"
    second = tmp_path / "second.md"
    first.write_text("```{include} second.md\n```\n", encoding="utf-8")
    second.write_text("```{include} first.md\n```\n", encoding="utf-8")

    with pytest.raises(ValueError) as error:
        _expand(config, tmp_path, "```{include} first.md\n```\n")
    assert str(first) in str(error.value)
