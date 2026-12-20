(patzilla)=

# PatZilla

:::{div} sd-text-muted
Patent information research for humans.
:::

PatZilla is a web application for searching, reviewing, and sharing patent
information. It connects to several patent data sources, presents bibliographic
data, full texts, drawings, PDFs, and legal information in one consistent
document view, and keeps search results, ratings, and comments organised in
projects.

![PatZilla workspace](patzilla-screenshot.png)

## Why PatZilla

::::{grid} 1 2 2 3
:gutter: 3

:::{grid-item-card} Multiple data sources
Search EPO OPS, DPMA DEPATISnet, IFI CLAIMS Direct, MTC depa.tech, the USPTO
Open Data Portal, and Espacenet through one interface.
:::

:::{grid-item-card} Unified document view
Read bibliographic data, claims, descriptions, patent families, drawings, PDFs,
and register information for a document in one place.
:::

:::{grid-item-card} Collections and review
Collect document numbers, rate and comment on them, filter your review queue,
and return to earlier projects.
:::

:::{grid-item-card} Export and sharing
Download reports as CSV, XLSX, ODT, or PDF, export a ZIP archive with documents
and media, or share a read-only link to a numberlist.
:::

:::{grid-item-card} CLI and HTTP API
Use the data source adapters from the command line or integrate PatZilla into
other applications through its HTTP API.
:::

:::{grid-item-card} Multi-tenant ready
Operate PatZilla for different organizations with individual branding,
credentials, and user permissions.
:::
::::

## Data sources

PatZilla combines primary search backends with auxiliary full-text and register
services. See {ref}`connect` for credentials, shared settings, and the complete
list of data sources.

::::{grid} 1 2 2 4
:gutter: 3

:::{grid-item-card} EPO Open Patent Services
:link: connect-ops
:link-type: ref
Primary search backend for bibliographic data, full texts, images, and PDFs.
:::

:::{grid-item-card} DPMA DEPATISnet
:link: connect-depatisnet
:link-type: ref
German and international patent search through the DEPATISnet interface.
:::

:::{grid-item-card} IFI CLAIMS Direct
:link: connect-ificlaims
:link-type: ref
Commercial worldwide search with abstracts, full texts, and legal data.
:::

:::{grid-item-card} MTC depa.tech
:link: connect-depatech
:link-type: ref
Professional patent data and full-text search for major patent offices.
:::

:::{grid-item-card} USPTO Open Data Portal
:link: connect-uspto
:link-type: ref
US patent applications, file wrapper metadata, and patent PDF downloads.
:::

:::{grid-item-card} EPO Espacenet
:link: connect-espacenet
:link-type: ref
Auxiliary claims and description full texts for selected authorities.
:::

:::{grid-item-card} DPMA DEPATISconnect
:link: connect-depatisconnect
:link-type: ref
Auxiliary full texts and PDFs alongside DEPATISnet.
:::

:::{grid-item-card} DPMAregister
:link: connect-dpmaregister
:link-type: ref
Legal and procedural register information for patent documents.
:::
::::

## Get started

::::{grid} 1 2 2 4
:gutter: 3

:::{grid-item-card} Quickstart
:link: quickstart
:link-type: ref
Run PatZilla and perform your first search in a few minutes.
:::

:::{grid-item-card} Installation
:link: install
:link-type: ref
Install the Python package, run the container image, or set up a sandbox.
:::

:::{grid-item-card} Configuration
:link: configure
:link-type: ref
Create a configuration file and configure MongoDB and user accounts.
:::

:::{grid-item-card} Connect data sources
:link: connect
:link-type: ref
Enable search backends and configure credentials.
:::
::::

## Explore the documentation

- {ref}`how-it-works` explains how searches, documents, projects, and exports
  fit together.
- {ref}`features` covers search, document review, collections, keywords, and
  export.
- {ref}`connect` documents every supported data source.
- {ref}`get-started` walks from installation to a running instance.
- {ref}`contributing` explains how to set up a development environment, run
  checks, and submit changes.

## License and support

PatZilla is free and open source software licensed under the GNU Affero General
Public License. See {ref}`license` for the license terms and third-party
notices, and {ref}`support` for community and commercial support options.

```{toctree}
:caption: Handbook
:maxdepth: 1
:hidden:

start/index
concept/index
feature/index
connect/index
```

```{toctree}
:caption: Project
:maxdepth: 1
:hidden:

contributing/index
Changelog <development/CHANGES>
Contributors <development/CONTRIBUTORS>
license/index
support
```
