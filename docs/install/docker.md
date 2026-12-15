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
external cache or database and reads the EPO/OPS credentials from environment
variables. PatZilla therefore runs standalone, without additional services.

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
