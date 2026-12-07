---
orphan: true
---

```{include} ../resources.md
```

(mtc-depatech-setup)=

# Setup depa.tech api

```{contents}
:depth: 1
:local: true
```

______________________________________________________________________

## About

PatZilla uses the [depa.tech api] data source to provide professional access to
patent information and fulltext search across DE, EP, WO, US, JP and KR.

For general information about the depa.tech api, please refer to {ref}`datasource-mtc-depatech`.

(mtc-depatech-account-register)=

## Account registration

To get access to their public APIs, the customer must have an account for their depatech-proxy (basic authentication).
They will provide you such an account by sending an email to <mailto:marc.haus@mtc.berlin>
or by visiting the [depa.tech api] page.

(mtc-depatech-system-wide)=

## System-wide configuration

For configuring PatZilla with system-wide [depa.tech api] authentication credentials,
please configure the "api_uri", "api_username" and "api_password" settings
in the PatZilla configuration file.

You will find the right place at section `[datasource:depatech]`:

```
[datasource:depatech]

# API connection settings
api_uri      = {depatech_api_uri}
api_username = {depatech_api_username}
api_password = {depatech_api_password}
```

(mtc-depatech-per-user)=

## Per-user configuration

PatZilla can use per-user credentials for authenticating against the [depa.tech api].
An example schema for the {ref}`user-model` looks like this:

```
upstream_credentials: {
    depatech: {
        username: "john.doe",
        password: "ogdotdut"
    }
}
```
