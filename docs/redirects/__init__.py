"""Redirects for documentation pages that moved.

The keys are Sphinx docnames relative to ``docs/``. The values are absolute
site paths; ``sphinx-reredirects`` turns them into paths relative to each
redirect page. Keep one entry per moved page so old URLs keep working.
"""

redirects = {
    # Changelog and contributors moved to docs root
    "development/CHANGES": "/CHANGELOG.html",
    "development/CHANGELOG": "/CHANGELOG.html",
    "development/CONTRIBUTORS": "/CONTRIBUTORS.html",
    # Development pages moved to contributing and internals
    "development/contribute": "/contribute/index.html",
    "development/release": "/contribute/release.html",
    "development/auth": "/internals/auth.html",
    # Installation pages moved, merged, or retired
    "install/sandbox": "/contribute/sandbox.html",
    "install/container/docker": "/install/container/index.html",
    "install/yarn": "/contribute/sandbox.html",
    "install/genghis": "/internals/genghis.html",
    # Running pages moved to run
    "running/index": "/run/index.html",
    "running/cli": "/run/cli.html",
    # Feature pages moved
    "feature/document-view": "/feature/view.html",
    "feature/printing-room": "/feature/print.html",
}
