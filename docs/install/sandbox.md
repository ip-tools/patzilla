---
orphan: true
---

```{include} ../resources.md
```

(install-development)=

(install-sandbox)=

(run-patzilla-from-source)=

# Sandbox installation

## About

If you plan to contribute to PatZilla, this is the way to go!

This section of the documentation will guide you through the process of setting
up a development sandbox in order to get hands on with the source code.

## Prerequisites

Running PatZilla from source has the same baseline requirements as the basic
setup, so please follow {ref}`install-minimum-requirements` for satisfying
these dependencies beforehand.

For building PatZilla from source, more programs are needed.

## Acquire sources

Get the source code by using `git`:

```
git clone https://github.com/ip-tools/patzilla
cd patzilla
```

## Setup

### Python sandbox

Create a Python virtual environment holding the sandbox installation:

```
uv venv --python 3.15 --seed .venv
source .venv/bin/activate
```

(build-javascript-bundles)=

### JavaScript sandbox

Create a Node.js environment using specific software versions and install the
application's dependencies:

```
export NODEJS_VERSION=24.22.1
export NPM_VERSION=8.19.4
export YARN_VERSION=1.22.22
source /dev/stdin <<<"$(curl -s https://raw.githubusercontent.com/cicerops/supernode/main/supernode)"

# Update Yarn.
corepack enable
corepack use yarn@4.18.1

# Install all module dependencies.
yarn install
```

Launch bundler in development mode, reloading files when changed on disk:

```
poe watch-js
```

## Configure

Create the configuration file from the development blueprint:

```
cp src/patzilla/config/development.ini.tpl src/patzilla/config/development-local.ini
```

Then, edit `src/patzilla/config/development-local.ini` according to your needs.

(development-mode)=

### Development mode

The development blueprint enables `development_mode`, so PatZilla serves the
unminified JavaScript assets directly from the source tree, for example
`templates/urlcleaner.js` and `static/assets/*.bundle.js`. This supports live
reloading and debugging while working on the source code, and expects the
assets built in {ref}`build-javascript-bundles`.

:::{important}
Development mode is only suitable for this sandbox setup. The Python package
only includes the minified variants of these assets, so enabling
`development_mode` on an installation from PyPI or Docker makes the application
fail to serve requests with an `Internal Server Error`. The server log then
contains an error like:

```
TemplateLookupException: Can not locate template for uri 'patzilla.navigator:templates/urlcleaner.js'
```

To resolve the error, either recreate the configuration file using the
*production* blueprint, see {ref}`configuration`, or set
`development_mode = false` in your existing configuration file.
:::

## Run instance

### Application

Start database:

```
make mongodb
```

Launch application in development mode, reloading files when changed on disk:

```
poe watch-py
```

Then, navigate to <http://localhost:6543/navigator/> in your browser.

### Nginx

```
make nginx
```

Go to <http://localhost:6544>

(build-docker-image)=

## Build Docker image

The OCI image configuration resides in the `release/oci` folder. Build the
image from the project root:

```
docker build --file release/oci/Dockerfile --tag local/patzilla .
```

Run the self-test of the built image:

```
docker compose --file release/oci/test.yml build
docker compose --file release/oci/test.yml run --rm sut
docker compose --file release/oci/test.yml down --volumes --remove-orphans
```

For a sandbox instance with MongoDB and persistent caching, use the Docker
Compose configuration. It runs the `nightly` image from the GitHub Container
Registry. Generate a configuration file:

```
docker run --rm ghcr.io/ip-tools/patzilla:nightly make-config production --flavor=docker-compose > release/oci/patzilla.ini
```

Edit `release/oci/patzilla.ini` to set the OPS credentials, then start the
services:

```
cd release/oci
docker compose up
```

Use `docker compose pull` to update the nightly image.

## Software tests

Run Python linters and software tests:

```
poe check
```

A few tests use external programs and are skipped when those are missing.
The PDF tests need [PDFtk], see {ref}`install-minimum-requirements`, and the
Espacenet tests need Microsoft Edge:

```
playwright install --with-deps msedge
```

Run JavaScript software tests:

```
poe test-js
```

### JavaScript coverage

Run JavaScript software tests with coverage reporting:

```
poe test-js-coverage
```

This builds the UI bundles with full source maps, records Chromium coverage
while the Playwright tests run, and writes an HTML report and `lcov.info` to
`.coverage-reports/js/`. CI uploads `lcov.info` to Codecov under the
`javascript` flag, alongside the Python coverage.

Run Nginx/Lua software tests (this requires an installation of Lua and Luarocks):

```
make test-nginx
```

## Run tests in parallel

This will cut down execution time by factor 2:

```
poe test-parallel
```

## Run tests, advanced

Run test suite with coverage reporting:

```
poe test-coverage
```

In order to improve performance, the test harness employs the same resource
caching subsystem as the main application. By default, it will be enabled.
To disable that, use the `--app-cache-backend=memory` option, e.g. like:

```
poe test-coverage --app-cache-backend=memory
```

Run selected tests:

```
pytest tests/access/ificlaims
pytest tests/access/depatech
pytest -k test_normalize
```

Or run `pytest` directly, like:

```
pytest -vvv --cov -k normalize
```

In order to skip tests making upstream network requests, or which are otherwise
slow, use:

```
pytest -vvv -m "not slow"
```

:::{note}
Please note that by default, test cases needing access to upstream data
sources will be skipped. In order to run them, you will have to properly
configure respective access credentials by setting corresponding
environment variables before invoking the test suite. The documentation
about the {ref}`cli` shows how to do that.
:::
