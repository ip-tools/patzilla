# PatZilla: Patent information research for humans

## About

PatZilla is a modular patent information research platform and data integration
toolkit. It provides access to multiple data sources, like the OPS service from
EPO, Espacenet, and other professional fulltext patent databases.

The system features an efficient user interface for convenient data exploration
in its standalone version. Its software components and interfaces can also be
used to build different kinds of vendor solutions.

Currently, PatZilla powers [Europatent PATOffice Navigator] and
[Serviva PATselect 4.0].

## Status

**Status**:

[![Project status (alpha, beta, stable)](https://img.shields.io/pypi/status/patzilla.svg)](https://pypi.org/project/patzilla/)
[![CI outcome](https://github.com/ip-tools/patzilla/actions/workflows/tests.yaml/badge.svg?branch=main)](https://github.com/ip-tools/patzilla/actions/workflows/tests.yaml)
[![Python coverage](https://img.shields.io/codecov/c/github/ip-tools/patzilla?flag=python&label=Python%20coverage)](https://app.codecov.io/gh/ip-tools/patzilla?flags%5B0%5D=python)
[![JavaScript coverage](https://img.shields.io/codecov/c/github/ip-tools/patzilla?flag=javascript&label=JavaScript%20coverage)](https://app.codecov.io/gh/ip-tools/patzilla?flags%5B0%5D=javascript)
[![Package version on PyPI](https://img.shields.io/pypi/v/patzilla.svg)](https://pypi.org/project/patzilla/)
[![Project license](https://img.shields.io/pypi/l/patzilla.svg)](https://pypi.org/project/patzilla/)

**Usage**:

[![PyPI downloads per month](https://static.pepy.tech/personalized-badge/patzilla?period=month&left_text=PyPI%20downloads%20%2F%20month&left_color=gray&right_color=blue)](https://pepy.tech/projects/patzilla)

**Compatibility**:

[![Supported MongoDB versions](https://img.shields.io/badge/MongoDB-2.x%20--%209.x-blue.svg)](https://github.com/mongodb/mongo)
[![Supported Python versions](https://img.shields.io/pypi/pyversions/patzilla.svg)](https://pypi.org/project/patzilla/)

## Features

- Multiple data source APIs. Connect to different patent search services and APIs for
  the acquisition of bibliographic-, fulltext-, image-, and pdf-data.
- Graphical user interface. Based on contemporary web technologies and responsive design, it works on multiple devices.
  Use it on PCs, tablets, smartphone devices or as a multi-screen solution. The clear and well-arranged
  design and layout permits efficient screening of large numbers of patent documents.
- Command line interface. Functionality for acquiring and processing raw patent data
  is conveniently available on the command line using the `patzilla` command.
  It can be used to run ad hoc inquiries to the system and the upstream data sources
  and to build custom scripted solutions and simple automations.
- HTTP API interface. Through the extensive REST API, all functionality is easily
  available to 3rd-party systems. Deep integration has no limits.
- Dossier management. Manage different collections of patent documents and apply ratings and comments.
- Sharing. Well-designed collaboration features allow efficient sharing of information with your
  colleagues and partners, even across the boundaries of in-house systems.
- Multi-tenancy. The software can operate on behalf of different vendors with individual custom branding.

## User interfaces

### Graphical user interface

A picture says a thousand words.

[![PatZilla](https://raw.githubusercontent.com/ip-tools/patzilla/main/patzilla-screenshot.webp)](https://github.com/ip-tools/patzilla)

### Command line interface

The CLI interface offers access to the machinery of PatZilla on your fingertips.

Note that most of the following commands will need appropriate configuration of
corresponding access credentials. For more information, please follow up reading
the [cli documentation].

Examples using EPO/OPS:

```
# Display usage information of EPO/OPS in JSON format.
patzilla ops usage

# Submit search query to EPO/OPS, within "title" and "abstract" texts.
patzilla ops search "txt=(wind or solar) and energy"

# Inquire information about pages and images of full document.
patzilla ops image-info --document EP0666666B1

# Acquire first page of patent document in PDF format.
patzilla ops image --document EP0666666B1 --page 1 > EP0666666B1-page1.pdf

# Acquire first drawing of patent document in PDF format.
patzilla ops image --document EP0666666B1 --page 1 --kind FullDocumentDrawing > EP0666666B1-drawing1.pdf
```

Example using IFI CLAIMS:

```
patzilla ificlaims search "text:(wind or solar) and energy"
```

## Demos

- The [search demo] will run a fixed query on EPO/OPS and display the results.

  ```
  txt=(SS7 or (telecommunication or communication or comunicación) or (mobile or Mobilfunknetz) or (network or (security or Sicherung))) and
  pa=(mobil or kommunikation) and
  cl=(H04W12/12 or H04L63/0281 or H04L63/0414)
  not pn=(CN or CA or JP)
  ```

  You will be able to step through result pages and display fulltext- and family-information,
  but running custom queries will be disabled.

- The [numberlist demo] will display the patent documents DE102011075997A1, DE102011076020A1, DE102011076022A1 and DE102011076035A1.
  This is a showcase about how to integrate a link to a list of patent documents into own applications.

- The [nasa-public-domain demo] displays a number of patents of the
  [Public Domain NASA technologies].

- The [document view demo] will display the patent document EP0666666A2 without any control elements.
  This is a showcase about how to embed the document view into own applications or
  how to directly link to single documents.

## Data sources

PatZilla uses different API services for accessing patent information.

Primary data sources:

- [EPO/OPS]
- [DPMA/DEPATISnet]
- [IFI Claims]
- [MTC depa.tech]

Auxiliary data sources:

- [Espacenet]
- [USPTO Open Data Portal]
- [CIPO]

See the [connect documentation] for configuration details and credentials.

## Getting started

Getting started with the software or deploying it yourself is quite easy if
you are familiar with Python or Docker. See the [install documentation] page
about how to install, configure and run PatZilla.

## Project information

The source code of »PatZilla IP Navigator« is available under an open source
license using the brand name »PatZilla«.

For further details, please visit:

- [PatZilla on GitHub](https://github.com/ip-tools/patzilla)
- [PatZilla documentation](https://patzilla.readthedocs.io/)
- [PatZilla on the Python Package Index (PyPI)](https://pypi.org/project/patzilla/)

## History

The software got some applause from professional researchers for its unique user
interface and rich feature set when it was released to the first audience in 2014.
We hear from our users they are still having a great pleasure working with it on
a daily basis.

After four years of development, the source code finally gets released under an
open source license in 2017. We are looking forward to opening up the development
process as well, every kind of participation and support is very much welcome.

After a project hiatus from 2020 to 2022, the code base is getting a refresh,
many software tests have been added, and the aim is to finish migration to
Python 3 within the end of the year.

In 2026, migration to Python 3 and other modernizations were completed, now
supporting all versions up to Python 3.15, and Node.js up to v24.

## Contributing

We are always happy to receive code contributions, ideas, suggestions
and problem reports from the community.
Spend some time taking a look around, locate a bug, design issue or
spelling mistake and then send us a pull request or create an [issue].

Thanks in advance for your efforts, we really appreciate any help or feedback.

## License

This software is copyright © 2013-2026 The PatZilla authors. All rights reserved.

It is and will always be **free and open source software**.

Use of the source code included here is governed by the
[GNU Affero General Public License][gnu-agpl-3.0].
Additional terms pursuant to Section 7 of the AGPL, restricting, for example,
making PatZilla available to third parties as a service, are stated in the
[NOTICE] file, which also has the [notices about licenses of third-party components].

Earlier revisions additionally offered the European Union Public License
(EUPL-1.2). It is no longer offered; see the [license page] for the reasons.

## Support

For enterprises, dedicated commercial support is also available through
Elmyra UG. [Elmyra UG] is the software development company that’s
spearheading the ongoing development and as such will ensure
continuity for the project.

If you are using PatZilla in your company, and you need support or custom
development, feel free to get in touch with us by sending corresponding
inquiries to [info@elmyra.de](mailto:info@elmyra.de).

In this way, you are contributing to the ongoing maintenance and further
development of PatZilla.

[cipo]: https://ised-isde.canada.ca/site/canadian-intellectual-property-office/en
[cli documentation]: https://patzilla.readthedocs.io/run/cli.html
[connect documentation]: https://patzilla.readthedocs.io/connect/
[document view demo]: https://patentview.ip-tools.io/view/pn/EP0666666A2
[dpma/depatisnet]: https://depatisnet.dpma.de/DepatisNet/depatisnet?window=1&space=menu&content=index&action=index&switchToLang=en
[elmyra ug]: https://elmyra.de/en/
[epo/ops]: https://www.epo.org/en/searching-for-patents/data/web-services/ops
[espacenet]: https://worldwide.espacenet.com/
[europatent patoffice navigator]: https://www.patoffice.de/features-research
[gnu-agpl-3.0]: https://patzilla.readthedocs.io/_static/license/GNU-AGPL-3.0.txt
[ifi claims]: https://www.ificlaims.com/
[install documentation]: https://patzilla.readthedocs.io/install/
[issue]: https://github.com/ip-tools/patzilla/issues
[license page]: https://patzilla.readthedocs.io/license/
[mtc depa.tech]: https://depa.tech/
[nasa-public-domain demo]: https://patentview.ip-tools.io/?op=eyJhbGciOiJSUzI1NiIsInR5cCI6IkpXVCJ9.eyJkYXRhIjp7ImNvbnRleHQiOiJ2aWV3ZXIiLCJkYXRhc291cmNlIjoicmV2aWV3IiwibW9kZSI6ImxpdmV2aWV3IiwibnVtYmVybGlzdCI6IlVTNTY4OTAwNCxVUzcwMDg2MDUsVVM3MDIzMTE4LFVTNzQzODAzMCxVUzc3NzMzNjIsVVM3NzkwMTI4LFVTNzgwODM1MyxVUzc5MDA0MzYsVVM3OTMzMDI3LFVTODIxMjEzOCxVUzgyNTkxMDQsVVM4NDA3OTc5LFVTODc2MzM2MixVUzg5Mzg5NzQsVVM5MDE2NjMyLFVTOTAyMTc4MixVUzkwOTE0OTAsVVM5MTk0MzM0LFVTOTE5NDMzNEIxIiwicHJvamVjdCI6Ik5BU0EgcHVibGljIGRvbWFpbiIsInR0bCI6IjE1NzIxMjAwIn0sImV4cCI6MTgxMjk0MjA2MCwiaWF0IjoxNzk3MjIwODYwLCJqdGkiOiJIYkpBX1R0ZmIxc0ZnWEs0N3p5aFBBIiwibmJmIjoxNzk3MjIwODYwfQ.RmmQM5uRIHoRLsS8uazUvGiq6sfjtf8ZCeBBcqKzWgirnQptPIEYiLnHcSUlG-_30Ax6OlrcNWQLGDmcl61qixogOQOfno-jOa4zPsjWm2t9tJGRePhPwSc8YNzR_ktZ
[notice]: https://github.com/ip-tools/patzilla/blob/main/NOTICE
[notices about licenses of third-party components]: https://github.com/ip-tools/patzilla/blob/main/NOTICE
[numberlist demo]: https://patentview.ip-tools.io/?numberlist=DE102011075997A1%2CDE102011076020A1%2CDE102011076022A1%2CDE102011076035A1&mode=liveview
[public domain nasa technologies]: https://technology.nasa.gov/patents
[search demo]: https://patentview.ip-tools.io/?op=eyJhbGciOiJSUzI1NiIsInR5cCI6IkpXVCJ9.eyJkYXRhIjp7ImNvbnRleHQiOiJ2aWV3ZXIiLCJkYXRhc291cmNlIjoib3BzIiwibW9kZSI6ImxpdmV2aWV3IiwicHJvamVjdCI6InF1ZXJ5LXBlcm1hbGluayIsInF1ZXJ5IjoidHh0PShTUzcgb3IgKHRlbGVjb21tdW5pY2F0aW9uIG9yIGNvbW11bmljYXRpb24gb3IgY29tdW5pY2FjaVx1MDBmM24pIG9yIChtb2JpbGUgb3IgTW9iaWxmdW5rbmV0eikgb3IgKG5ldHdvcmsgb3IgKHNlY3VyaXR5IG9yIFNpY2hlcnVuZykpKSBhbmRcbnBhPShtb2JpbCBvciBrb21tdW5pa2F0aW9uKSBhbmRcbmNsPShIMDRXMTIvMTIgb3IgSDA0TDYzLzAyODEgb3IgSDA0TDYzLzA0MTQpXG5ub3QgcG49KENOIG9yIENBIG9yIEpQKVxuIiwidHRsIjoiNjMwNzIwMDAifSwiZXhwIjoxODYwMjkxNDg3LCJpYXQiOjE3OTcyMTk0ODcsImp0aSI6IktxbmZNZU52WXRpMGs5bWpGUTBldGciLCJuYmYiOjE3OTcyMTk0ODd9.UqjYL3TEaVxv2HK3FNNWxK2zYRqPnFPRaMyizfpYGhVDE1ShzI79cDz2tZp2D1c_-UOMF7zXkcNYCevOWxE4o8M0R2ES_ExtFsjP9UEET1gCubEMc19ZErJHCwUTRDRt
[serviva patselect 4.0]: https://serviva.com/software/patselect-4-0/
[USPTO Open Data Portal]: https://data.uspto.gov/
