(privacy)=

# Privacy

## Your research metadata stays on your premises

PatZilla stores your research metadata in your browser's local storage, on your
own device. Project names, collections, ratings, comments, keyword lists,
queries, and display settings stay in the browser. They are not written to a
PatZilla server database and are not sent to patent data providers.

**Confidential or intellectually enriched information never leaves the
researcher's premises.** Which documents you collected, how you rated them,
your comments, and your keyword lists remain local to your browser.

**Your data is not locked into a vendor's database.** You can export each
project as JSON from the **Settings** workspace and import it into another
browser or device. There is no vendor database holding your project data.

## What does leave your browser

PatZilla still needs to talk to the configured data sources to perform a
search or open a document:

- Search expressions and document lookups are sent through the PatZilla server
  to the selected data source backends. Those requests are subject to the
  upstream provider's terms and privacy policy.
- The server caches upstream responses in a local filesystem cache by default.
  When a MongoDB cache is configured using `PATZILLA_CACHE_URI` or `cache.url`,
  application cache data is stored there instead. When MongoDB user storage is
  configured using `PATZILLA_DATABASE_URI` or `mongodb.patzilla.uri`, user
  accounts and sessions are stored there. Project metadata remains in the
  browser.
- Exporting a report or creating a share link is an explicit action. Shared
  links contain only plain document numbers, not ratings or comments.

## What browser-local storage entails

Local storage is tied to the browser profile and site origin:

- Clearing site data for PatZilla, using private browsing, or switching
  browsers, profiles, or devices makes local projects unavailable.
- Export projects as JSON before clearing browser data or moving to another
  device.
- Anyone with access to the same browser profile can read the stored project
  data. Protect your device account and browser profile accordingly.
- A server-side MongoDB backup protects accounts and caches, not the research
  metadata stored in users' browsers.
