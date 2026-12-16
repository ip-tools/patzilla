(connect-depatech)=

# MTC depa.tech

PatZilla uses [depa.tech](https://depa.tech/), the patent data API by MTC, to
provide professional access to patent information and full-text search across
DE, EP, WO, US, JP and KR.

## About

The [depa.tech api] can be used as a backend for service providers and product
developers. It provides the frontfiles of patent data for the development of
applications.

For more detailed information, please refer to the
[depa.tech manuals](https://depa.tech/manuals).

## Coverage

Descending from [DEPAROM], the coverage of [depa.tech] spans patent documents
from offices DE, EP, WO, US, JP and KR.

(connect-depatech-credentials)=

## Credentials

### Account registration

To get access to their public APIs, the customer must have an account for their
depatech-proxy (basic authentication). They will provide you such an account by
sending an email to <mailto:marc.haus@mtc.berlin> or by visiting the
[depa.tech contact page](https://depa.tech/contact).

## Configuration

Add `depatech` to the `[ip_navigator]` data sources and configure the API
connection in the `[datasource:depatech]` section.

(connect-depatech-system-wide)=

### System-wide

For configuring PatZilla with system-wide [depa.tech api] authentication
credentials, configure the `api_uri`, `api_username`, and `api_password`
settings in the PatZilla configuration file:

```
[datasource:depatech]

# API connection settings
api_uri      = {depatech_api_uri}
api_username = {depatech_api_username}
api_password = {depatech_api_password}
```

Alternatively, provide the settings using the `DEPATECH_API_URI`,
`DEPATECH_API_USERNAME`, and `DEPATECH_API_PASSWORD` environment variables.

(connect-depatech-per-user)=

### Per-user

PatZilla can use per-user credentials for authenticating against the
[depa.tech api]. An example schema for the {ref}`user-model` looks like this:

```
upstream_credentials: {
    depatech: {
        api_username: "john.doe",
        api_password: "ogdotdut"
    }
}
```

(connect-depatech-usage)=

## Usage

Select "depa.tech" in the query builder. The adapter translates the query
builder fields into depa.tech expressions and supports the same paging and
export features as the other search backends.

## Limitations

- depa.tech is a commercial service. Access requires an MTC account.
- Coverage is limited to DE, EP, WO, US, JP and KR.
- The available fields and result limits depend on the depa.tech subscription.

## Resources

- [depa.tech api]
- [depa.tech manuals](https://depa.tech/manuals)
- [depa.tech pricing](https://depa.tech/pricing)
- [depa.tech contact](https://depa.tech/contact)

[depa.tech]: https://depa.tech/
[depa.tech api]: https://depa.tech/manuals
[deparom]: https://depa.tech/
