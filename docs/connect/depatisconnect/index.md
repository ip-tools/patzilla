(connect-depatisconnect)=

# DPMA DEPATISconnect

PatZilla can use
[DEPATISconnect](https://www.dpma.de/recherchieren/datenabgabe), a DPMA service
for retrieving full texts and PDFs, as an auxiliary data source next to
[DEPATISnet](https://www.dpma.de/en/ip-search/databases/depatisnet) search.

## About

DEPATISconnect provides document retrieval for patent offices and service
providers. PatZilla uses the configured DEPATISconnect endpoint to fetch
claims, descriptions, abstracts, and PDFs that are not available from the
search backend.

## Coverage

DEPATISconnect supplies full texts and PDFs for the documents available at the
configured endpoint. The production configuration blueprint enables full texts
for DE and US.

(connect-depatisconnect-credentials)=

## Credentials

No credentials are required. DEPATISconnect is addressed through the configured
API URI.

## Configuration

DEPATISconnect is optional and not enabled by default. Add `depatisconnect` to
the `[ip_navigator]` data sources and configure the endpoint in an advanced
configuration file. Full texts are enabled by default for `DE, US` when the
data source is configured.

## Advanced configuration

(connect-depatisconnect-system-wide)=

### System-wide

```ini
[ip_navigator]
datasources = ops, depatisnet, depatisconnect, espacenet

[datasource:depatisconnect]

# DEPATISconnect endpoint
api_uri = {depatisconnect_api_uri}

# Full texts shipped with the production blueprint
fulltext_enabled   = true
fulltext_countries = DE, US
```

(connect-depatisconnect-per-user)=

### Per-user

Not applicable. DEPATISconnect does not use credentials.

(connect-depatisconnect-usage)=

## Usage

PatZilla uses DEPATISconnect automatically when it needs full texts or PDFs and
the data source is enabled. The data is available through the navigator and
through these endpoints:

```
/api/depatisconnect/{patent}/abstract
/api/depatisconnect/{patent}/claims
/api/depatisconnect/{patent}/description
```

## Limitations

- DEPATISconnect requires a configured API endpoint.
- Coverage depends on the DEPATISconnect instance and its document collections.
- Full texts are only fetched for the countries in `fulltext_countries`.

## Resources

- [DEPATISnet](https://depatisnet.dpma.de/DepatisNet/)
- [DPMA](https://www.dpma.de/en/)
