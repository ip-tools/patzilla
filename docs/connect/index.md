(connect)=

# Connect

PatZilla acquires patent information from third-party data sources. This
section covers the supported backends, how to enable them, and the settings
shared by all of them.

Application-level configuration, including MongoDB and user accounts, is
covered in {ref}`configure`.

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

## Auxiliary services

Some services are used alongside a search backend and do not need an entry in
`[ip_navigator] datasources`:

| Service | Purpose | Credentials |
| --- | --- | --- |
| {ref}`DPMAregister <connect-dpmaregister>` | Legal and procedural register data | None |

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
DPMA DPMAregister <dpmaregister/index>
ificlaims/index
depatech/index
uspto/index
```
