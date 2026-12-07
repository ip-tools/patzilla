## General

- When responding or writing prose, please always use concise
  language, active voice, and avoid yapping.

## Architecture

- Follow the system's architecture, and keep improving constantly towards
  maintainability and separation of concerns.
- Try to adhere to "don't repeat yourself" (DRY) principles.
- Prefer object-oriented (OO) code style over procedural style.
- Use [attrs] and [cattrs] to build a strong data model backbone of
  transient entities.
- Use [mongoengine] models for persistent entities.

## Tests

- Accompany code with corresponding test cases that covers it.
- Use [uv] and [yarn] for setting up sandbox environments.
- Enter the Python virtual environment at `.venv` for running all commands.
- Prefer running individual Python tests using `pytest -k test_*`.
- Prefer running individual JavaScript tests using `playwright test tests/ui/*.spec.js`.
- Prefer integration tests over unit tests. Less mocks is more confidence!

## Documentation

- Accompany code with corresponding documentation using inline Python
  docstrings. For features, add a section to the `docs` folder where
  applicable, in MyST Markdown format.
- Only for important changes or features, add an item to the changelog
  in `CHANGES.rst`.

## Refactoring

- Always apply paradigms of good [software craftsmanship] while working
  on the codebase.
- If you encounter any uses of Bunch or Munch, try to refactor them
  to [attrs] models.


[attrs]: https://pypi.org/project/attrs/
[cattrs]: https://pypi.org/project/cattrs/
[mongoengine]: https://pypi.org/project/mongoengine/
[software craftsmanship]: https://en.wikipedia.org/wiki/Software_craftsmanship
[uv]: https://pypi.org/project/uv/
[yarn]: https://yarnpkg.com/
