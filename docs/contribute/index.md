(contributing)=

# Contributing

PatZilla welcomes code contributions, documentation improvements, bug reports,
and feature suggestions. The project is developed on
[GitHub](https://github.com/ip-tools/patzilla).

## Set up a development sandbox

Get the source code and prepare a local environment:

```bash
git clone https://github.com/ip-tools/patzilla.git
cd patzilla
```

Follow {ref}`install-sandbox` to install the Python and JavaScript
dependencies, create a local configuration file, and start the application.

## Run checks before submitting

Run the Python linters and tests:

```bash
poe check
```

Run the browser tests:

```bash
poe test-js
```

Build the documentation and check links when you change documentation:

```bash
poe docs-html
poe docs-linkcheck
```

See {ref}`install-sandbox` for details about test selection, coverage, and
external dependencies.

## Submit a change

1. Create a focused branch from `main`.
2. Keep each commit focused and use a
   [Conventional Commits](https://www.conventionalcommits.org/en/v1.0.0/)
   message, for example `fix(api): report validation errors as ValidationError`.
3. Add or update tests for behavioural changes.
4. Update the documentation and `CHANGES.md` when the change affects users.
5. Open a pull request and describe the problem, solution, and any relevant
   context.

For larger design changes, open an issue first so the approach can be
discussed before implementation.

## Documentation

The documentation uses Sphinx, MyST Markdown, and the Furo theme. Sources live
under `docs/`; `poe docs-html` builds them with warnings treated as errors and
`poe docs-linkcheck` validates external links.

## Report an issue

Use the [GitHub issue tracker](https://github.com/ip-tools/patzilla/issues) to
report bugs, request features, or suggest documentation improvements. Include
the PatZilla version, deployment method, and steps to reproduce problems when
possible.

## Related guides

::::{grid} 1 2 2 4
:gutter: 3

:::{grid-item-card} Development sandbox
:link: install-sandbox
:link-type: ref
Set up a source checkout, build frontend bundles, and run tests.
:::

:::{grid-item-card} Release process
:link: release
:link-type: ref
Package frontend assets, tag a release, and publish packages.
:::

:::{grid-item-card} Authentication
:link: auth
:link-type: ref
Understand the authentication modules, routes, and storage model.
:::
::::

```{toctree}
:maxdepth: 1
:hidden:

sandbox
release
auth
```
