(mongodb-configuration)=

# MongoDB

PatZilla stores application state, user accounts, and cache data in MongoDB.
Configure both connections in the `[app:main]` section of `patzilla.ini`:

```
# Database configuration
mongodb.patzilla.uri = mongodb://localhost:27017/patzilla

# Cache settings
cache.url = mongodb://localhost:27017/beaker.cache
```

The production blueprint also defines the cache regions and expiration times.
Adjust them in the same section when your deployment needs different caching
behavior.

## User database

User accounts are stored in the same MongoDB database. Provision them with the
`patzilla-user` command:

```bash
export PATZILLA_CONFIG=/path/to/patzilla.ini
patzilla-user add --fullname "John Doe" --username "john.doe@example.org" --password "john123"
```

See {ref}`user-model` for importing users, enabling modules, and adding
per-user data source credentials.

:::{hint}
When running PatZilla in development mode, you might want to skip this step.
:::

## Backups

See {ref}`mongodb-backup` for a backup recipe using backupninja.

## Operations

- To install and start MongoDB, see the {ref}`MongoDB guide <run-mongodb>`.
- To back up the database, see {ref}`mongodb-backup`.
