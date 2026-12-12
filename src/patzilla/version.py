"""
Expose the installed PatZilla version.

The version is derived from the Git tags by ``versioningit`` at build time and
published through the package metadata.
"""

from importlib.metadata import PackageNotFoundError, version

try:
    __version__ = version("patzilla")
except PackageNotFoundError:  # pragma: no cover
    # Fallback for source checkouts that have not been installed yet.
    __version__ = "0.0.0"
