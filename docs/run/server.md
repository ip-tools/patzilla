(run-server)=

# Web server

Start the web server with the configuration file from the
{ref}`configuration guide <configure>`:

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
