(connect-depatisnet)=

# DPMA DEPATISnet

PatZilla uses
[DEPATISnet](https://www.dpma.de/en/ip-search/databases/depatisnet), the patent
database of the German Patent and Trade Mark Office (DPMA), as an additional
search backend.

## About

DEPATISnet provides access to patent information from the DPMA and other
authorities. PatZilla submits queries through the DEPATISnet web interface and
reads the result lists.

## Coverage

DEPATISnet covers patent publications from Germany and other authorities
available in the DEPATISnet collections. PatZilla uses the data for
bibliographic search results and document details.

(connect-depatisnet-credentials)=

## Credentials

No credentials are required. DEPATISnet is accessible without registration.

## Configuration

DEPATISnet is enabled by default together with EPO OPS, so no configuration
file is required. No `[datasource:depatisnet]` section is needed.

For full texts and PDFs, configure the companion data source
{ref}`DPMA DEPATISconnect <connect-depatisconnect>` separately.

## Advanced configuration

Use the `[ip_navigator]` section when combining DEPATISnet with other
backends:

```ini
[ip_navigator]
datasources = ops, depatisnet, espacenet
```

(connect-depatisnet-system-wide)=

### System-wide

DEPATISnet has no system-wide settings.

(connect-depatisnet-per-user)=

### Per-user

Not applicable. DEPATISnet does not use credentials.

(connect-depatisnet-usage)=

## Usage

Select "DPMA" in the query builder. The query builder supports both DEPATISnet
syntaxes:

- CQL, the default expert syntax.
- IKOFAX, for queries written in the IKOFAX notation.

The HTTP API is available at:

```
/api/depatisnet/published-data/search
/api/depatisnet/published-data/crawl
```

## Limitations

- PatZilla reads the DEPATISnet web interface, so changes upstream can affect
  the adapter.
- DEPATISnet limits result lists and may throttle automated access.
- Results are bibliographic. Full texts are supplied by other backends, for
  example {ref}`DPMA DEPATISconnect <connect-depatisconnect>` or
  {ref}`EPO Espacenet <connect-espacenet>`.

## Resources

- [DEPATISnet](https://depatisnet.dpma.de/DepatisNet/)
- [DPMA](https://www.dpma.de/en/)
