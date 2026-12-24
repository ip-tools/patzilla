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
    # Data source pages moved to connect
    "datasource/index": "/connect/index.html",
    "datasource/epo-espacenet": "/connect/espacenet/index.html",
    "datasource/epo-ops": "/connect/ops/index.html",
    "datasource/ifi-claims": "/connect/ificlaims/index.html",
    "datasource/mtc-depatech": "/connect/depatech/index.html",
    "datasource/uspto": "/connect/uspto/index.html",
    "configure/epo-ops": "/connect/ops/index.html",
    "configure/ifi-claims": "/connect/ificlaims/index.html",
    "configure/mtc-depatech": "/connect/depatech/index.html",
}
