```{include} ../../resources.md
```

(install-docker)=

# Installation with Docker

## About

This part of the documentation covers running PatZilla from the official OCI
image. Images are published to the GitHub Container Registry as
`ghcr.io/ip-tools/patzilla:latest` for releases, with event-specific tags on
pull requests and nightly builds.

The image ships with a minimal `/etc/patzilla/patzilla.ini` that requires no
external cache or database. It enables EPO/OPS, DEPATISnet, Espacenet, IFI
CLAIMS Direct, MTC depa.tech, and the USPTO Open Data Portal, reading
credentials from environment variables. PatZilla therefore runs standalone,
without additional services.

To build the image from source, see {ref}`build-docker-image`.

## PDF rendering

The print-to-PDF export uses [Playwright](https://playwright.dev/python/) with
headless Chromium. The image includes the Chromium headless shell, so the
export works without additional setup. Set `PATZILLA_CHROMIUM_EXECUTABLE` to
use a system browser instead.

## Run PatZilla

Provide your EPO/OPS credentials and pass them to the container:

```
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

Then, navigate to <http://localhost:6543/navigator/> in your browser and enjoy
your research.

## More data sources

The built-in configuration enables EPO/OPS, IFI CLAIMS Direct, MTC depa.tech,
DEPATISnet, Espacenet, and the USPTO Open Data Portal. Provide credentials for
the data sources you have access to, and forward them to the container:

```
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

| Variable | Data source | Description |
| --- | --- | --- |
| `OPS_API_CONSUMER_KEY` | EPO/OPS | OPS consumer key |
| `OPS_API_CONSUMER_SECRET` | EPO/OPS | OPS consumer secret |
| `IFICLAIMS_API_URI` | IFI CLAIMS Direct | API base URL, e.g. `https://cdws21.ificlaims.com` |
| `IFICLAIMS_API_URI_JSON` | IFI CLAIMS Direct | JSON API base URL, required for claims and description full text |
| `IFICLAIMS_API_USERNAME` | IFI CLAIMS Direct | API username |
| `IFICLAIMS_API_PASSWORD` | IFI CLAIMS Direct | API password |
| `DEPATECH_API_URI` | MTC depa.tech | API base URL, e.g. `https://api.depa.tech` |
| `DEPATECH_API_USERNAME` | MTC depa.tech | API username |
| `DEPATECH_API_PASSWORD` | MTC depa.tech | API password |
| `USPTO_API_KEY` | USPTO Open Data Portal | API key |

Credential-protected data sources stay unavailable without the required
credentials. Instead of exporting and forwarding each variable, you can use
`--env-file` to read them from a file. `release/oci/.env.example` provides a
blueprint for Docker Compose.

## Configure

The image starts `patzilla serve /etc/patzilla/patzilla.ini`. To use a full
configuration with MongoDB, persistent caching, additional data sources, or
user accounts, generate a blueprint and mount it:

```
docker run --rm ghcr.io/ip-tools/patzilla:latest make-config production > patzilla.ini
```

Please edit the newly created `patzilla.ini` according to your needs,
specifically the data source credentials and any other settings you need.
More details can be found at {ref}`EPO OPS system-wide configuration
<connect-ops-system-wide>`. The blueprint enables only EPO/OPS, DEPATISnet, and
Espacenet; add any other data sources to the `datasources` setting and
configure their options. It expects MongoDB at `mongodb://localhost:27017`;
adjust `mongodb.patzilla.uri` and `cache.url` for your environment.

Then, mount it into the container:

```
docker run --rm \
    --env OPS_API_CONSUMER_KEY \
    --env OPS_API_CONSUMER_SECRET \
    --volume=$PWD/patzilla.ini:/etc/patzilla/patzilla.ini:ro \
    --publish=6543:6543 \
    ghcr.io/ip-tools/patzilla:latest
```

```{note}
The built-in configuration does not connect to MongoDB, so user accounts,
sessions, and usage metrics are unavailable. Projects can still be created and
reloaded using browser-local storage. Mount a configuration with
`mongodb.patzilla.uri` to enable the server-side features.
```
