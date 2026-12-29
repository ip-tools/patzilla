(connect-espacenet)=

# EPO Espacenet

PatZilla uses [Espacenet](https://worldwide.espacenet.com/), provided by the
European Patent Office (EPO), to acquire claims and description full texts
that are not available via EPO OPS.

## About

With its worldwide coverage and search features, Espacenet offers free access
to information about inventions and technical developments from 1782 to today.

Espacenet is accessible to beginners and experts and is updated daily. It
contains data on more than 150 million patent documents from around the world.
Supporting information can help you understand whether a patent has been
granted and if it is still in force.

## Coverage

PatZilla uses Espacenet as an auxiliary full-text provider for the document
view. It does not use Espacenet as a search backend.

Full-text retrieval is enabled per country through `fulltext_countries`. The
production configuration blueprint enables DE and US.

(connect-espacenet-credentials)=

## Credentials

No credentials are required. Espacenet is a free service, but users must
respect the EPO Fair use charter.

## Configuration

Espacenet is optional and not enabled by default. Add `espacenet` to the
`[ip_navigator]` data sources in an advanced configuration file. Espacenet
full texts are disabled by default even when the data source is enabled; set
`fulltext_enabled = true` to enable them for the desired countries.

## Advanced configuration

(connect-espacenet-system-wide)=

### System-wide

```ini
[ip_navigator]
datasources = ops, depatisnet, espacenet

[datasource:espacenet]

fulltext_enabled   = true
fulltext_countries = DE, US
```

The `fulltext_countries` default is `DE, US`, so it only needs to be set when
you need a different country list.

PatZilla drives a headless Microsoft Edge through Playwright. Install the
browser once:

```
playwright install msedge
```

On Linux, install the system dependencies as well:

```
playwright install --with-deps msedge
```

(connect-espacenet-per-user)=

### Per-user

Not applicable. Espacenet does not use credentials.

(connect-espacenet-usage)=

## Usage

When a document is opened, PatZilla fetches claims, descriptions, and abstracts
from Espacenet for the countries listed in `fulltext_countries`. The data is
available through the navigator and through these endpoints:

```
/api/espacenet/{patent}/abstract
/api/espacenet/{patent}/claims
/api/espacenet/{patent}/description
```

## Limitations

- Espacenet is not available as a search backend in PatZilla.
- Full texts are only fetched for the countries in `fulltext_countries`.
- Retrieval depends on browser automation and may be rate-limited by Espacenet.
- Automated access is subject to the EPO Fair use charter.

## Resources

- [Espacenet](https://worldwide.espacenet.com/)
- [FAQ on Espacenet](https://www.epo.org/en/service-support/faq)
- [Fair use charter](https://www.epo.org/en/service-support/ordering/fair-use)
- [Coverage, codes and statistics](https://www.epo.org/en/searching-for-patents/data/coverage)
