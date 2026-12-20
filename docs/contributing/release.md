(release)=

# Release

## Prerequisites

Prepare the sandbox environment for release tasks:

```bash
uv pip install --editable '.[release]'
```

## Cut a new release

From inside the repository, with the virtual environment activated, run:

```bash
make release version=0.171.0
```

This packages the JavaScript bundles, tags the repository, pushes the tag,
builds the Python sdist and wheel packages, and uploads them to PyPI. The
package version is derived from the Git tag by `versioningit`.

Pushing a version tag also triggers the
[Release: Python package to PyPI](https://github.com/ip-tools/patzilla/blob/main/.github/workflows/release-pypi.yml)
GitHub Actions workflow, which builds the frontend bundles and publishes the
Python sdist and wheel packages to PyPI. The workflow also builds the packages
on pull requests without publishing them.
