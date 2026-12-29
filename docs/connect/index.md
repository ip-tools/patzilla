(connect)=

# Connect

:::{div} sd-text-muted
Many patent data sources, one consistent document view.
:::

PatZilla acquires patent information from third-party data sources. This
section covers the supported backends, how to enable them, and the settings
shared by all of them.

Application-level configuration, including MongoDB and user accounts, is
covered in {ref}`configure`.

## Zero configuration

Without a configuration file, PatZilla enables `ops` and `depatisnet`. EPO OPS
credentials are obligatory for searching and can be provided using
`OPS_API_CONSUMER_KEY` and `OPS_API_CONSUMER_SECRET`. Capability defaults for
all data sources come from the application. Additional backends are enabled
through an advanced configuration file and read credentials from environment
variables where available.

## Data sources

::::{grid} 1 2 2 3
:gutter: 3

:::{grid-item-card} DPMA DEPATISconnect
:link: connect-depatisconnect
:link-type: ref
:img-top: /_static/icons/depatisconnect.svg
:class-img-top: patzilla-card-icon
Auxiliary full texts and PDFs alongside DEPATISnet.
:::

:::{grid-item-card} DPMA DEPATISnet
:link: connect-depatisnet
:link-type: ref
:img-top: /_static/icons/depatisnet.svg
:class-img-top: patzilla-card-icon
German and international patent search through the DEPATISnet interface.
:::

:::{grid-item-card} DPMA DPMAregister
:link: connect-dpmaregister
:link-type: ref
:img-top: /_static/icons/dpmaregister.svg
:class-img-top: patzilla-card-icon
Legal and procedural register information for patent documents.
:::

:::{grid-item-card} EPO Espacenet
:link: connect-espacenet
:link-type: ref
:img-top: /_static/icons/espacenet.svg
:class-img-top: patzilla-card-icon
Auxiliary claims and description full texts for selected authorities.
:::

:::{grid-item-card} EPO Open Patent Services
:link: connect-ops
:link-type: ref
:img-top: /_static/icons/epo-ops.svg
:class-img-top: patzilla-card-icon
Primary search backend for bibliographic data, full texts, images, and PDFs.
:::

:::{grid-item-card} IFI CLAIMS Direct
:link: connect-ificlaims
:link-type: ref
:img-top: /_static/icons/ificlaims.svg
:class-img-top: patzilla-card-icon
Commercial worldwide search with abstracts, full texts, and legal data.
:::

:::{grid-item-card} MTC depa.tech
:link: connect-depatech
:link-type: ref
:img-top: /_static/icons/depa-tech.svg
:class-img-top: patzilla-card-icon
Professional patent data and full-text search for major patent offices.
:::

:::{grid-item-card} USPTO Open Data Portal
:link: connect-uspto
:link-type: ref
:img-top: /_static/icons/uspto-odp.svg
:class-img-top: patzilla-card-icon
US patent applications, file wrapper metadata, and patent PDF downloads.
:::
::::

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

PatZilla enables `ops` and `depatisnet` by default. To enable other backends,
configure the `[ip_navigator]` section of an advanced configuration file:

```ini
[ip_navigator]
datasources = ops, depatisnet, espacenet
```

The identifiers are comma-separated and must match the names in the table
above. EPO OPS is the default search backend, but only `ops` is obligatory.

Optional search backends are only enabled for users whose `modules` field
grants access, for example `ificlaims` (or `ifi`), `depatech`, or `uspto`.
Development mode enables all configured backends for every user. See
{ref}`user-model` for provisioning accounts.

(connect-data-source-settings)=

## Data source settings

Backend-specific settings live in a `[datasource:<identifier>]` section, for
example `[datasource:ops]` or `[datasource:uspto]`. The documentation page of
each backend lists its complete settings.

### Environment variables

PatZilla reads credentials from environment variables when a variable is not
configured in the configuration file. This is also how the official container
image receives credentials. Application-level environment variables such as
`PATZILLA_DATABASE_URI` and `PATZILLA_CACHE_URI` are described in
{ref}`configure`.

| Variable | Data source | Description |
| --- | --- | --- |
| `OPS_API_CONSUMER_KEY` | EPO/OPS | OPS consumer key |
| `OPS_API_CONSUMER_SECRET` | EPO/OPS | OPS consumer secret |
| `IFICLAIMS_API_URI` | IFI CLAIMS Direct | API base URL, e.g. `https://cdws21.ificlaims.com` |
| `IFICLAIMS_API_URI_JSON` | IFI CLAIMS Direct | JSON API base URL, required for claims and description full text |
| `IFICLAIMS_API_USERNAME` | IFI CLAIMS Direct | API username |
| `IFICLAIMS_API_PASSWORD` | IFI CLAIMS Direct | API password |
| `DEPATECH_API_URI` | MTC depa.tech | API base URL, e.g. `https://api.depa.tech` |
| `DEPATECH_API_USERNAME` | MTC depa.tech | API username |
| `DEPATECH_API_PASSWORD` | MTC depa.tech | API password |
| `USPTO_API_KEY` | USPTO Open Data Portal | API key |
| `USPTO_PATENT_DATA_BASE_URL` | USPTO Open Data Portal | Alternative API base URL for development or ODP-compatible endpoints |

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

These capabilities have built-in defaults, so they do not need to be repeated
in a configuration file. EPO OPS full texts are enabled by default. Espacenet
and IFI CLAIMS Direct full texts are disabled by default; enable them in their
`[datasource:<identifier>]` sections when required. Configuration values
override individual defaults.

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
