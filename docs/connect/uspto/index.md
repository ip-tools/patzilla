(connect-uspto)=

# USPTO Open Data Portal

PatZilla can use the [USPTO Open Data Portal (ODP)] as a data source for US
patent applications and file wrapper metadata. The adapter uses the
[pyUSPTO] client library.

## About

The USPTO Open Data Portal provides APIs for US patent application data and
file wrapper metadata. PatZilla projects ODP records into its document model
and exposes ODP search results through the navigator and the HTTP API.

## Coverage

The ODP Patent Data API covers US patent applications. PatZilla includes
applications with a publication or grant number in navigator searches and
exports. Search results are bibliographic; full-text descriptions and claims
remain available through other data sources, for example
{ref}`EPO OPS <connect-ops>` or {ref}`EPO Espacenet <connect-espacenet>`.

Full patent PDFs are downloaded from USPTO PPUBS, which serves application
publications and granted patents from different collections.

(connect-uspto-credentials)=

## Credentials

### API key

Request an API key from the [USPTO API key page]. PatZilla uses the key for the
ODP Patent Data API. The PPUBS PDF download path does not need the key.

When no key is available, PatZilla skips the data source and continues without
it. This also makes the adapter suitable for deployments where credentials are
supplied only conditionally.

## Configuration

The USPTO Open Data Portal adapter is optional and not enabled by default. Add
`uspto` to the `[ip_navigator]` data sources in an advanced configuration file,
and provide the API key using an environment variable:

```bash
export USPTO_API_KEY=your-api-key
```

With development mode disabled, the navigator only exposes this backend to
users whose `modules` field includes `uspto`. The module controls navigator
visibility, not API authorization; restrict `/api/uspto/*` and
`/api/status/upstream/uspto/opendata` separately when an access boundary is
required. See {ref}`user-model` for module assignment.

## Advanced configuration

(connect-uspto-system-wide)=

### System-wide

```ini
[ip_navigator]
datasources = ops, depatisnet, espacenet, uspto

[datasource:uspto]

# API connection settings for the USPTO Open Data Portal
api_key = {uspto_api_key}
#api_uri = https://api.uspto.gov
```

The `USPTO_API_KEY` environment variable also works with a configuration file
when the key is not configured there. For development or an alternative
ODP-compatible endpoint, set `api_uri` in the `[datasource:uspto]` section, or
the `USPTO_PATENT_DATA_BASE_URL` environment variable.

(connect-uspto-per-user)=

### Per-user

PatZilla can use per-user API keys. An example schema for the
{ref}`user-model` looks like this:

```
upstream_credentials: {
    uspto: {
        api_key: "your-api-key"
    }
}
```

(connect-uspto-usage)=

## Usage

### Search

Use the `uspto` data source in the query builder, or query the HTTP API
directly:

```
curl 'http://localhost:6543/api/uspto/published-data/search?expression=inventorNameText:Smith&limit=25'
```

Expressions use [ODP's Lucene syntax][ODP search API]. The adapter expands the
short field aliases used by the query builder, for example `patentNumber`,
`inventorNameText`, `filingDate`, and `cpcClassificationBag`, to the fully
qualified ODP field paths. Root fields such as `applicationNumberText` are
passed through unchanged.

PatZilla fetches at most 100 documents per request. When the `range_begin`
parameter is present, it fetches the 100-document bucket containing that rank.

The query builder accepts CPC classifications as a full symbol (`H01L21/02`),
a main group (`H01L21` or `H01L21*`), or a subclass (`H01L`). The adapter
normalizes these values to the fixed-width form ODP stores. Patent-number
criteria accept a `US` prefix, commas, hyphens, kind codes, series-code
application numbers such as `18/511,739`, and PCT application numbers such as
`PCT/US2023/067020`.

### Document lookup

Look up a document by patent, publication, or application number:

```
curl 'http://localhost:6543/api/uspto/documents/2021138233.json'
```

Bare numbers are normalized before the lookup, so publication number
`2021138233` resolves to `20210138233`. Series-code and PCT application
numbers are looked up directly. Invalid or unsupported numbers return HTTP
400; unknown documents return HTTP 404.

### Command line

The command line interface provides the same functionality:

```
export USPTO_API_KEY=your-api-key
patzilla uspto search --limit 5 'inventorNameText:Smith'
patzilla uspto document 2021138233
```

Invalid numbers are reported as regular command errors.

### Full document PDFs

Full patent PDFs are downloaded directly from USPTO PPUBS. The adapter obtains
the required `requestToken` from the PPUBS session endpoint, caches it, and
refreshes it when it expires.

PPUBS serves application publications and granted patents from different
collections. The adapter selects `US-PGPUB` for publications such as
`US-20140071638-A1` and `USPAT` for grants such as `US-12776232-B2`. When an
input number has no kind code, common kind codes are tried in order.

If PPUBS does not provide a direct PDF, PatZilla falls back to assembling the
document from page images.

### Technical notes

- The PPUBS API lives at `https://ppubs.uspto.gov/api`. USPTO retired the
  former `/dirsearch-public` endpoints.
- A session is created using `POST /api/users/me/session`. The response yields
  an `x-access-token` header and a case identifier, which is used for searches
  and page images. Expired sessions are renewed transparently.
- Page images accept the access token as `requestToken` query parameter.
  Authenticating image requests through the `x-access-token` header only is
  throttled to one request per ten seconds, which makes assembling multi-page
  documents impracticable.
- Missing documents are reported as HTTP 404, while rate limiting and other
  upstream failures are reported as HTTP 503 without caching.

## Limitations

- The ODP Patent Data API covers US applications only.
- Navigator searches and exports include applications with a publication or
  grant number. Look up applications without either number through the
  document API instead.
- Search results are bibliographic. Full texts remain available through other
  data sources.
- Full document PDFs depend on the USPTO PPUBS collections and availability.
- The ODP API is subject to USPTO rate limits and terms of use.

## Resources

- [USPTO Open Data Portal (ODP)]
- [USPTO API key page]
- [ODP patent file wrapper search API][ODP search API]
- [pyUSPTO]

[USPTO Open Data Portal (ODP)]: https://data.uspto.gov/
[USPTO API key page]: https://data.uspto.gov/apikey
[ODP search API]: https://data.uspto.gov/apis/patent-file-wrapper/search
[pyUSPTO]: https://github.com/DunlapCoddingPC/pyUSPTO
