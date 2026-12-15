(collection)=

# Document collection

Each project has a document collection for numbers you want to rate, review,
or export later. The collection editor lives in the **Edit** workspace.

## Adding documents

Enter one or more publication numbers in the input. Separate multiple numbers
with commas, semicolons, or newlines, then press Enter or click **Add**.
Pasting a list into an empty input adds every number in the clipboard.

The collection keeps the newest entry first. Each row shows the document
number, its age, and actions for rating, copying, and removing the entry.

## Filters and badges

Rows carry **New**, **Rated**, **Dismissed**, and **Seen** badges. The filters
above the list are enabled by default:

- **New** shows entries without a rating, dismissal, or Seen state.
- **Rated** shows entries with a relevance score.
- **Dismissed** shows entries marked as not relevant.
- **Seen** shows entries you have already encountered.

Unchecking a filter hides its rows. The **All** button restores every filter.

## Copy and review

**Copy collection** copies the visible document numbers in displayed order,
one number per line. The filters affect which numbers are copied.
The **Copy** action on a row copies only that document number.

**Review collection** opens the Review workspace and loads the collection as
search results. The Review pager follows the collection, not the previous
search.

## Clear and storage failures

**Clear collection** removes every entry after confirmation. The editor stores
the collection in the browser through localforage. If a write fails, the editor
keeps the previous rows, restores any partially entered numbers, and shows a
retry notice instead of pretending the change succeeded.
