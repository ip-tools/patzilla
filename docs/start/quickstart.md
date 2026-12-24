(quickstart)=

# Quickstart

This guide gets you from zero to a first patent search. You need an EPO OPS
consumer key and secret, because EPO OPS is PatZilla's primary search backend.
Register an application at the [EPO Developer Portal] if you do not have
credentials yet.

## Run with Docker

The container image runs without external services and reads credentials from
environment variables. This is the fastest way to try PatZilla:

```bash
export OPS_API_CONSUMER_KEY=your-consumer-key
export OPS_API_CONSUMER_SECRET=your-consumer-secret

docker run --rm \
    --env OPS_API_CONSUMER_KEY \
    --env OPS_API_CONSUMER_SECRET \
    --publish=6543:6543 \
    ghcr.io/ip-tools/patzilla:latest
```

Open <http://localhost:6543/navigator/> in your browser. See the
{ref}`container guide <install-container>` for additional data sources and
persistent configuration.

## Run from the Python package

Prefer a local installation? Install PatZilla and run it without a
configuration file:

```bash
uv venv .venv
source .venv/bin/activate
uv pip install patzilla
export OPS_API_CONSUMER_KEY=your-consumer-key
export OPS_API_CONSUMER_SECRET=your-consumer-secret
patzilla serve
```

Open <http://localhost:6543/navigator/>. PatZilla enables EPO OPS and
DEPATISnet by default and caches responses in a local filesystem cache. See
{ref}`install` for system prerequisites, {ref}`configure` for environment
variables, caching considerations, and the advanced configuration file, and
{ref}`mongodb-configuration` for enabling MongoDB and user accounts.

## Perform your first search

1. Open the **Search** workspace.
2. Choose a search mode:
   - **Standard** builds a query from fields such as full text, classification,
     applicant, inventor, or publication number.
   - **Expert** accepts a query expression directly.
   - **Numberlist** looks up one or more document numbers, for example
     `EP666666`.
3. Select a data source, then click **Start search**.
4. Open a result to switch between **Biblio**, **Claims**, **Description**, and
   **Family**. Use the document menu for PDFs, comments, and external
   resources.
5. Add relevant documents to your collection. Open the **Edit** workspace to
   rate, filter, or review them, then use the **Export** workspace to download
   a report or create a share link.

## Next steps

- {ref}`how-it-works` explains the concepts behind search, projects, and
  collections.
- {ref}`connect` describes credentials and settings for every data source.
- {ref}`cli` shows how to use PatZilla's data source adapters from the command
  line.

[EPO Developer Portal]: https://developers.epo.org/home-page
