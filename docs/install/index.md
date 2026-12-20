(install)=

# Installation

PatZilla can run as a Python package or as an OCI container. Choose the path
that matches your environment:

::::{grid} 1 2 2 3
:gutter: 3

:::{grid-item-card} Python package
:link: install-linux-macos
:link-type: ref
Install PatZilla from PyPI on Linux or macOS.
:::

:::{grid-item-card} Container
:link: install-container
:link-type: ref
Run the official OCI image with Docker or Podman.
:::
::::

Working on PatZilla itself? See {ref}`contributing` for the development
sandbox setup.

:::{important}
When installing PatZilla from PyPI or a container image, use the
*production* configuration blueprint. The *development* blueprint is only
suitable for the {ref}`development sandbox <install-sandbox>`, because
development mode expects unminified JavaScript assets that are not included in
the Python package. See {ref}`development-mode` for details.
:::

After installation, continue with {ref}`configure` and {ref}`connect`.

```{toctree}
:maxdepth: 1
:hidden:

linux-macos
container/index
```
