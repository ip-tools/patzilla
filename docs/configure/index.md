(configure)=

# Configure

:::{div} sd-text-muted
From laptop sandbox to production deployment.
:::

PatZilla is designed to fit into very different environments, from a
development sandbox on a laptop to a production deployment behind a reverse
proxy. It starts with sensible built-in defaults, and a careful configuration
keeps credentials out of the browser, protects user accounts, and makes
searches, caches, and document delivery predictable.

This section covers the application-level settings that every installation
needs. Review it before exposing PatZilla to users.

::::{grid} 1 2 2 3
:gutter: 3

:::{grid-item-card} Configuration file
:link: configure-file
:link-type: ref
Run without configuration, or create a production blueprint with
`patzilla make-config`.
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

## Zero configuration

PatZilla runs without a configuration file. EPO OPS and DEPATISnet are the
default data sources, and EPO OPS credentials are obligatory for searching:

```bash
export OPS_API_CONSUMER_KEY=your-consumer-key
export OPS_API_CONSUMER_SECRET=your-consumer-secret
patzilla serve
```

The zero-configuration variant provides these defaults:

- `ip_navigator.datasources` is `ops, depatisnet`.
- EPO OPS full texts are enabled for its standard country list.
- Espacenet and IFI CLAIMS Direct full texts are disabled by default. Other
  capability defaults for full texts and details come from the application and
  can be overridden per data source.
- No MongoDB database is configured, so user accounts, sessions, and usage
  metrics are unavailable. Projects remain in browser-local storage.
- Upstream responses are cached in a local filesystem cache in the user's
  platform cache directory, discovered with `platformdirs`, for example
  `~/.cache/patzilla/cache` on Linux or `~/Library/Caches/patzilla/cache` on
  macOS.

The local filesystem cache persists upstream responses across restarts. It is
shared by server processes and hosts that use the same filesystem path,
including network-mounted home directories or a shared `XDG_CACHE_HOME`. Cache
directories and files use the process permissions of the server account, so
protect them with appropriate filesystem permissions when other local users
can access the cache location. Deployments with different upstream credentials
or endpoints should not share a cache path; use distinct cache directories or
backends when isolation is required. Running without a caching backend, or
with an ephemeral cache, repeats upstream requests, increases latency,
consumes EPO OPS traffic quota, and loses cached documents on restart. The
MongoDB cache backend is selected by a MongoDB `PATZILLA_CACHE_URI`; a
`memory://` URI selects an in-memory cache. The environment variable overrides
top-level and region-specific cache URLs and explicit region types, so
operators do not need to remove `cache.*.url` or `cache.*.type` entries from a
configuration file when switching backends through the environment.

Essential application settings can be provided through environment variables:

| Variable | Configuration setting |
| --- | --- |
| `PATZILLA_DATABASE_URI` | `mongodb.patzilla.uri` |
| `PATZILLA_CACHE_URI` | `cache.url` |

Data source credentials also have dedicated environment variables, listed in
{ref}`connect-data-source-settings`. Database and cache settings configured
through environment variables override the corresponding values in a
configuration file.

(configure-file)=

## Advanced configuration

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

Configuration files enable additional data sources, MongoDB, branding,
reverse-proxy settings, development mode, and fine-grained data source
capabilities. Start PatZilla with the file, or point to it using
`PATZILLA_CONFIG`:

```bash
patzilla serve /path/to/patzilla.ini
```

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
