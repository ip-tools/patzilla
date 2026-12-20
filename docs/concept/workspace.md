(workspace)=

# Projects and workspace

The PatZilla navigator is organised around projects. A project keeps your
current search, collection, ratings, comments, keywords, and display settings
together. The workspace header provides the navigation between the main
activities.

## Workspace tabs

| Tab | Purpose |
| --- | --- |
| **Search** | Build a query, select a data source, and review search results. |
| **Edit** | Manage the current document collection and its ratings. |
| **Review** | Step through the collection as a result list, hiding search controls. |
| **Export** | Create reports, document bundles, and share links. |
| **Keywords** | Configure keyword lists and highlighting styles for full-text views. |
| **Settings** | Rename, import, export, or delete the current project. |

The Search, Edit, Review, Export, Keywords, and Settings tabs can be navigated
with the keyboard using the left and right arrow keys, `Home`, and `End`.
Review is an action rather than a separate pane: it runs a search over the
current collection and keeps the Review tab selected.

## Search modes

The query builder offers three search modes:

- **Standard** uses dedicated fields for full text, classification, applicant,
  inventor, country, publication number, publication date, and other criteria.
- **Expert** accepts a query expression in the syntax of the selected data
  source. The query history keeps recent expressions available.
- **Numberlist** accepts a list of publication numbers and looks them up in
  the selected data source. Use the tools menu to normalise numbers or remove
  kind codes.

Search modifiers refine result presentation. They include showing a document's
full publication cycle, choosing the representative publication, managing
patent family members, and sorting results.

## Collections

The collection is the working set of documents for a project. Add documents
from search results or enter document numbers directly in the **Edit**
workspace. Each entry can be rated, commented on, dismissed, or removed. See
{ref}`collection` for the collection editor and its filters.

## Sharing and embedding

PatZilla supports read-only views for selected documents and numberlists. Use
the **Export** workspace to create a link for authenticated users or an
expiring public link, or use the document view directly when embedding a
document in another application. See {ref}`feature-export` for report and
share options.

## Related pages

- {ref}`feature-search` for search guidance.
- {ref}`feature-document-view` for the document view.
- {ref}`collection` for the collection editor.
