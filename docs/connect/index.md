(connect)=

# Connect data sources

PatZilla connects to MongoDB for its own state and to third-party services for
patent information. This section covers the configuration file, the data
sources PatZilla can use, and the settings shared by all backends.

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

## Database

Please edit the `patzilla.ini` created above and have a look at the `[app:main]`
section. The database configuration settings for connecting to a MongoDB daemon
are:

```
# Database configuration
mongodb.patzilla.uri = mongodb://localhost:27017/patzilla

# Cache settings
cache.url = mongodb://localhost:27017/beaker.cache
```

## User database

To provision user accounts, please refer to the {ref}`user-model`.

:::{hint}
When running PatZilla in development mode, you might want to skip this step.
:::

## Supported data sources

PatZilla uses different API services for accessing patent information. Some
primary data sources are obligatory, some are optional.

| Data source | Identifier | Required | Credentials |
| --- | --- | --- | --- |
| {ref}`EPO Open Patent Services <connect-ops>` | `ops` | Yes | Consumer key and secret |
| {ref}`EPO Espacenet <connect-espacenet>` | `espacenet` | No | None |
| {ref}`DPMA DEPATISnet <connect-depatisnet>` | `depatisnet` | No | None |
| {ref}`DPMA DEPATISconnect <connect-depatisconnect>` | `depatisconnect` | No | None |
| {ref}`IFI CLAIMS Direct <connect-ificlaims>` | `ificlaims` | No | API account |
| {ref}`MTC depa.tech <connect-depatech>` | `depatech` | No | API account |
| {ref}`USPTO Open Data Portal <connect-uspto>` | `uspto` | No | API key |

## Enable data sources

Enable the backends you want to use in the `[ip_navigator]` section of the
configuration file:

```
[ip_navigator]
datasources = ops, depatisnet, espacenet
```

The identifiers are comma-separated and must match the names in the table
above. EPO OPS is the default search backend, but only `ops` is obligatory.

Optional search backends are only enabled for users whose `modules` field
grants access, for example `ificlaims` (or `ifi`), `depatech`, or `uspto`.
Development mode enables all configured backends for every user. See
{ref}`user-model` for provisioning accounts.

## Data source settings

Backend-specific settings live in a `[datasource:<identifier>]` section, for
example `[datasource:ops]` or `[datasource:uspto]`. The documentation page of
each backend lists its complete settings.

### Full texts and details

Every backend accepts the following optional settings. They tell the navigator
which full texts and details are available, so it can hide links that would not
return data.

| Setting | Description |
| --- | --- |
| `fulltext_enabled` | Whether the backend provides full texts. |
| `fulltext_countries` | Comma-separated country codes with full texts. |
| `details_enabled` | Whether the backend provides additional details. |
| `details_countries` | Comma-separated country codes with additional details. |

Only these fields are published to the browser. Credentials and upstream API
URIs remain on the server side.

### Credentials

System-wide credentials are configured in the `[datasource:<identifier>]`
section. Vendor-wide overrides use `[datasource:<identifier>:<vendor>]`.
PatZilla resolves credentials in this order:

1. Per-user credentials from the user document.
2. Vendor-wide credentials from the vendor configuration.
3. System-wide credentials from the configuration file.
4. Machine-wide credentials from environment variables.

Optional backends without credentials are skipped. EPO OPS requires
credentials for every search request.

### Per-user credentials

Per-user credentials are stored in the `upstream_credentials` field of the
user document. See {ref}`user-model` for provisioning accounts. Each backend
page shows the exact schema for its data source.

```{toctree}
:hidden: true
:maxdepth: 1

ops/index
espacenet/index
depatisnet/index
depatisconnect/index
ificlaims/index
depatech/index
uspto/index
```
