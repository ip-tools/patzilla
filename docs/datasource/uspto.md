(datasource-uspto)=
# USPTO Open Data Portal

PatZilla can use the [USPTO Open Data Portal (ODP)] as a data source for US
patent applications and file wrapper metadata. The adapter uses the
[pyUSPTO] client library.

## Setup

Request an API key from the [USPTO API key page], and configure it using
the `[datasource:uspto]` section of the configuration file:

```ini
[ip_navigator]
datasources = ops, depatisnet, espacenet, uspto
datasources_protected_fields = api_consumer_key, api_consumer_secret, api_key, api_uri, api_username, api_password

[datasource:uspto]
api_key = your-api-key
```

Alternatively, provide the key using the `USPTO_API_KEY` environment variable.
When no key is available, PatZilla skips the data source and continues without
it. This also makes the adapter suitable for deployments where credentials are
supplied only conditionally.

For development or an alternative ODP-compatible endpoint, set `api_uri` in the
`[datasource:uspto]` section, or the `USPTO_PATENT_DATA_BASE_URL` environment
variable.

## Usage

Use the `uspto` data source in the query builder, or query the HTTP API
directly:

```shell
curl 'http://localhost:6543/api/uspto/published-data/search?expression=inventorNameText:Smith&limit=25'
```

Expressions use [ODP's Lucene syntax][ODP search API]. The adapter also expands
the short field aliases used by the query builder, for example `patentNumber`,
`inventorNameText`, `filingDate`, and `cpcClassificationBag`, to the fully
qualified ODP field paths. Root fields such as `applicationNumberText` are
passed through unchanged. PatZilla fetches at most 100 documents per request.
When the `range_begin` parameter is present, it fetches the 100-document bucket
containing that rank.

The query builder accepts CPC classifications as a full symbol (`H01L21/02`),
a main group (`H01L21` or `H01L21*`), or a subclass (`H01L`). The adapter
normalizes these values to the fixed-width form ODP stores. Patent-number
criteria accept a `US` prefix, commas, hyphens, kind codes, series-code
application numbers such as `18/511,739`, and PCT application numbers such as
`PCT/US2023/067020`.

Look up a document by patent, publication, or application number:

```shell
curl 'http://localhost:6543/api/uspto/documents/2021138233.json'
```

Bare numbers are normalized before the lookup, so publication number
`2021138233` resolves to `20210138233`. Series-code and PCT application numbers
are looked up directly. Invalid or unsupported numbers return HTTP 400; unknown
documents return HTTP 404.

The command line interface provides the same functionality:

```shell
export USPTO_API_KEY=your-api-key
patzilla uspto search --limit 5 'inventorNameText:Smith'
patzilla uspto document 2021138233
```

Invalid numbers are reported as regular command errors.

## Full document PDFs

Full patent PDFs are downloaded directly from USPTO PPUBS. The adapter obtains
the required `requestToken` from the PPUBS session endpoint, caches it, and
refreshes it when it expires. This path does not need the ODP API key.

PPUBS serves application publications and granted patents from different
collections. The adapter selects `US-PGPUB` for publications such as
`US-20140071638-A1` and `USPAT` for grants such as `US-12776232-B2`. When an
input number has no kind code, common kind codes are tried in order.

If PPUBS does not provide a direct PDF, PatZilla falls back to assembling the
document from page images.

## Technical notes

- The PPUBS API lives at `https://ppubs.uspto.gov/api`. USPTO retired the
  former `/dirsearch-public` endpoints.
- A session is created using `POST /api/users/me/session`. The response yields
  an `x-access-token` header and a case identifier, which is used for searches
  and page images. Expired sessions are renewed transparently.
- Page images accept the access token as `requestToken` query parameter.
  Authenticating image requests through the `x-access-token` header only is
  throttled to one request per ten seconds, which renders assembling
  multi-page documents impracticable.
- Missing documents are reported as `404`, while rate limiting and other
  upstream failures are reported as `503` without caching.

## Limitations

- The ODP Patent Data API covers US applications only.
- Navigator searches and exports include applications with a publication or
  grant number. You can look up an application without either number using the
  document API with its application number.
- Search results are bibliographic. Full-text descriptions and claims remain
  available through other data sources, for example EPO OPS or Espacenet.

[USPTO Open Data Portal (ODP)]: https://data.uspto.gov/
[pyUSPTO]: https://github.com/DunlapCoddingPC/pyUSPTO
[USPTO API key page]: https://data.uspto.gov/apikey
[ODP search API]: https://data.uspto.gov/apis/patent-file-wrapper/search
