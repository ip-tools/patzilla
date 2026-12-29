(install-development)=

(install-sandbox)=

(run-patzilla-from-source)=

# Sandbox

This guide sets up a development sandbox from a source checkout. Use it when
you want to contribute to PatZilla, run the test suite, or work on the
documentation.

## Prerequisites

The sandbox has the same system requirements as a regular installation. Follow
{ref}`install-minimum-requirements` first, then install the development
programs.

## Acquire sources

```bash
git clone https://github.com/ip-tools/patzilla.git
cd patzilla
```

## Set up Python

Create a Python virtual environment and install the development and test
extras:

```bash
uv venv --python 3.15 --seed .venv
source .venv/bin/activate
uv pip install --editable='.[develop,test]'
```

Use `.[develop,test,docs]` when working on the documentation.

(build-javascript-bundles)=

## Set up JavaScript

PatZilla uses Node.js 24 and Yarn 4. Enable Corepack and install the
dependencies:

```bash
corepack enable
yarn install --immutable
```

Start the bundler in development mode to rebuild files on change:

```bash
poe watch-js
```

## Configure

For a configuration-less start, see {ref}`configure`. The development sandbox
uses a local configuration file to enable development mode, unminified assets,
and the local MongoDB setup. Create it from the development blueprint:

```bash
cp src/patzilla/config/development.ini.tpl src/patzilla/config/development-local.ini
```

Edit `src/patzilla/config/development-local.ini` according to your
environment, including data source credentials.

(development-mode)=

### Development mode

The development blueprint enables `development_mode`, so PatZilla serves the
unminified JavaScript assets directly from the source tree. This supports live
reloading and debugging while working on the source code.

:::{important}
Development mode is only suitable for this sandbox setup. The Python package
and container images include only the minified assets. Enabling
`development_mode` on a package or container installation makes the
application fail to serve requests with an `Internal Server Error`. The server
log then contains an error like:

```
TemplateLookupException: Can not locate template for uri 'patzilla.navigator:templates/urlcleaner.js'
```

To resolve the error, recreate the configuration file using the *production*
blueprint, see {ref}`configure`, or set `development_mode = false` in the
configuration file.
:::

## Run the application

Start MongoDB in a separate terminal:

```bash
make mongodb
```

Start the web application with automatic reload:

```bash
poe watch-py
```

Open <http://localhost:6543/navigator/> in your browser.

To run the bundled Nginx reverse proxy, use `make nginx` and open
<http://localhost:6544>.

## Run software tests

Run Python linters and tests:

```bash
poe check
```

Some tests use external programs. The Espacenet tests need Microsoft Edge and
are skipped when it is missing:

```bash
playwright install --with-deps msedge
```

Run JavaScript browser tests:

```bash
poe test-js
```

Run JavaScript tests with coverage reporting:

```bash
poe test-js-coverage
```

This builds the UI bundles with full source maps, records Chromium coverage
while the Playwright tests run, and writes an HTML report and `lcov.info` to
`.coverage-reports/js/`.

Run Nginx/Lua tests:

```bash
make test-nginx
```

Useful test variations:

```bash
# Run tests in parallel.
poe test-parallel

# Run tests with coverage reporting.
poe test-coverage

# Skip slow tests and tests that call upstream services.
pytest -m "not slow"

# Run selected tests.
pytest tests/access/ificlaims
pytest -k normalize
```

Tests that access upstream data sources are skipped unless the corresponding
credentials are configured in the environment. See {ref}`cli` for the
environment variables.

(build-docker-image)=

## Build the container image

The OCI image configuration lives in `release/oci`. Build the image from the
project root:

```bash
docker build --file release/oci/Dockerfile --tag local/patzilla .
```

Run the image self-test:

```bash
docker compose --file release/oci/test.yml build
docker compose --file release/oci/test.yml run --rm sut
docker compose --file release/oci/test.yml down --volumes --remove-orphans
```

For a sandbox instance with data source credentials, copy the environment
blueprint, enable the providers you need, and fill in their credentials:

```bash
cp release/oci/.env.example release/oci/.env
$EDITOR release/oci/.env
cd release/oci
docker compose up
```

Use `docker compose pull` to update the nightly image.
