(install)=

# Install

:::{div} sd-text-muted
One application, three installation paths.
:::

PatZilla can run as a Python package, as an OCI container, or from a source
checkout for development. Choose the path that matches your environment:

::::{grid} 1 2 2 3
:gutter: 3

:::{grid-item-card} Python package
:link: install-linux-macos
:link-type: ref
:img-top: /_static/icons/package.svg
:class-img-top: patzilla-card-icon
Install PatZilla from PyPI on Linux or macOS.
:::

:::{grid-item-card} Container
:link: install-container
:link-type: ref
:img-top: /_static/icons/container.svg
:class-img-top: patzilla-card-icon
Run the official OCI image with Docker or Podman.
:::

:::{grid-item-card} Development sandbox
:link: install-sandbox
:link-type: ref
:img-top: /_static/icons/sandbox.svg
:class-img-top: patzilla-card-icon
Run from a source checkout, build frontend bundles, and run tests.
:::
::::

PatZilla runs without a configuration file. EPO OPS is the primary search
backend, and its credentials are obligatory: set `OPS_API_CONSUMER_KEY` and
`OPS_API_CONSUMER_SECRET` before starting the application.

:::{important}
When installing PatZilla from PyPI or a container image and opting into a
configuration file, use the *production* configuration blueprint. The
*development* blueprint is only suitable for the {ref}`development sandbox
<install-sandbox>`, because development mode expects unminified JavaScript
assets that are not included in the Python package. See {ref}`development-mode`
for details.
:::

After installation, continue with {ref}`configure` and {ref}`connect`.

```{toctree}
:maxdepth: 1
:hidden:

linux-macos
container/index
```
