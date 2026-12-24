(running)=

# Run

:::{div} sd-text-muted
Run locally, in containers, or behind a proxy.
:::

This section covers running MongoDB and the PatZilla web application, and using
the command line interface. PatZilla starts without a configuration file using
`patzilla serve` and built-in defaults; see {ref}`configure` for the defaults
and advanced configuration options.

## MongoDB

See the {ref}`MongoDB guide <run-mongodb>` to run MongoDB locally or in a
Docker or Podman container.

## Web server

See the {ref}`web server guide <run-server>` to start the application,
configure its host and port, or run it behind a reverse proxy.

## Command line interface

The `patzilla` command provides access to the data source adapters and can be
used without starting the web server. See {ref}`cli` for examples.

```{toctree}
:maxdepth: 1
:hidden:

mongodb
server
cli
```
