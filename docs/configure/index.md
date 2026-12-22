(configure)=

# Configure

:::{div} sd-text-muted
From laptop sandbox to production deployment.
:::

PatZilla is designed to fit into very different environments, from a
development sandbox on a laptop to a production deployment behind a reverse
proxy. A careful configuration keeps credentials out of the browser, protects
user accounts, and makes searches, caches, and document delivery predictable.

This section covers the application-level settings that every installation
needs. Review it before exposing PatZilla to users.

::::{grid} 1 2 2 3
:gutter: 3

:::{grid-item-card} Configuration file
:link: configure-file
:link-type: ref
Create a production configuration blueprint with `patzilla make-config`.
:::

:::{grid-item-card} MongoDB
:link: mongodb-configuration
:link-type: ref
Configure database connections, caching, and backups.
:::

:::{grid-item-card} User accounts
:link: user-model
:link-type: ref
Provision users, assign modules, and manage per-user credentials.
:::

:::{grid-item-card} Data sources
:link: connect
:link-type: ref
Enable search backends and configure their credentials.
:::

:::{grid-item-card} Running PatZilla
:link: running
:link-type: ref
Start the web server and configure the reverse proxy.
:::
::::

(configure-file)=

## Configuration file

Blueprints of configuration files for development and production mode are
shipped with the Python package. Create the *production* blueprint:

```bash
patzilla make-config production > /path/to/patzilla.ini
```

:::{important}
Always use the *production* configuration blueprint when installing from PyPI
or a container image. The *development* blueprint is only suitable for the
{ref}`development sandbox <install-sandbox>`, see {ref}`development-mode`.
:::

For a Docker Compose setup, `patzilla make-config production
--flavor=docker-compose` adjusts the MongoDB and cache URLs to the `mongodb`
service hostname.

## Next steps

- Configure {ref}`MongoDB and user accounts <mongodb-configuration>`.
- Connect {ref}`data sources <connect>`.
- Learn how to {ref}`run PatZilla <running>`.

```{toctree}
:maxdepth: 1
:hidden:

database/mongodb
../install/user-model
../install/mongodb-backup
```
