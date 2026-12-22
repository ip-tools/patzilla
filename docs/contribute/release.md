(release)=

# Release

## Cut a new release

Releases are published automatically from version tags. Create and push a
version tag:

```bash
git tag 0.171.0
git push origin 0.171.0
```

Pushing the tag triggers the
[Build & publish package to PyPI](https://github.com/ip-tools/patzilla/blob/main/.github/workflows/release-pypi.yml)
GitHub Actions workflow. It packages the frontend bundles, builds the Python
sdist and wheel packages, checks them with `twine`, and publishes them to PyPI
using trusted publishing. The package version is derived from the Git tag by
`versioningit`.

The workflow also builds the packages on pull requests without publishing them.

## Manual fallback

If GitHub Actions is unavailable, you can still publish a release locally.
This is a fallback path; prefer the automatic workflow above.

Prepare the sandbox environment for release tasks:

```bash
uv pip install --editable '.[release]'
```

From inside the repository, with the virtual environment activated, run:

```bash
make release version=0.171.0
```

This packages the frontend bundles, tags the repository, pushes the tag,
builds the Python sdist and wheel packages, and uploads them to PyPI.
