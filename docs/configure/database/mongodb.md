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

## Operations

- To install and start MongoDB, see {ref}`running`.
- To back up the database, see {ref}`mongodb-backup`.
