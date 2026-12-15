---
orphan: true
---

```{include} ../resources.md
```

(install-docker)=

# Installation with Docker

## About

This part of the documentation covers the building of Docker images
and running PatZilla within a Docker container.

The OCI image configuration resides in the `release/oci` folder. The image is
built from source using a multi-stage build: Node.js compiles the frontend
bundles, Python builds the wheel package, and the runtime image installs the
package into a virtual environment and runs as an unprivileged user. The
runtime image provides PDFtk (`pdftk-java`), `poppler-utils`, ImageMagick, and
DejaVu fonts for PDF processing, image conversion, and report generation.

Official images are published to the GitHub Container Registry as
`ghcr.io/ip-tools/patzilla`, on Git tags, pull requests, and nightly builds.

## Synopsis

Acquire sources:

```
git clone https://github.com/ip-tools/patzilla
cd patzilla
```

Build Docker image:

```
docker build --file release/oci/Dockerfile --tag local/patzilla .
```

Test drive:

```
docker run --rm -it local/patzilla --version
```

Generate PatZilla configuration file:

```
docker run --rm -it local/patzilla make-config production --flavor=docker-compose > release/oci/patzilla.ini
```

Please edit the newly created `release/oci/patzilla.ini` according to your
needs before starting PatZilla. Specifically, you will need to set credentials
for the OPS service. More details can be found at {ref}`EPO OPS system-wide
configuration <epo-ops-system-wide>`.

After configuring PatZilla, the easiest way to invoke an instance is by using
the provided Docker Compose configuration:

```
cd release/oci
docker compose up
```

Then, navigate to <http://localhost:6543/navigator/> in your browser and enjoy
your research.

## Starting manually

If you don't intend to use the provided Docker Compose configuration, this is
an appropriate snippet that should get you started:

```
docker run --rm -it \
    --volume=$PWD/release/oci/patzilla.ini:/etc/patzilla.ini:ro --publish=6543:6543 \
    local/patzilla
```

## Using a published image

Images published to the GitHub Container Registry can be used without building
them locally:

```
docker run --rm -it \
    --volume=$PWD/release/oci/patzilla.ini:/etc/patzilla.ini:ro --publish=6543:6543 \
    ghcr.io/ip-tools/patzilla
```

The image starts PatZilla using `patzilla serve /etc/patzilla.ini` by default.

```{note}
The "Print" PDF export endpoint renders pages using PhantomJS, which current
Debian releases no longer provide. The image therefore does not include it.
```
