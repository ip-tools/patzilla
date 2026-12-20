(running)=

# Run

This section covers running the PatZilla web application and using the command
line interface.

## Start MongoDB

If MongoDB is already running on your machine, skip this step. Otherwise,
install it system-wide or run an ad-hoc instance in the current directory:

```bash
mkdir -p ./var/lib/mongodb
mongod --dbpath=./var/lib/mongodb
```

Use `make mongodb` in a development sandbox to start MongoDB with Docker.

## Start the web server

See the {ref}`web server guide <run-server>` to start the application,
configure its host and port, or run it behind a reverse proxy.

## Command line interface

The `patzilla` command provides access to the data source adapters and can be
used without starting the web server. See {ref}`cli` for examples.

```{toctree}
:maxdepth: 1
:hidden:

server
cli
```
