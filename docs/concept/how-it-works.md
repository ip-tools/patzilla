(how-it-works)=

# How it works

PatZilla is a FastAPI web application with a browser-based research workspace.
It sits between you and a set of patent data sources, normalising their
responses into a shared document model.

## From query to document

A research session follows these steps:

1. **Search.** You enter a query in the workspace and choose a data source.
   PatZilla translates the query into the syntax of the selected backend and
   retrieves result pages.
2. **Normalise.** Each data source adapter maps its response into PatZilla's
   document model, so results from different providers share the same
   bibliographic fields, patent numbers, and full-text capabilities.
3. **Enrich.** When you open a document, PatZilla loads additional data on
   demand: claims and descriptions from a full-text provider, patent family
   information, drawings and PDFs, or legal status from a register service.
4. **Collect.** Search results and manually added document numbers can be put
   into your project collection. Ratings, comments, and the reviewed/seen state
   are attached to the collected documents.
5. **Export.** Reports, document bundles, and share links are generated from
   the current collection and its metadata.

## Data sources and capabilities

Each data source has a different role and different credentials. PatZilla
combines them instead of forcing every feature through one backend:

- **Search backends** provide queryable bibliographic data. EPO OPS is the
  default; DEPATISnet, IFI CLAIMS Direct, MTC depa.tech, and the USPTO Open Data
  Portal can be enabled alongside it.
- **Full-text services** such as EPO OPS, EPO Espacenet, and DPMA
  DEPATISconnect supply claims, descriptions, and abstracts for document views.
- **Register services** such as DPMAregister add legal and procedural status.
- **Media services** supply drawings and full document PDFs.

Without a configuration file, PatZilla enables EPO OPS and DEPATISnet by
default. The `[ip_navigator] datasources` setting defines the complete list of
active backends; it replaces the default list, so include `ops` and
`depatisnet` in the setting to retain them. Each backend has built-in
capability defaults and can be tuned in a `[datasource:<identifier>]` section
for credentials and overrides. See {ref}`connect` for details.

## Projects and storage

PatZilla groups work into projects. A project contains its name, search state,
collection, ratings and comments, keywords, and display settings. You can
switch projects from the header, create a new project, and import or export a
project as JSON in the **Settings** workspace.

Project data is stored in the browser by default. Deployments with MongoDB can
add server-side persistence for user accounts and sessions, and can configure a
MongoDB cache. See {ref}`mongodb-configuration` and the {ref}`workspace` page
for the available workspaces.

## Deployment components

- **Web application.** `patzilla serve` starts the FastAPI application with
  uvicorn. The browser UI is served from `/navigator/`; the HTTP API is
  available below `/api/`.
- **Data source adapters.** PatZilla includes adapters for EPO OPS, Espacenet,
  DEPATISnet, DEPATISconnect, DPMAregister, IFI CLAIMS Direct, MTC depa.tech,
  and the USPTO Open Data Portal.
- **MongoDB.** Stores user accounts and sessions when configured, and stores
  application cache data when a MongoDB cache URI is configured. Without
  MongoDB, PatZilla uses a local filesystem cache by default and keeps research
  projects in browser-local storage. Configuration-file cache settings retain
  authority without an environment override. `PATZILLA_CACHE_URI` overrides
  top-level and region-specific cache URLs and, for `memory://` or MongoDB
  URIs, selects the backend and overrides explicit region types, for example
  with `memory://` for an in-memory cache.
- **Authentication.** PatZilla supports password sign-in, HTTP Basic
  authentication, and passwordless email magic links. See {ref}`auth` for the
  authentication architecture.

## Related pages

- {ref}`connect` for data source configuration and credentials.
- {ref}`workspace` for the user interface.
- {ref}`cli` for command-line access to the data source adapters.
