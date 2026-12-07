(datasource-uspto)=

# USPTO Patent Public Search

PatZilla acquires PDF documents and drawings of US patents and applications from
the [USPTO Patent Public Search](https://ppubs.uspto.gov/pubwebapp/) (PPUBS) service.

## Setup

No credentials are required. PatZilla creates an anonymous PPUBS session on demand,
and renews it transparently when it expires.

## Technical notes

- The API lives at `https://ppubs.uspto.gov/api`. USPTO retired the former
  `/dirsearch-public` endpoints.
- A session is created using `POST /api/users/me/session`. The response yields an
  `x-access-token` header and a case identifier. Both are required for subsequent
  requests.
- Image URLs accept the access token as `requestToken` query parameter, like the
  PPUBS web application uses it. Authenticating image requests through the
  `x-access-token` header only is throttled to one request per ten seconds, which
  renders assembling multi-page documents impracticable.
- Full documents are assembled page by page. Pages are cached individually, so
  repeated requests do not download and convert them again. When USPTO does not
  serve a document, PDF acquisition falls back to EPO OPS.

## See also

- {ref}`datasource-epo-ops`
