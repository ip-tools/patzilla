# Agent Guidelines

PatZilla is a patent information research platform with a FastAPI backend,
a Backbone/Marionette frontend, and MongoDB persistence. These guidelines
apply to the whole repository.

## General

- Respond and write prose in concise language, active voice, and without filler.
- Prefer small, focused changes. Leave touched code better than you found it.
- Keep this file current when project conventions change.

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
`.venv/bin/`, for example `.venv/bin/pytest ...` or `.venv/bin/poe lint`.

Start MongoDB for the development server with `make mongodb` in an interactive
terminal. Never commit credentials or force-add ignored local configuration
such as `patzilla/config/development-local.ini`.

## Commands

Use the `poe` tasks instead of ad-hoc invocations:

```sh
poe check          # run lint and tests
poe lint           # validate pyproject.toml and run ty
poe test           # run Python tests, including doctests
poe test-parallel  # run tests with pytest-xdist
poe test-js        # install Playwright browsers and run UI tests
poe docs-html      # build documentation with warnings as errors
poe watch-py       # run the application with reload
poe watch-js       # rebuild frontend bundles on change
```

Run a single Python test by node ID:

```sh
pytest tests/test_navigator.py::test_navigator_standalone
```

Run a single browser test with the local Playwright binary:

```sh
yarn playwright test tests/ui/navigator.spec.js
```

## Architecture

- `patzilla/web` contains the FastAPI application, settings, middleware, and
  dependency wiring. Register new routers in `ROUTERS` in
  `patzilla/web/app.py`.
- `patzilla/navigator` contains navigator views, dossier management, services,
  templates, and static assets.
- `patzilla/access` contains adapters for upstream data sources such as EPO/OPS,
  Espacenet, DPMA, and USPTO.
- `patzilla/util` contains shared utilities; `patzilla/boot` contains bootstrap,
  configuration, cache, and logging code.
- `patzilla-ui` contains the Backbone/Marionette frontend sources, bundled with
  webpack. `docs` contains the Sphinx/MyST documentation.
- Use [mongoengine] models for persistent entities.
- Use [attrs] for transient entities. Add [cattrs] to the project dependencies
  before relying on it.
- Prefer object-oriented code for domain and service logic. Follow FastAPI
  idioms — functions and dependencies — for routes and HTTP plumbing.
- Extract shared logic when a second caller appears; avoid abstractions for a
  single caller.
- Refactor only code you are already changing. Avoid drive-by rewrites.
- Do not introduce new uses of Bunch or Munch. Migrate touched code to [attrs].

## Tests

- Add or update tests for every behavior change.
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
- Add an entry to `CHANGES.md` under `## Development` for user-visible or
  behavior changes. Tag entries like `[mw]`, `[ui]`, `[qa]`, and `[doc]`.
- Do not hand-edit generated or minified assets. Regenerate them with
  `yarn build` or `make js` (`make js` also commits the regenerated file).

## Before finishing

- Run `poe lint` and the relevant tests.
- Confirm new behavior has test coverage.
- Update documentation and `CHANGES.md` when needed.
- Use `Area: Imperative summary` for commit messages, matching the existing
  history (for example `Project: Update AGENTS.md`), and keep each commit
  focused.

[attrs]: https://pypi.org/project/attrs/
[cattrs]: https://pypi.org/project/cattrs/
[mongoengine]: https://pypi.org/project/mongoengine/
[uv]: https://pypi.org/project/uv/
[yarn]: https://yarnpkg.com/
