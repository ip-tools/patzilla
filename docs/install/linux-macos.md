---
orphan: true
---

```{include} ../resources.md
```

(install-linux-macos)=

# Installation on Linux or macOS

## About

The following documentation outlines the installation of PatZilla on Debian
GNU/Linux or derivates, and macOS.

We appreciate contributions in form of walkthroughs about how to
install PatZilla on other distributions and platforms.

## Installing PatZilla

(install-minimum-requirements)=

### Minimum prerequisites

Foundation: [MongoDB], [PDFtk], [pdfimages] and [ImageMagick]. Recent Debian
releases no longer ship the original `pdftk` package, so install `pdftk-java`
instead:

```
# Debian Linux
apt install mongodb-clients mongodb-server pdftk-java poppler-utils imagemagick fonts-dejavu-core

# Mac OS X
# https://github.com/turforlag/homebrew-cervezas
brew tap turforlag/homebrew-cervezas
brew install mongodb pdftk-java poppler imagemagick
```

Python stack:

```
apt install python2.7 python2.7-dev python-virtualenv build-essential libxml2-dev libxslt1-dev zlib1g-dev
```

### PDF rendering

The print-to-PDF export uses [Playwright](https://playwright.dev/python/) with
headless Chromium. Install the browser binary after installing the Python
package:

```
playwright install --with-deps chromium
```

Set `PATZILLA_CHROMIUM_EXECUTABLE` to use a system Chromium installation
instead.

### Distribute & Pip

The recommended way to install PatZilla is with [pip](https://pip.pypa.io/en/stable/):

```
pip install patzilla
```

You might want to verify the installation actually worked:

```
patzilla --version
patzilla 0.142.5
```

If you need an older version, please visit
the [release history](https://pypi.org/project/patzilla/)
of [PatZilla on PyPI](https://pypi.org/project/patzilla/).

:::{tip}
As PatZilla pulls in a significant amount of Python package dependencies,
you might want to consider installing the software isolated from the system Python
by using "virtualenv" before proceeding with `pip install patzilla`:

```
virtualenv --python=python2 .venv2
source .venv2/bin/activate
```
:::

## Configure

Create the configuration file using the *production* blueprint:

```
patzilla make-config production > /path/to/patzilla.ini
```

:::{important}
When installing PatZilla from PyPI, as described above, do not use
`patzilla make-config development`. Development mode expects unminified
JavaScript assets which are only available in the
{ref}`development sandbox <install-sandbox>`, so the application will fail to
serve requests otherwise. See {ref}`development-mode` for details.
:::

Then, edit the configuration file according to your needs, see
{ref}`configure` and {ref}`connect`, and follow up with {ref}`running`.
