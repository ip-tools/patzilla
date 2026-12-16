---
orphan: true
---

```{include} ../resources.md
```

(install-docker)=

# Installation with Docker

## About

This part of the documentation covers running PatZilla from the official OCI
image. Images are published to the GitHub Container Registry as
`ghcr.io/ip-tools/patzilla`, on Git tags, pull requests, and nightly builds.

The image ships with a minimal `/etc/patzilla/patzilla.ini` that requires no
external cache or database. It enables EPO/OPS, IFI CLAIMS Direct, and MTC
depa.tech, and reads their credentials from environment variables. PatZilla
therefore runs standalone, without additional services.

To build the image from source, see {ref}`build-docker-image`.

## Run PatZilla

Provide your EPO/OPS credentials and pass them to the container:

```
export OPS_API_CONSUMER_KEY=...
export OPS_API_CONSUMER_SECRET=...

docker run --rm \
    --env OPS_API_CONSUMER_KEY \
    --env OPS_API_CONSUMER_SECRET \
    --publish=6543:6543 \
    ghcr.io/ip-tools/patzilla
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
export IFICLAIMS_API_USERNAME=...
export IFICLAIMS_API_PASSWORD=...
# Optional: alternative JSON endpoint.
# export IFICLAIMS_API_URI_JSON=...

export DEPATECH_API_URI=https://api.depa.tech
export DEPATECH_API_USERNAME=...
export DEPATECH_API_PASSWORD=...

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
    --publish=6543:6543 \
    ghcr.io/ip-tools/patzilla
```

| Variable | Data source | Description |
| --- | --- | --- |
| `OPS_API_CONSUMER_KEY` | EPO/OPS | OPS consumer key |
| `OPS_API_CONSUMER_SECRET` | EPO/OPS | OPS consumer secret |
| `IFICLAIMS_API_URI` | IFI CLAIMS Direct | API base URL, e.g. `https://cdws21.ificlaims.com` |
| `IFICLAIMS_API_URI_JSON` | IFI CLAIMS Direct | Optional JSON API base URL |
| `IFICLAIMS_API_USERNAME` | IFI CLAIMS Direct | API user name |
| `IFICLAIMS_API_PASSWORD` | IFI CLAIMS Direct | API password |
| `DEPATECH_API_URI` | MTC depa.tech | API base URL, e.g. `https://api.depa.tech` |
| `DEPATECH_API_USERNAME` | MTC depa.tech | API user name |
| `DEPATECH_API_PASSWORD` | MTC depa.tech | API password |

Data sources without credentials stay unavailable. Instead of exporting and
forwarding each variable, you can use `--env-file` to read them from a file.
`release/oci/.env.example` provides a blueprint for Docker Compose.

## Configure

The image starts `patzilla serve /etc/patzilla/patzilla.ini`. To use a full
configuration with MongoDB, persistent caching, additional data sources, or
user accounts, generate a blueprint and mount it:

```
docker run --rm ghcr.io/ip-tools/patzilla make-config production > patzilla.ini
```

Please edit the newly created `patzilla.ini` according to your needs,
specifically the credentials for the OPS service. More details can be found at
{ref}`EPO OPS system-wide configuration <epo-ops-system-wide>`. The blueprint
expects MongoDB at `mongodb://localhost:27017`; adjust
`mongodb.patzilla.uri` and `cache.url` for your environment.

Then, mount it into the container:

```
docker run --rm \
    --env OPS_API_CONSUMER_KEY \
    --env OPS_API_CONSUMER_SECRET \
    --volume=$PWD/patzilla.ini:/etc/patzilla/patzilla.ini:ro \
    --publish=6543:6543 \
    ghcr.io/ip-tools/patzilla
```

```{note}
The built-in configuration does not connect to MongoDB, so user accounts,
sessions, projects, and usage metrics are unavailable. Mount a configuration
with `mongodb.patzilla.uri` to enable them.
```
