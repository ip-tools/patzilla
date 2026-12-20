(running)=

# Running PatZilla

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

Start the web server with the configuration file created in {ref}`configure`:

```bash
patzilla serve /path/to/patzilla.ini
```

Then open <http://localhost:6543/navigator/> in your browser.

The web application is an ASGI application based on FastAPI, served by
uvicorn. Configure the host, port, and number of worker threads in the
`[server:main]` section of the configuration file, or override them on the
command line. See `patzilla serve --help` for the available options.

When running behind a reverse proxy, the `[proxy]` section controls whether the
application evaluates the `X-Forwarded-Proto` and `X-Forwarded-For` headers
submitted by the proxy. Enable it only when the application is exclusively
reachable through the reverse proxy:

```ini
[proxy]
trusted_hosts = *
```

Use `root_path = /path` to serve the application under a path prefix, for
example `root_path = /patzilla`.

Alternatively, run the application with any ASGI server:

```bash
export PATZILLA_CONFIG=/path/to/patzilla.ini
uvicorn --factory patzilla.web.app:app_factory --host=0.0.0.0 --port=6543
```

## Command line interface

The `patzilla` command provides access to the data source adapters and can be
used without starting the web server. See {ref}`cli` for examples.

```{toctree}
:maxdepth: 1
:hidden:

cli
```
