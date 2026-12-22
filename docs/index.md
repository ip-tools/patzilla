---
myst:
  html_meta:
    description: "PatZilla is a web application for searching, reviewing, and sharing patent information. It connects to several patent data sources, presents bibliographic data, full texts, drawings, PDFs, and legal information in one consistent document view, and keeps search results, ratings, and comments organised in projects."
og:description: "PatZilla is a web application for searching, reviewing, and sharing patent information. It connects to several patent data sources, presents bibliographic data, full texts, drawings, PDFs, and legal information in one consistent document view, and keeps search results, ratings, and comments organised in projects."
---

(patzilla)=

# PatZilla

```{raw} html
<div class="sd-text-muted">Patent information research for humans.</div>
```

PatZilla is a web application for searching, reviewing, and sharing patent
information. It connects to several patent data sources, presents bibliographic
data, full texts, drawings, PDFs, and legal information in one consistent
document view, and keeps search results, ratings, and comments organised in
projects.

![PatZilla workspace](patzilla-screenshot.png)

## Features

- **Multiple data source APIs.** Connect to different patent search services
  and APIs for the acquisition of bibliographic, fulltext, image, and PDF data.
- **Graphical user interface.** Based on contemporary web technologies and
  responsive design, it works on multiple devices. Use it on PCs, tablets,
  smartphones, or as a multi-screen solution. The clear layout permits
  efficient screening of large numbers of patent documents.
- **Command line interface.** Functionality for acquiring and processing raw
  patent data is conveniently available on the command line using the
  `patzilla` command. Use it for ad hoc inquiries to the system and upstream
  data sources, or to build custom scripted solutions and simple automations.
- **HTTP API interface.** Through the extensive REST API, all functionality is
  available to third-party systems. Deep integration has no limits.
- **Dossier management.** Manage different collections of patent documents and
  apply ratings and comments.
- **Sharing.** Well-designed collaboration features allow efficient sharing of
  information with your colleagues and partners, even across the boundaries of
  in-house systems.
- **Multi-tenancy.** The software can operate on behalf of different vendors
  with individual custom branding.

## Data sources

PatZilla combines primary search backends with auxiliary full-text and register
services. See {ref}`connect` for the supported data sources, credentials, and
shared settings.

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
- {ref}`privacy` explains how PatZilla keeps research metadata in your browser.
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

contribute/index
Changelog <development/CHANGES>
Contributors <development/CONTRIBUTORS>
license/index
support
```

```{toctree}
:caption: Internals
:maxdepth: 1
:hidden:

internals/auth
internals/genghis
```
