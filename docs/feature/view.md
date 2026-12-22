(feature-document-view)=

# Document view

Each search result or collection entry can be expanded into a document view.
The document view brings together the available information for a publication
and keeps it consistent across data sources.

## Document details

The document details chooser switches between the available views:

- **Biblio** shows bibliographic data such as the publication number,
  publication date, title, abstract, applicants, inventors, and
  classifications.
- **Claims** shows the claims when the configured data sources provide full
  text for the document.
- **Desc** shows the description when full text is available.
- **Family** shows patent family members and their relationships.

Full texts and family data are loaded on demand. The source of each full text
is labelled in the view, for example EPO OPS, Espacenet, or DEPATISconnect.

## Document actions

The document menu provides actions for the current document:

- **Open PDF** downloads the document PDF when a PDF provider is available.
- **Comment** adds or edits a project comment.
- External links open the document in patent office and register services,
  including DPMAregister when enabled.
- The rating widget stores your relevance rating for the document, and the
  remove action takes it out of the collection.

The document view also shows drawings and an image carousel when image data is
available for the publication.

## Embedded view

The navigator can be embedded in another application or opened as a standalone
document view. Embedded routes hide the header, search controls, and workspace
navigation. A document can be addressed directly with a URL such as
`/navigator/embed/item?type=patent&pn=EP0666666A2`.

## Related pages

- {ref}`feature-search` for finding documents.
- {ref}`collection` for collecting and reviewing documents.
- {ref}`connect` for configuring full-text and media providers.
