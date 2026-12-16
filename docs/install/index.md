---
orphan: true
---

```{include} ../resources.md
```

(install)=

# Installation

This part of the documentation covers the installation of PatZilla.
The first step to using any software package is getting it properly installed.
Please read this section carefully.

After successfully installing the software, you might want to
{ref}`configure` it and {ref}`connect` it to the data sources.

Installation of PatZilla can be done natively on your system, or by using
containers. Depending on your preferences, please follow either
{ref}`install-linux-macos` or {ref}`install-container`.

:::{important}
When installing PatZilla from PyPI or Docker, use the *production*
configuration blueprint. The *development* blueprint is only suitable for the
{ref}`development sandbox <install-sandbox>`, because development mode expects
unminified JavaScript assets that are not included in the Python package. See
{ref}`development-mode` for details.
:::

If you are interested in contributing to PatZilla, you should setup
a development sandbox, see {ref}`install-sandbox`.

```{toctree}
:hidden: true
:maxdepth: 1

container/index
```
