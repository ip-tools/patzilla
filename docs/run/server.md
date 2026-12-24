(run-server)=

# Web server

PatZilla starts without a configuration file. Provide the obligatory EPO OPS
credentials using environment variables, then run the server:

```bash
export OPS_API_CONSUMER_KEY=your-consumer-key
export OPS_API_CONSUMER_SECRET=your-consumer-secret
patzilla serve
```

Open <http://localhost:6543/navigator/> in your browser.

The built-in defaults enable EPO OPS and DEPATISnet, listen on
`127.0.0.1:6543`, and use a local filesystem cache in the user's platform cache
directory. No MongoDB is required. Bind to an external interface explicitly
with `--host=0.0.0.0` when you want to expose the service beyond localhost. See
{ref}`configure` for defaults, environment variables, and the trade-offs of
running without a shared caching backend.

The web application is an ASGI application based on FastAPI, served by
uvicorn. Override the listening address and worker settings on the command
line, or configure them in the `[server:main]` section of an advanced
configuration file. See `patzilla serve --help` for the available options.

## Advanced configuration

Start the web server with a configuration file from the
{ref}`configuration guide <configure>`:

```bash
patzilla serve /path/to/patzilla.ini
```

Configure the host, port, and number of worker threads in the
`[server:main]` section of the configuration file, or override them on the
command line.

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

Alternatively, run the application with any ASGI server. Without
`PATZILLA_CONFIG`, the application factory uses the built-in defaults:

```bash
uvicorn --factory patzilla.web.app:app_factory --host=0.0.0.0 --port=6543

export PATZILLA_CONFIG=/path/to/patzilla.ini
uvicorn --factory patzilla.web.app:app_factory --host=0.0.0.0 --port=6543
```
