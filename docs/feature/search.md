(feature-search)=

# Search

The **Search** workspace is the starting point for patent research. It
combines a query builder, a data source chooser, search results, and tools for
refining a result set.

## Choose a data source

The data source chooser lists the search backends enabled in your
configuration and available to your user account. EPO OPS is the default
backend. See {ref}`connect` for enabling additional backends and
{ref}`user-model` for granting access through user modules.

## Choose a search mode

### Standard

The standard form maps fields such as full text, classification, applicant,
inventor, country, publication number, and publication date to the query
syntax of the selected data source. Use the tools menu to display the
generated expression values or clear the form.

### Expert

The expert mode accepts a query expression directly. Its syntax depends on the
selected data source, for example CQL for EPO OPS or DEPATISnet, or Lucene-like
expressions for other backends. The query history stores recent expressions
for reuse.

### Numberlist

Numberlist mode accepts publication numbers separated by commas or newlines.
It is useful for looking up a known group of documents or reviewing a
collection. The tools menu can normalise numbers and remove kind codes.

## Refine results

Open **Search modifiers** from the more actions menu to:

- display the full publication cycle for each document;
- choose the first or most recent publication as the representative document;
- remove, replace, or expand patent family members;
- change the sorting field and order.

The more actions menu also provides a permalink to the current search, and the
option to fetch a list of publication numbers for all results.

## Work with results

Search results are shown as document cards. Each card provides access to the
document's bibliographic data, full texts, and family information. Use the
rating widget to add a document to the current collection. See
{ref}`feature-document-view` for the document view and {ref}`collection` for
managing collected documents.
