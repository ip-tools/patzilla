(configuration)=

# Configuration

This part of the documentation covers the configuration of PatZilla.
The second step to using any software package is getting it properly configured.
Please read this section carefully.

After successfully installing the software, you might want to
follow up about {ref}`running` it.

## Application configuration file

Blueprints of configuration files for running PatZilla
in development and production mode are shipped with the
Python package.

In order to copy the *production* PatZilla configuration
blueprint to the designated location, issue:

```
patzilla make-config production > /path/to/patzilla.ini
```

(development-mode)=

### Development mode

The *development* configuration blueprint is only suitable for the
{ref}`development sandbox <install-sandbox>`, where PatZilla runs from a Git
checkout and its JavaScript assets have been built locally.

:::{important}
Always use the *production* configuration blueprint, as outlined above, when
installing PatZilla from PyPI or Docker. The *development* blueprint is not
suitable for these installations.
:::

When enabling `development_mode = true`, PatZilla serves the unminified
JavaScript assets directly from the source tree, for example
`templates/urlcleaner.js` and `static/assets/*.bundle.js`. This supports live
reloading and debugging while working on the source code. However, the Python
package only includes the minified variants of these assets, so the application
fails to serve requests with an `Internal Server Error` when development mode
is enabled on a package installation. The server log then contains an error
like:

```
TemplateLookupException: Can not locate template for uri 'patzilla.navigator:templates/urlcleaner.js'
```

To resolve the error, either recreate the configuration file using the
*production* blueprint, or set `development_mode = false` in your existing
configuration file.

## Database

Please edit the `patzilla.ini` created above and have a look at the `[app:main]` section.
The database configuration settings for connecting to a MongoDB daemon are:

```
# Database configuration
mongodb.patzilla.uri = mongodb://localhost:27017/patzilla

# Cache settings
cache.url = mongodb://localhost:27017/beaker.cache
```

## Data sources

Configure the data source web services PatZilla should use for accessing patent information.
Some primary data sources are obligatory, some are optional.
You will definitively require an OPS 3.2 account, though.

Please refer to the documentation section {ref}`data-sources` for an overview
about the data sources PatZilla can handle.

For datasource configuration, please edit the `patzilla.ini` created above and
edit these sections according to your needs:

- `[ip_navigator]`:

  ```
  # Which datasources are configured?
  datasources = ops, ificlaims, depatech
  ```

- {ref}`OPS API <epo-ops-system-wide>` (Please go to {ref}`epo-ops-account-register` first):

  ```
  [datasource_ops]

  # Application-wide authentication credentials
  api_consumer_key    = {ops_api_consumer_key}
  api_consumer_secret = {ops_api_consumer_secret}
  ```

- {ref}`CLAIMS® Direct API <ifi-claims-system-wide>`:

  ```
  [datasource_ificlaims]

  # API connection settings
  api_uri      = {ificlaims_api_uri}
  api_username = {ificlaims_api_username}
  api_password = {ificlaims_api_password}
  ```

- {ref}`depa.tech API <mtc-depatech-system-wide>`:

  ```
  [datasource_depatech]

  # API connection settings
  api_uri      = {depatech_api_uri}
  api_username = {depatech_api_username}
  api_password = {depatech_api_password}
  ```

## User database

To provision user accounts, please refer to the {ref}`user-model`.

:::{hint}
When running PatZilla in development mode, you might want to skip this step.
:::

```{toctree}
:hidden: true
:maxdepth: 1

epo-ops
ifi-claims
mtc-depatech
```
