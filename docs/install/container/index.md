(install-container)=

# Container

PatZilla publishes official OCI container images to the GitHub Container
Registry. The images ship with a minimal configuration and run standalone, so
you can start researching without additional services. Images are published as
`ghcr.io/ip-tools/patzilla:latest` for releases, with event-specific tags on
pull requests and nightly builds.

The image ships with a minimal `/etc/patzilla/patzilla.ini` that only enables
all available data sources: EPO OPS, DEPATISnet, Espacenet, IFI CLAIMS Direct,
MTC depa.tech, and the USPTO Open Data Portal. Capability defaults and cache
settings come from the application, and credentials are read from environment
variables. PatZilla therefore runs standalone, without additional services or
a database. Full texts are enabled by default for EPO OPS; enable IFI CLAIMS
full texts in an advanced configuration when needed. Espacenet full texts
additionally require Microsoft Edge through Playwright: the Chromium headless
shell in the image is used for PDF export and is not sufficient for Espacenet.
Build a derived image that installs Edge with `playwright install --with-deps
msedge`, or provide a compatible Edge installation. See
{ref}`EPO Espacenet <connect-espacenet>`.

The image runs with Docker or Podman. To build the image from source, see
{ref}`build-docker-image`.

## PDF rendering

The print-to-PDF export uses [Playwright](https://playwright.dev/python/) with
headless Chromium. The image includes the Chromium headless shell, so the
export works without additional setup. Set `PATZILLA_CHROMIUM_EXECUTABLE` to
use a system browser instead.

## Run PatZilla

Provide your EPO/OPS credentials and pass them to the container:

```bash
export OPS_API_CONSUMER_KEY=...
export OPS_API_CONSUMER_SECRET=...

docker run --rm \
    --env OPS_API_CONSUMER_KEY \
    --env OPS_API_CONSUMER_SECRET \
    --publish=6543:6543 \
    ghcr.io/ip-tools/patzilla:latest
```

The `--env NAME` form forwards the variable from your shell into the container.
Use `--env NAME=value` to set it explicitly, or `--env-file` to read it from a
file.

Then, navigate to <http://localhost:6543/navigator/> in your browser.

## More data sources

The built-in configuration enables EPO/OPS, IFI CLAIMS Direct, MTC depa.tech,
DEPATISnet, Espacenet, and the USPTO Open Data Portal. Provide credentials for
the data sources you have access to, and forward them to the container:

```bash
export OPS_API_CONSUMER_KEY=...
export OPS_API_CONSUMER_SECRET=...

export IFICLAIMS_API_URI=https://cdws21.ificlaims.com
# Required for claims and description full text.
# The base URI suffices for other IFI operations.
export IFICLAIMS_API_URI_JSON=...
export IFICLAIMS_API_USERNAME=...
export IFICLAIMS_API_PASSWORD=...

export DEPATECH_API_URI=https://api.depa.tech
export DEPATECH_API_USERNAME=...
export DEPATECH_API_PASSWORD=...

export USPTO_API_KEY=...

docker run --rm \
    --env OPS_API_CONSUMER_KEY \
    --env OPS_API_CONSUMER_SECRET \
    --env IFICLAIMS_API_URI \
    --env IFICLAIMS_API_URI_JSON \
    --env IFICLAIMS_API_USERNAME \
    --env IFICLAIMS_API_PASSWORD \
    --env DEPATECH_API_URI \
    --env DEPATECH_API_USERNAME \
    --env DEPATECH_API_PASSWORD \
    --env USPTO_API_KEY \
    --publish=6543:6543 \
    ghcr.io/ip-tools/patzilla:latest
```

Credential-protected data sources stay unavailable without the required
credentials. Instead of exporting and forwarding each variable, you can use
`--env-file` to read them from a file. `release/oci/.env.example` provides a
blueprint for Docker Compose. See {ref}`Data source settings
<connect-data-source-settings>` for the complete list of environment variables.

## Advanced configuration

The image starts `patzilla serve /etc/patzilla/patzilla.ini`. To enable
MongoDB for user accounts, sessions, usage metrics, and a shared cache without
a configuration file, forward the corresponding environment variables. Replace
`patzilla-mongodb` with a hostname or address reachable from the PatZilla
container; for example, start MongoDB and PatZilla on the same user-defined
Docker network and use the MongoDB container name:

```bash
mkdir -p ./var/lib/mongodb
docker network create patzilla
docker run --detach --rm --name patzilla-mongodb --network patzilla \
    --volume="$PWD/var/lib/mongodb:/data/db" \
    docker.io/mongo:9

docker run --rm --network patzilla \
    --env OPS_API_CONSUMER_KEY \
    --env OPS_API_CONSUMER_SECRET \
    --env PATZILLA_DATABASE_URI=mongodb://patzilla-mongodb:27017/patzilla \
    --env PATZILLA_CACHE_URI=mongodb://patzilla-mongodb:27017/beaker.cache \
    --publish=6543:6543 \
    ghcr.io/ip-tools/patzilla:latest
```

Startup does not create a user account. Provision one on the same container
network by overriding the entrypoint, and replace the example password with a
unique, strong secret. The `localhost` examples in {ref}`user-model` apply to
host installations and do not reach the container network:

```bash
docker run --rm --network patzilla \
    --entrypoint patzilla-user \
    --env PATZILLA_DATABASE_URI=mongodb://patzilla-mongodb:27017/patzilla \
    ghcr.io/ip-tools/patzilla:latest \
    add --fullname "John Doe" --username "john.doe@example.org" \
    --password 'replace-with-a-unique-strong-password'
```

Stop MongoDB afterwards with `docker stop patzilla-mongodb`. See the
{ref}`MongoDB guide <run-mongodb>` for Podman examples.

Without `PATZILLA_CACHE_URI`, the image uses its local filesystem cache. That
cache is not shared between containers and is lost when the container is
recreated. For a full configuration file with branding, reverse-proxy settings,
or explicit data source capabilities, generate a blueprint and mount it:

```bash
docker run --rm ghcr.io/ip-tools/patzilla:latest make-config production > patzilla.ini
```

Edit `patzilla.ini` for your environment, especially the data source
credentials. The blueprint enables EPO/OPS, DEPATISnet, and Espacenet; add any
other data sources to `datasources` and configure their options. It expects
MongoDB at `mongodb://localhost:27017`; adjust `mongodb.patzilla.uri` and
`cache.url` as needed. See {ref}`connect-ops-system-wide` for the EPO OPS
settings.

Then mount the configuration into the container:

```bash
docker run --rm \
    --env OPS_API_CONSUMER_KEY \
    --env OPS_API_CONSUMER_SECRET \
    --volume=$PWD/patzilla.ini:/etc/patzilla/patzilla.ini:ro \
    --publish=6543:6543 \
    ghcr.io/ip-tools/patzilla:latest
```

:::{note}
The built-in configuration does not connect to MongoDB, so user accounts,
sessions, and usage metrics are unavailable. Projects can still be created and
reloaded using browser-local storage. Set `PATZILLA_DATABASE_URI` or mount a
configuration with `mongodb.patzilla.uri` to enable the server-side features.
:::
