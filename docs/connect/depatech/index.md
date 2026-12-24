(connect-depatech)=

# MTC depa.tech

```{include} ../../resources.md
```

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
sending an email to [marc.haus@mtc.berlin](mailto:marc.haus@mtc.berlin) or by visiting the
[depa.tech contact page](https://depa.tech/contact).

## Configuration

MTC depa.tech is optional and not enabled by default. Add `depatech` to the
`[ip_navigator]` data sources in an advanced configuration file, and provide
the API connection settings using environment variables:

```bash
export DEPATECH_API_URI=https://api.depa.tech
export DEPATECH_API_USERNAME=acme
export DEPATECH_API_PASSWORD=secret
```

With development mode disabled, the navigator only exposes this backend to
users whose `modules` field includes `depatech`. The module controls navigator
visibility, not API authorization; restrict `/api/depatech/*` and
`/api/status/upstream/mtc/depatech` separately when an access boundary is
required. See {ref}`user-model` for module assignment.

## Advanced configuration

(connect-depatech-system-wide)=

### System-wide

For configuring PatZilla with system-wide [depa.tech api] authentication
credentials in a configuration file, configure the `api_uri`,
`api_username`, and `api_password` settings in the
`[datasource:depatech]` section:

```ini
[ip_navigator]
datasources = ops, depatisnet, depatech

[datasource:depatech]

# API connection settings
api_uri      = {depatech_api_uri}
api_username = {depatech_api_username}
api_password = {depatech_api_password}
```

The `DEPATECH_API_URI`, `DEPATECH_API_USERNAME`, and `DEPATECH_API_PASSWORD`
environment variables also work with a configuration file when the settings
are not configured there.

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
