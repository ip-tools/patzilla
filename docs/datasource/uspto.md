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

## Usage

Use the `uspto` data source in the query builder, or query the HTTP API
directly:

```shell
curl 'http://localhost:6543/api/uspto/published-data/search?expression=applicationMetaData.applicationNumberText:18045436'
```

Look up a document by patent, publication, or application number:

```shell
curl 'http://localhost:6543/api/uspto/documents/US11646472.json'
```

The command line interface provides the same functionality:

```shell
export USPTO_API_KEY=your-api-key
patzilla uspto search 'applicationMetaData.inventorBag.inventorNameText:Smith'
patzilla uspto document US11646472
```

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

## Limitations

- The ODP Patent Data API covers US applications only.
- Search results are bibliographic. Full-text descriptions and claims remain
  available through other data sources, for example EPO OPS or Espacenet.
- The adapter needs the `pyUSPTO` package. It is installed automatically on
  Python 3.11 and newer. On Python 3.10, `pip` may install an older `pyUSPTO`
  release that also supports the adapter.

[USPTO Open Data Portal (ODP)]: https://data.uspto.gov/
[pyUSPTO]: https://github.com/DunlapCoddingPC/pyUSPTO
[USPTO API key page]: https://data.uspto.gov/apikey
