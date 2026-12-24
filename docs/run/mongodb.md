(run-mongodb)=

# MongoDB

PatZilla stores user accounts, sessions, and application cache data in MongoDB
when configured. It can run without MongoDB using a local filesystem cache, but
user accounts, sessions, usage metrics, and shared caches require it.

## Run locally

If MongoDB is already running on your machine, skip this step. Otherwise,
install it system-wide or run an ad-hoc instance in the current directory:

```bash
mkdir -p ./var/lib/mongodb
mongod --dbpath=./var/lib/mongodb
```

Use `make mongodb` in a development sandbox to start MongoDB with Docker.

## Run with Docker or Podman

Start MongoDB in a container and store its data in a local directory:

::::{tab-set}

:::{tab-item} Docker
```bash
mkdir -p ./var/lib/mongodb
docker run --rm --name patzilla-mongodb \
    --publish=27017:27017 \
    --volume "$PWD/var/lib/mongodb:/data/db" \
    docker.io/mongo:9
```

The process runs in the foreground and stops when you press `Ctrl+C`. Add
`--detach` to run it in the background, then stop it with
`docker stop patzilla-mongodb`.
:::

:::{tab-item} Podman
Podman uses the same OCI image. Add `:Z` to the volume mount on systems with
SELinux enabled:

```bash
mkdir -p ./var/lib/mongodb
podman run --rm --name patzilla-mongodb \
    --publish=27017:27017 \
    --volume "$PWD/var/lib/mongodb:/data/db:Z" \
    docker.io/mongo:9
```

Add `--detach` to run Podman in the background, then stop it with
`podman stop patzilla-mongodb`.
:::

::::

## Configure PatZilla

Point PatZilla at the local MongoDB instance and configure the cache using
environment variables:

```bash
export PATZILLA_DATABASE_URI=mongodb://localhost:27017/patzilla
export PATZILLA_CACHE_URI=mongodb://localhost:27017/beaker.cache
patzilla serve
```

Without `PATZILLA_CACHE_URI`, PatZilla uses a local filesystem cache that is
not shared between hosts and loses its contents if the cache directory is
cleaned.

### Advanced configuration

Alternatively, configure both settings in the `[app:main]` section of
`patzilla.ini`:

```ini
mongodb.patzilla.uri = mongodb://localhost:27017/patzilla
cache.url = mongodb://localhost:27017/beaker.cache
```

See {ref}`mongodb-configuration` for database settings and user provisioning.
