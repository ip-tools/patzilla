---
orphan: true
---

```{include} ../resources.md
```

(release)=

# Release

## Prerequisites

Run once to prepare the sandbox environment for release tasks:

```
uv pip install --editable '.[release]'
```

## Cut a new release

This will package the javascript bundles, tag the repository, push to git
origin, build Python sdist and wheel packages and upload them to PyPI. The package version
is derived from the Git tag by `versioningit`. Some configuration steps might
be required to achieve this. YMMV.

Use from inside repository, with virtualenv activated.

```
make release version=0.171.0
```

Pushing a version tag also triggers the
[Release: Python package to PyPI](https://github.com/ip-tools/patzilla/blob/main/.github/workflows/release-pypi.yml)
GitHub Actions workflow, which builds the frontend bundles and publishes the
Python sdist and wheel packages to PyPI.
