# Agent Guidelines

PatZilla is a patent information research platform with a FastAPI backend,
a Backbone/Marionette frontend, and MongoDB persistence. These guidelines
apply to the whole repository.

## General

- Respond and write prose in concise language, active voice, and avoid yapping / without filler.
- Prefer small, focused changes. Leave touched code better than you found it.
- Keep this file current when project conventions change.
- When someone says "submit a patch", they usually mean "please commit, push, and create or update a PR".

## Setup

Use [uv] for Python and [yarn] for JavaScript. Create the Python environment
and install the development and test extras:

```sh
uv venv --python 3.15 --seed .venv
source .venv/bin/activate
uv pip install --editable='.[develop,test]'
```

For documentation work, install the `docs` extra as well:
`uv pip install --editable='.[develop,test,docs]'`.

Install JavaScript dependencies with `yarn install`. The project uses Yarn 4
through Corepack; see `docs/install/sandbox.md` for the full sandbox setup.

Non-interactive shells do not keep the activation. Prefix commands with
`uv run`.

Start MongoDB for the development server with `make mongodb` in an interactive
terminal. Never commit credentials or force-add ignored local configuration
such as `src/patzilla/config/development-local.ini`.

## Commands

Use the `poe` tasks instead of ad-hoc invocations:

```sh
poe check          # run lint and tests
poe lint           # validate pyproject.toml and run ty
poe test           # run Python tests, including doctests
poe test-coverage  # run tests with coverage reporting
poe test-parallel  # run tests with pytest-xdist
poe test-js        # install Playwright browsers and run UI tests
poe test-js-coverage # run UI tests and generate browser coverage
poe docs-html      # build documentation with warnings as errors
poe watch-py       # run the application with reload
poe watch-js       # rebuild frontend bundles on change
```

Run a single Python test by node ID:

```sh
poe test 'tests/test_navigator.py::test_navigator_standalone'
```

Run a single Python test with code coverage:

```sh
poe test-coverage 'tests/test_navigator.py::test_navigator_standalone'
```

Run a single browser test with the local Playwright binary:

```sh
yarn playwright test tests/ui/navigator.spec.js --grep "navigator loads the query builder"
```

## Architecture

- `src/patzilla/web` contains the FastAPI application, settings, middleware, and
  dependency wiring. Register new routers in `ROUTERS` in `src/patzilla/web/app.py`.
- `src/patzilla/navigator` contains navigator views, dossier management, services,
  templates, and static assets.
- `src/patzilla/access` contains adapters for upstream data sources such as EPO/OPS,
  Espacenet, DPMA, and USPTO.
- `src/patzilla/auth` contains authentication behavior: session handling,
  password and magic-link sign-in, middleware, login views, and API routes.
  `src/patzilla/model/identity.py` contains the MongoEngine identity documents.
  See `docs/development/auth.md`.
- `src/patzilla/util` contains shared utilities; `src/patzilla/boot` contains bootstrap,
  configuration, cache, and logging code.
- `src/patzilla-ui` contains the Backbone/Marionette frontend sources, bundled
  with webpack. `docs` contains the Sphinx/MyST documentation.
- `release/oci` contains the OCI image build configuration. The
  `.github/workflows/release-oci.yml` workflow builds, tests, and publishes
  images to the GitHub Container Registry.

## By example

Those are examples how new data backends can be added, in different flavours.

- [USPTO Open Data Portal]
- [SIP search]
- [MTC depa.tech search]
- [IFI CLAIMS full-text]

## Programming anything

- Please write concise and modular code.
- Please add brief inline comments across the board to explain code concisely.
- Before writing _any_ code, do an expert search on pypi.org or npmjs.com,
  to check if existing code can be reused.

## Programming Python

- Use [attrs] and [cattrs] for transient entities to build a strong data model
  backbone.
- Use [mongoengine] models for persistent entities.
- Prefer object-oriented code (OO) for domain and service logic. Follow FastAPI
  idioms — functions and dependencies — for routes and HTTP plumbing.
- Use object composition instead of overloading classes with too much functionality.
- Extract shared logic when a second caller appears (DRY); avoid abstractions
  for a single caller.
- Refactor only code you are already changing. Avoid drive-by rewrites.
- Do not introduce new uses of Bunch or Munch. Migrate touched code to [attrs].
- Add sensible and concise docstrings on classes, methods, and functions.
  In situations that satisfy it, be more verbose but easy to understand.

## Tests

- Prefer integration tests over unit tests, and use the real fixtures in
  `tests/conftest.py` instead of mocks. The `web_client` and `mongo_db`
  fixtures cover the HTTP application and MongoDB respectively.
- Some tests start MongoDB through `testcontainers`; Docker must be running.
- Browser tests require Playwright browsers; `poe test-js` installs them.
- `pytest` runs doctests in Python modules and `*.rst` files. Keep docstring
  examples deterministic, or mark them with `# doctest: +SKIP`.
- The default test configuration excludes `uspto` tests (`-k 'not uspto'`).
- Keep code compatible with Python 3.10. CI also tests Python 3.15.

## Documentation

- Document public modules, classes, and functions with Python docstrings.
- For features, add a page or section under `docs/` in MyST Markdown and verify
  the build with `poe docs-html`.
- Add an entry to `CHANGES.md` under `## Development` for features and important
  user-visible changes. Tag entries like `[mw]`, `[ui]`, `[qa]`, `[feat]`, and `[doc]`.
- Please do not add entries to `CHANGES.md` for minor changes or refactorings.
- Do not hand-edit generated or minified assets. Use `yarn build` for
  development bundles, `yarn release` for production bundles, and `make js`
  for the URL cleaner (`make js` also commits the regenerated file).

## Before finishing

- Run `poe lint` and the relevant tests.
- Confirm new behavior has test coverage.
- Update documentation and `CHANGES.md` when needed.
- Use `category: Imperative summary` for commit messages, with possible
  prefixes being one of `project:`, `tests:`, `ci:`, `js:`, `ui:`, `py:`,
  or `data:`. Example: `project: Update AGENTS.md`, and keep each commit
  focused.


[attrs]: https://pypi.org/project/attrs/
[cattrs]: https://pypi.org/project/cattrs/
[mongoengine]: https://pypi.org/project/mongoengine/
[uv]: https://pypi.org/project/uv/
[yarn]: https://yarnpkg.com/

[IFI CLAIMS full-text]: https://github.com/ip-tools/patzilla/commit/7f6c0eede9ad1b267841e3ae245f1bea587f9d7a
[MTC depa.tech search]: https://github.com/ip-tools/patzilla/commit/9b28541860484ab27f04e97376814fd00d76b21b
[SIP search]: https://github.com/ip-tools/patzilla/commit/c6810c60778435576d8e2c35592c1d91a00c3101
[USPTO Open Data Portal]: https://github.com/ip-tools/patzilla/pull/297
