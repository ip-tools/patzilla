(connect-dpmaregister)=

# DPMAregister

PatZilla uses
[DPMAregister](https://www.dpma.de/en/ip-search/databases/dpmaregister), the
official German register for patents, utility models, trade marks, and designs,
to add legal and procedural register information to document views.

## About

DPMAregister is the official online register maintained by the German Patent
and Trade Mark Office (DPMA). It provides bibliographic data and legal or
procedural status information. Register entries link to published documents in
DEPATISnet.

PatZilla uses a screen-scraping adapter to resolve document numbers and fetch
register information.

## Coverage

PatZilla currently retrieves register data for patent documents. The adapter
implements the `patent` register type; utility models, trade marks, and designs
are not exposed yet.

Register links are most reliable for DE and WO publication numbers.

(connect-dpmaregister-credentials)=

## Credentials

No credentials are required. DPMAregister is free to access.

## Configuration

DPMAregister is an auxiliary register service available without configuration.
It does not use an entry in `[ip_navigator] datasources` and has no
`[datasource:...]` section.

## Advanced configuration

(connect-dpmaregister-system-wide)=

### System-wide

Not applicable. There are no system-wide settings.

(connect-dpmaregister-per-user)=

### Per-user

Not applicable. DPMAregister does not use credentials.

(connect-dpmaregister-usage)=

## Usage

In the document view, open the "DPMAregister" action in the legal links menu,
or press `Shift+Alt+D`.

The HTTP API accepts a document number and a format:

```
/api/dpma/register/patent/{document}?format=json
```

Supported formats are `xml`, `json`, `json-raw`, `html`, `html-compact`, `pdf`,
and `url`. For example:

```
curl 'http://localhost:6543/api/dpma/register/patent/DE19630877?format=json'
```

The command line interface provides the same data:

```
dpmaregister fetch DE19630877 --format=json
```

To jump directly to the register entry:

```
/office/dpma/register/publication/{document}?redirect=true
```

## Limitations

- The adapter currently supports the `patent` register type only.
- DPMAregister is a screen-scraped service, so upstream changes can break the
  adapter.
- Lookups are based on document numbers. There is no arbitrary register search.
- Register data and availability depend on DPMAregister.

## Resources

- [DPMAregister](https://www.dpma.de/en/ip-search/databases/dpmaregister)
- [DPMAregister search interface](https://register.dpma.de/DPMAregister/Uebersicht?lang=en)
- [DEPATISnet](https://www.dpma.de/en/ip-search/databases/depatisnet)
- [DPMA](https://www.dpma.de/en/)
