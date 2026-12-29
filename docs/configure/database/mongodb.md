(mongodb-configuration)=

# MongoDB

PatZilla runs without MongoDB, using a local filesystem cache by default.
Configure MongoDB when you need user accounts, sessions, usage metrics, or a
shared application cache across server processes and hosts.

## Enable with environment variables

Enable the user database and MongoDB cache without a configuration file:

```bash
export PATZILLA_DATABASE_URI=mongodb://localhost:27017/patzilla
export PATZILLA_CACHE_URI=mongodb://localhost:27017/beaker.cache
patzilla serve
```

`PATZILLA_DATABASE_URI` maps to `mongodb.patzilla.uri`, and
`PATZILLA_CACHE_URI` maps to `cache.url`. A MongoDB cache URI automatically
selects the MongoDB cache backends with baseline regions and expiration times.
Without a cache configuration, PatZilla uses the local filesystem cache, which
is shared by processes and hosts using the same filesystem path and loses its
contents if the cache directory is cleaned. Deployments with different upstream
credentials or endpoints should not share a cache path. Running without a
persistent cache repeats upstream requests, increases latency, and consumes
upstream API quota.

## User database

User accounts are stored in the configured MongoDB database. Provision them
with the `patzilla-user` command:

```bash
export PATZILLA_DATABASE_URI=mongodb://localhost:27017/patzilla
patzilla-user add --fullname "John Doe" --username "john.doe@example.org" --password "john123"
```

See {ref}`user-model` for importing users, enabling modules, and adding
per-user data source credentials.

:::{hint}
When running PatZilla in development mode, you might want to skip this step.
:::

## Advanced configuration

Configure both connections in the `[app:main]` section of `patzilla.ini`:

```ini
# Database configuration
mongodb.patzilla.uri = mongodb://localhost:27017/patzilla

# Cache settings
cache.url = mongodb://localhost:27017/beaker.cache
```

The production blueprint also defines the cache regions and expiration times.
Adjust them in the same section when your deployment needs different caching
behavior. Environment variables `PATZILLA_DATABASE_URI` and
`PATZILLA_CACHE_URI` override these values.

Provision users against a configuration file by clearing the environment
overrides first and pointing `PATZILLA_CONFIG` to it:

```bash
unset PATZILLA_DATABASE_URI PATZILLA_CACHE_URI
export PATZILLA_CONFIG=/path/to/patzilla.ini
patzilla-user add --fullname "John Doe" --username "john.doe@example.org" --password "john123"
```

## Backups

See {ref}`mongodb-backup` for a backup recipe using backupninja.

## Operations

- To install and start MongoDB, see the {ref}`MongoDB guide <run-mongodb>`.
- To back up the database, see {ref}`mongodb-backup`.
