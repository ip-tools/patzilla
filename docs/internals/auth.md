(auth)=

# Authentication

PatZilla's authentication code is split between the `patzilla.auth` package and
the persistent identity model in `patzilla.model.identity`.

## Layout

| Module | Responsibility |
| --- | --- |
| `patzilla.auth.config` | Typed `[auth]` settings and validation. |
| `patzilla.auth.session` | Server-side session lifecycle, sliding renewal, revocation, and cookie helpers. |
| `patzilla.auth.magic_link` | Magic-link tokens, rate limiting, CSRF checks, redirect validation, and email delivery. |
| `patzilla.auth.service` | FastAPI endpoints below `/api/identity`, including password verification. |
| `patzilla.auth.views` | Browser endpoints `/login`, `/auth`, `/auth/magic/verify`, and `/logout`. |
| `patzilla.auth.middleware` | ASGI middleware that resolves the user into `scope["user"]`. |
| `patzilla.auth.identity.rst` | API usage examples. |
| `patzilla.model.identity` | MongoEngine documents for users, sessions, magic-link tokens, history, and usage metrics, plus provisioning and connection helpers. |

The package boundaries are intentionally simple:

- `patzilla.model.identity` owns persistence. It declares the MongoEngine
  documents and the helpers that read, provision, or connect them.
- `patzilla.auth` owns authentication behavior and HTTP integration. It imports
  the documents from `patzilla.model.identity`.
- `patzilla.web` registers the router and middleware and supplies the request
  dependencies.
- `patzilla.navigator` still hosts the login templates and the login
  JavaScript bundle.

## Compatibility contract

The refactoring preserves:

- the routes `/login`, `/auth`, `/auth/magic/verify`, `/logout`, and
  `/api/identity/*`;
- the `patzilla_session` cookie and its `[auth]` configuration;
- the MongoDB collections `user`, `user_session`, `magic_link_token`,
  `user_history`, and `user_metrics`;
- the trusted reverse-proxy contract using `X-User-Id`;
- password, HTTP Basic, and magic-link sign-in behavior.

No database migration or `nginx-auth` change is required.

## Testing strategy

- Integration tests use the real MongoDB fixtures and cover the session,
  password, magic-link, and view flows.
- Route registration and browser tests continue to exercise the unchanged
  URLs.
- The `nginx-auth` Lua tests remain the contract test for session
  introspection and `Set-Cookie` forwarding.

## Non-goals

- Changing authentication policy, password hashing, or token lifetimes.
- Renaming endpoints or cookies.
- Migrating existing user or session documents.
