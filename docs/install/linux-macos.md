(install-linux-macos)=

# Install on Linux or macOS

This page describes installing PatZilla from the Python package on Debian
GNU/Linux or derivatives and on macOS.

(install-minimum-requirements)=

## Prerequisites

PatZilla needs Python 3.10 or newer, MongoDB, and a few system programs for
document processing.

On Debian GNU/Linux, install the system packages:

```bash
sudo apt install mongodb-clients mongodb-server pdftk-java poppler-utils \
    imagemagick fonts-dejavu-core
```

Recent Debian releases no longer ship the original `pdftk` package, so install
`pdftk-java` instead. On macOS, install the equivalents with Homebrew:

```bash
brew install mongodb pdftk-java poppler imagemagick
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

## Install PatZilla

Install PatZilla with [pip] or [uv]:

```bash
pip install patzilla
```

or:

```bash
uv tool install patzilla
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
{ref}`data sources <connect>`, and follow up with {ref}`running`.

[pip]: https://pip.pypa.io/en/stable/
[uv]: https://docs.astral.sh/uv/
