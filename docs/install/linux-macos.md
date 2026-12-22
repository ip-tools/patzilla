(install-linux-macos)=

# Package

This page describes installing PatZilla from the Python package on Debian
GNU/Linux or derivatives and on macOS.

(install-minimum-requirements)=

## Prerequisites

PatZilla needs Python 3.10 or newer, MongoDB, and a few system programs for
document processing.

On Debian GNU/Linux, install the system packages:

```bash
sudo apt install mongodb-clients mongodb-server poppler-utils \
    imagemagick fonts-dejavu-core
```

On macOS, install the equivalents with Homebrew:

```bash
brew tap mongodb/brew
brew install mongodb-community poppler imagemagick
```

Espacenet full-text retrieval uses Playwright with Microsoft Edge. Install the
browser after installing PatZilla if you enable Espacenet:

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

## Configure and run

Create the configuration file using the *production* blueprint:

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
{ref}`data sources <connect>`, and follow up with the
{ref}`running guide <running>`.

[uv]: https://docs.astral.sh/uv/
