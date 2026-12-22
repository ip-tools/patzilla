# Agent Guidelines

## General

Read and follow the vendored [`general` agent skill](.agents/skills/general/SKILL.md)
before working in this repository. It is synced from
[`metagestalt/glim`](https://github.com/metagestalt/glim/blob/main/skills/general/SKILL.md).

## Project

Useful for the PatZilla project.

PatZilla is a patent information research platform with a FastAPI backend,
a Backbone/Marionette frontend, and MongoDB persistence. These guidelines
apply to the whole repository.

### Setup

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
through Corepack; see `docs/contribute/sandbox.md` for the full sandbox setup.

Non-interactive shells do not keep the activation. Prefix commands with
`uv run`.

Start MongoDB for the development server with `make mongodb` in an interactive
terminal.

### Commands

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

### Architecture

- `src/patzilla/web` contains the FastAPI application, settings, middleware, and
  dependency wiring. Register new routers in `ROUTERS` in `src/patzilla/web/app.py`.
- `src/patzilla/navigator` contains navigator views, dossier management, services,
  templates, and static assets.
- `src/patzilla/access` contains adapters for upstream data sources such as EPO/OPS,
  Espacenet, DPMA, and USPTO.
- `src/patzilla/auth` contains authentication behavior: session handling,
  password and magic-link sign-in, middleware, login views, and API routes.
  `src/patzilla/model/identity.py` contains the MongoEngine identity documents.
  See `docs/internals/auth.md`.
- `src/patzilla/util` contains shared utilities; `src/patzilla/boot` contains bootstrap,
  configuration, cache, and logging code.
- `src/patzilla-ui` contains the Backbone/Marionette frontend sources, bundled
  with webpack. `docs` contains the Sphinx/MyST documentation.
- `release/oci` contains the OCI image build configuration. The
  `.github/workflows/release-oci.yml` workflow builds, tests, and publishes
  images to the GitHub Container Registry.

### Data Backends

Those are examples how new data backends can be added, in different flavours.

- [USPTO Open Data Portal]
- [SIP search]
- [MTC depa.tech search]
- [IFI CLAIMS full-text]

### Guidelines

- Do not introduce new uses of Bunch or Munch. Migrate touched code to [attrs]
  or dataclasses.
- Use [mongoengine] models for persistent entities.
- Prefer object-oriented code (OO) for domain and service logic. Follow FastAPI
  idioms — functions and dependencies — for routes and HTTP plumbing.

### Tests

- Prefer integration tests over unit tests where applicable, and use the real
  fixtures in `tests/conftest.py` instead of mocks. The `web_client` and
  `mongo_db` fixtures cover the HTTP application and MongoDB respectively.
- Some tests start MongoDB through `testcontainers`; Docker must be running.
- Browser tests require Playwright browsers; `poe test-js` installs them.
- `pytest` runs doctests in Python modules and `*.rst` files. Keep docstring
  examples deterministic, or mark them with `# doctest: +SKIP`.
- The default test configuration excludes `uspto` tests (`-k 'not uspto'`).
- Keep code compatible with Python 3.10. CI also tests Python 3.15.

### Documentation

- The documentation is written in MyST Markdown. It uses Sphinx for rendering
  and Read the Docs for publishing.
- For features, add a page or section under `docs/` in MyST Markdown and verify
  the build with `poe docs-html`. Run `poe docs-linkcheck` when changing links.
- Do not hand-edit generated files under `docs/_build` or `dist`.
- Do not hand-edit generated or minified assets. Use `yarn build` for
  development bundles, `yarn release` for production bundles, and `make js`
  for the URL cleaner (`make js` also commits the regenerated file).

### Security

- Keep credentials and local configuration out of version control. Never
  force-add ignored files such as `src/patzilla/config/development-local.ini`.

### Before Finishing

- Run `poe lint` and the relevant tests.
- Confirm new behavior has test coverage.
- Update documentation and `CHANGELOG.md` when needed.


[attrs]: https://github.com/python-attrs/attrs
[cattrs]: https://github.com/python-attrs/cattrs
[Conventional Commits]: https://www.conventionalcommits.org/en/v1.0.0/
[Keep a Changelog]: https://keepachangelog.com/en/1.1.0/
[mongoengine]: https://pypi.org/project/mongoengine/
[PyPI]: https://pypi.org/
[uv]: https://docs.astral.sh/uv/
[yarn]: https://yarnpkg.com/

[IFI CLAIMS full-text]: https://github.com/ip-tools/patzilla/commit/7f6c0eede9ad1b267841e3ae245f1bea587f9d7a
[MTC depa.tech search]: https://github.com/ip-tools/patzilla/commit/9b28541860484ab27f04e97376814fd00d76b21b
[SIP search]: https://github.com/ip-tools/patzilla/commit/c6810c60778435576d8e2c35592c1d91a00c3101
[USPTO Open Data Portal]: https://github.com/ip-tools/patzilla/pull/297
