"""Validate documentation redirects against existing pages."""

import importlib.util
from pathlib import Path


DOCS_ROOT = Path(__file__).resolve().parent.parent / "docs"


def test_redirects_target_existing_documentation_pages():
    """Every redirect resolves to an existing Markdown page."""
    module_path = DOCS_ROOT / "redirects" / "__init__.py"
    spec = importlib.util.spec_from_file_location("patzilla_docs_redirects", module_path)
    assert spec and spec.loader
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)

    missing = []
    for source, target in module.redirects.items():
        relative = target.removeprefix("/")
        if relative.endswith("/index.html"):
            page = DOCS_ROOT / relative.removesuffix("index.html") / "index.md"
        else:
            page = (DOCS_ROOT / relative.removesuffix(".html")).with_suffix(".md")
        if not page.is_file():
            missing.append(f"{source} -> {target} ({page.relative_to(DOCS_ROOT)})")

    assert not missing, "Redirect targets do not exist:\n" + "\n".join(missing)
