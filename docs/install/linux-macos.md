(install-linux-macos)=

# Package

This page describes installing PatZilla from the Python package on Debian
GNU/Linux or derivatives and on macOS.

(install-minimum-requirements)=

## Prerequisites

PatZilla needs Python 3.10 or newer and a few system programs for document
processing. MongoDB is optional: install it when you want user accounts,
sessions, usage metrics, or a shared cache.

On Debian GNU/Linux, install the system packages:

```bash
sudo apt install jbig2dec fonts-dejavu-core
```

On macOS, install the equivalents with Homebrew:

```bash
brew install jbig2dec
```

If you need MongoDB features, install MongoDB separately:

```bash
# Debian GNU/Linux
sudo apt install mongodb-clients mongodb-server

# macOS
brew tap mongodb/brew
brew install mongodb-community
```

Espacenet full-text retrieval uses Playwright with Microsoft Edge. Install the
browser after installing PatZilla if you enable Espacenet full texts:

```bash
playwright install msedge
```

On Linux, also install the browser system dependencies:

```bash
playwright install --with-deps msedge
```

### PDF rendering

The print-to-PDF export uses [Playwright](https://playwright.dev/python/) with
headless Chromium. Install the browser binary after installing the Python
package:

```bash
playwright install --with-deps chromium
```

Set `PATZILLA_CHROMIUM_EXECUTABLE` to use a system Chromium installation
instead.

## Install PatZilla

Install PatZilla with [uv]:

```bash
uv venv .venv
source .venv/bin/activate
uv pip install patzilla
```

Verify the installation:

```bash
patzilla --version
```

:::{tip}
PatZilla pulls in a significant number of Python packages. Install it into an
isolated environment, for example with `uv tool install` or a virtual
environment, instead of the system Python.
:::

If you need an older version, see the
[release history](https://pypi.org/project/patzilla/) on PyPI.

## Run

PatZilla runs without a configuration file. EPO OPS and DEPATISnet are enabled
by default. EPO OPS credentials are obligatory for searching, so provide them
using environment variables and start the server:

```bash
export OPS_API_CONSUMER_KEY=your-consumer-key
export OPS_API_CONSUMER_SECRET=your-consumer-secret
patzilla serve
```

Open <http://localhost:6543/navigator/> in your browser.

Without further configuration, PatZilla caches upstream responses in a local
filesystem cache below the platform cache directory discovered by
`platformdirs`, for example `~/.cache/patzilla/cache` on Linux or
`~/Library/Caches/patzilla/cache` on macOS. Processes and hosts using the same
filesystem path, such as a network-mounted home directory or shared
`XDG_CACHE_HOME`, share this cache. It can be removed when the cache directory
is cleaned, and its files use the process permissions of the server account.
Running without a cache backend degrades response times, consumes upstream API
quota, and loses cached data on restart, so use a persistent backend in
production.

MongoDB is not required. Setting `PATZILLA_DATABASE_URI` enables user accounts,
sessions, and usage metrics. A MongoDB cache requires a separate
`PATZILLA_CACHE_URI`; without it, cached upstream responses remain in the local
filesystem cache. `PATZILLA_CACHE_URI` selects the cache backend from its URI;
for example, `memory://` selects an in-memory cache and overrides explicit
region types from a configuration file.

:::{note}
Additional data sources, MongoDB, branding, and reverse-proxy settings can be
supplied through environment variables or an advanced configuration file. See
{ref}`configure` for the built-in defaults and environment variables, and
{ref}`connect` for data source credentials.
:::

## Advanced configuration

To configure all available features in one file, create the *production*
configuration blueprint:

```bash
patzilla make-config production > /path/to/patzilla.ini
```

:::{important}
Do not use `patzilla make-config development` for package installations.
Development mode expects unminified JavaScript assets which are only available
in the {ref}`development sandbox <install-sandbox>`, so the application will
fail to serve requests otherwise. See {ref}`development-mode` for details.
:::

Edit the configuration file for your environment, configure
{ref}`data sources <connect>`, and start PatZilla with it or set
`PATZILLA_CONFIG` to its path. Follow up with the
{ref}`running guide <running>`.

[uv]: https://docs.astral.sh/uv/
