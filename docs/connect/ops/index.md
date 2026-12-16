(connect-ops)=

# EPO Open Patent Services

PatZilla uses the Open Patent Services (OPS) provided by the European Patent
Office (EPO) to acquire bibliographic data, full texts, images, and PDFs of
patent documents. See also <https://ops.epo.org/> for more information about
this service.

## About

Open Patent Services (OPS) is a web service which provides access to the EPO's
raw data via a standardised XML interface. It uses a RESTful architecture.

OPS data is extracted from the EPO's bibliographic, worldwide legal status,
full-text and image databases. It therefore comes from the same sources as the
Espacenet and European Patent Register data. The number of available documents
[recently passed the 100-million mark](https://forums.epo.org/100-million-documents-in-espacenet-7212).

With OPS you can:

- add EPO data to your own software applications or in-house databases
- develop tailor-made clients
- download large volumes of data

## Coverage

OPS supplies bibliographic data and legal status information for patent
documents from around the world. PatZilla additionally enables OPS full texts
for the authorities listed in `fulltext_countries`.

The production configuration blueprint ships this list:

```
EP, WO, AT, BE, BG, CA, CH, CY, CZ, DK, EE, ES, FR, GB, GR, HR, IE, IT, LT,
LU, MC, MD, ME, NO, PL, PT, RO, RS, SE, SK
```

Full texts for other authorities, for example DE and US, can be supplemented
by {ref}`EPO Espacenet <connect-espacenet>`.

(connect-ops-credentials)=

## Credentials

### Account registration

In order to use the EPO OPS 3.2 services, you have to register yourself at the
[EPO Developer Portal] to get authentication credentials for accessing the API.
The steps for registration are:

- Apply for account registration at <https://developers.epo.org/user/register>,
  fulfill and submit the form. Just use the "Non-paying" access method or read
  below for other options.
- Wait until you receive the email confirmation from the EPO Developer Portal.
- Login to the EPO Developer Portal at <https://developers.epo.org/user/login>.
- Select the option "My Apps" in the upper right corner.
- Register a new application by clicking "Add a new App". Use "PatZilla" or
  anything you like as an application name.
- The system will return the API credentials named "Consumer Key" and
  "Consumer Secret".

:::{note}
The "Non-paying" access method currently offers 3.5 GB of traffic volume per
week for free. This is usually sufficient even for intensive research work
performed by a single person.

If you think your usage will exceed this volume, the other option is the
"Paying" access method, which offers unlimited traffic volume for a fee. See
the current EPO price list for details.

In any case, users must respect the Fair use charter for the EPO's online
patent information products.
:::

## Configuration

Add `ops` to the `[ip_navigator]` data sources and store the credentials in the
`[datasource:ops]` section.

(connect-ops-system-wide)=

### System-wide

For configuring PatZilla with system-wide OPS authentication credentials,
please put the "Consumer Key" and "Consumer Secret" values obtained from the
steps above into the PatZilla configuration file:

```
[datasource:ops]

# Application-wide authentication credentials
api_consumer_key    = {ops_api_consumer_key}
api_consumer_secret = {ops_api_consumer_secret}

# Full texts shipped with the production blueprint
fulltext_enabled   = true
fulltext_countries = EP, WO, AT, BE, BG, CA, CH, CY, CZ, DK, EE, ES, FR, GB, GR, HR, IE, IT, LT, LU, MC, MD, ME, NO, PL, PT, RO, RS, SE, SK
```

Alternatively, provide the credentials using the `OPS_API_CONSUMER_KEY` and
`OPS_API_CONSUMER_SECRET` environment variables.

(connect-ops-per-user)=

### Per-user

PatZilla can use per-user credentials for authenticating against the OPS API.
An example schema for the {ref}`user-model` looks like this:

```
upstream_credentials: {
    ops: {
        consumer_key:    "ScirfedyifJiashwOckNoupNecpainLo",
        consumer_secret: "degTefyekDevgew1"
    }
}
```

(connect-ops-usage)=

## Usage

Select "EPO OPS" in the query builder, or use the command line interface:

```
patzilla ops search "txt=(wind or solar) and energy"
```

### Monitor traffic volume

PatZilla provides the API endpoint "OPS usage interface" for investigating the
current and former traffic volume consumption:

```
/api/ops/usage/{kind}/{duration}
```

- `kind` may be one of `current` or `ago`.
- `duration` may be one of `day`, `week`, `month` or `year`.

The same information is available from the command line:

```
patzilla ops usage
```

Accessing `/api/ops/usage/current/week` returns a response like:

```
{
    "message-count": 6186.0,
    "response-size": 79273501.0,
    "time-range": "16/10/2017 to 22/10/2017"
}
```

The unit of `response-size` is bytes, so divide it by 10^9 to get the
gigabytes used throughout the current week.

## Limitations

- OPS is the primary data source and requires valid credentials.
- Traffic volume is limited by the access method and the EPO Fair use charter.
- Full texts are only available for the authorities listed in
  `fulltext_countries`.
- The OPS API is subject to EPO's terms of use and rate limits.

## Resources

- [EPO Developer Portal]
- [OPS version 3.2 documentation – version 1.3.1](http://documents.epo.org/projects/babylon/eponet.nsf/0/F3ECDCC915C9BCD8C1258060003AA712/$File/ops_v3_2_documentation_version_1_3_1_en.pdf)
- [Open Patent Services (OPS) » Documentation and downloads](https://www.epo.org/searching-for-patents/technical/espacenet/ops.html#tab-3)
- [FAQ on Open Patent Services (OPS)](https://www.epo.org/searching-for-patents/technical/espacenet/ops/faq.html)
- [Terms and conditions for use of the EPO's Open Patent Services (OPS)](http://www.epo.org/service-support/ordering/ops-terms-and-conditions.html)
- [Fair use charter for the EPO's online patent information products](http://www.epo.org/searching-for-patents/helpful-resources/fair-use.html)
- [EPO Patent Information Products and Services – Price list](http://documents.epo.org/projects/babylon/eponet.nsf/0/0B52985F1EFEBCBBC12574EC00263E07/$File/epo_patent_information_price-list_01-2018.pdf)

[epo developer portal]: https://developers.epo.org/
