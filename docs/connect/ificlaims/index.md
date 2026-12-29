(connect-ificlaims)=

# IFI CLAIMS Direct

```{include} ../../resources.md
```

PatZilla uses [CLAIMS® Direct][claims direct], the professional patent data
service by [IFI CLAIMS Patent Services][ifi claims], to provide professional
access to patent information and worldwide full-text search.

## About

CLAIMS® Direct offers more than 70 sources of patent data in one integrated
format. Companies and researchers around the world trust CLAIMS® Direct to be
the back-end engine behind their software and analytic tools.

IFI offers a number of different licensing, data coverage and
[deployment options]. For more detailed information, please refer to their
[FAQ] page.

## Coverage

The CLAIMS® Direct database collection includes data from 90+ countries and is
always expanding. It is continually updated to bring you the most current
information. On average, 200,000 new records and 8-10 million record updates
are added every month.

It contains searchable full texts for publications from 22 patent offices
worldwide (AT, BE, BR, CA, CH, CN, DE, DK, EP, ES, FI, FR, GB, IN, JP, KR, LU,
NL, RU, TW, US, WO). This data gets accompanied by bibliographic data and
abstracts from the DOCDB database as well as legal information from 60 patent
offices from the INPADOC database.

All of the data in CLAIMS® Direct is obtained from publicly available record
sources, such as government patent offices. For more information, visit their
[data collection] page.

(connect-ificlaims-credentials)=

## Credentials

### Account registration

In order to use the CLAIMS® Direct database, you have to get in contact with
IFI. They offer a 30-day free trial for you to preview the database that comes
with an onboarding and written trial guide.

Please follow up at: <https://www.ificlaims.com/contact-us/>

## Configuration

IFI CLAIMS Direct is optional and not enabled by default. Add `ificlaims` to
the `[ip_navigator]` data sources in an advanced configuration file, and
provide the API connection settings using environment variables:

```bash
export IFICLAIMS_API_URI=https://cdws21.ificlaims.com
export IFICLAIMS_API_URI_JSON=https://cdws21.ificlaims.com
export IFICLAIMS_API_USERNAME=acme
export IFICLAIMS_API_PASSWORD=secret
```

With development mode disabled, the navigator only exposes this backend to
users whose `modules` field includes `ificlaims` (or `ifi`). The module controls
navigator visibility, not API authorization; restrict `/api/ificlaims/*` and
`/api/status/upstream/ificlaims/direct` separately when an access boundary is
required. See {ref}`user-model` for module assignment.

IFI CLAIMS full texts are disabled by default even when the data source is
enabled; details are enabled by default for `CN, IN, KR`. Override the
capabilities in the `[datasource:ificlaims]` section when needed.

## Advanced configuration

(connect-ificlaims-system-wide)=

### System-wide

For configuring PatZilla with system-wide CLAIMS® Direct authentication
credentials in a configuration file, configure the `api_uri`, `api_uri_json`,
`api_username`, and `api_password` settings in the
`[datasource:ificlaims]` section:

```ini
[ip_navigator]
datasources = ops, depatisnet, ificlaims

[datasource:ificlaims]

# API connection settings
api_uri      = {ificlaims_api_uri}
api_uri_json = {ificlaims_api_uri_json}
api_username = {ificlaims_api_username}
api_password = {ificlaims_api_password}

# Full texts and additional details
fulltext_enabled   = true
fulltext_countries = BE, CA, CN, FR, GB, IN, JP, KR, LU, NL, RU
details_enabled    = true
details_countries  = CN, IN, KR
```

The `IFICLAIMS_API_URI`, `IFICLAIMS_API_URI_JSON`, `IFICLAIMS_API_USERNAME`,
and `IFICLAIMS_API_PASSWORD` environment variables also work with a
configuration file when the settings are not configured there.
The `fulltext_countries` and `details_countries` defaults match the lists
above and only need to be specified when changing them.

(connect-ificlaims-per-user)=

### Per-user

PatZilla can use per-user credentials for authenticating against the CLAIMS®
Direct API. An example schema for the {ref}`user-model` looks like this:

```
upstream_credentials: {
    ificlaims: {
        api_username: "john.doe",
        api_password: "Tichbeed"
    }
}
```

(connect-ificlaims-usage)=

## Usage

Select "IFI CLAIMS" in the query builder, or use the command line interface:

```
patzilla ificlaims search "text:(wind or solar) and energy"
```

## Limitations

- CLAIMS® Direct is a licensed service. Access requires an IFI account.
- Full texts and additional details are only available for the countries
  configured in `fulltext_countries` and `details_countries`.
- Coverage and update intervals depend on the IFI subscription.

## Resources

- [IFI CLAIMS Patent Services][ifi claims]
- [CLAIMS Direct][claims direct]
- [Data coverage](https://www.ificlaims.com/platform/data-coverage/)
- [Deployment options](https://www.ificlaims.com/platform/deployment/)
- [IFI CLAIMS FAQ](https://www.ificlaims.com/about-us/faqs/)
- [Contact IFI CLAIMS](https://www.ificlaims.com/contact-us/)

[data collection]: https://www.ificlaims.com/platform/data-coverage/
[deployment options]: https://www.ificlaims.com/platform/deployment/
[faq]: https://www.ificlaims.com/about-us/faqs/
