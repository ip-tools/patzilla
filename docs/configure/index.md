(configure)=

# Configure

Welcome. PatZilla is designed to fit into very different environments, from a
development sandbox on a laptop to a production deployment behind a reverse
proxy. A careful configuration is what turns a working installation into a
reliable service: it keeps credentials out of the browser, protects user
accounts, and makes searches, caches, and document delivery predictable.

This section covers the application-level settings that every installation
needs. Please read it before exposing PatZilla to users. For a quick start, the
production blueprint below is a good foundation; review the remaining settings
before going live.

## Configuration file

Blueprints of configuration files for running PatZilla in development and
production mode are shipped with the Python package.

In order to copy the *production* PatZilla configuration blueprint to the
designated location, issue:

```
patzilla make-config production > /path/to/patzilla.ini
```

:::{important}
Always use the *production* configuration blueprint, as outlined above, when
installing PatZilla from PyPI or Docker. The *development* blueprint is only
suitable for the {ref}`development sandbox <install-sandbox>`, see
{ref}`development-mode`.
:::

## Database and user accounts

PatZilla stores application state, user accounts, and cache data in MongoDB.
See {ref}`mongodb-configuration` for connection settings, caching, and user
provisioning.

## Next steps

- Configure {ref}`MongoDB and user accounts <mongodb-configuration>`.
- Connect {ref}`data sources <connect>`.
- Learn how to {ref}`run PatZilla <running>`.

```{toctree}
:hidden: true
:maxdepth: 1

database/mongodb
```
