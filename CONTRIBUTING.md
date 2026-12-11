# Contributing to NepaliPOS Toolkit

Thank you for your interest in contributing to **NepaliPOS Toolkit**!

## Development Setup

1. Clone the repository and create a virtual environment (`Python 3.11+`).
2. Install the package in editable mode with dev dependencies:

   ```bash
   pip install -e ".[dev]"
   ```

3. Run all checks before opening a pull request:

   ```bash
   ruff check src tests
   ruff format --check src tests
   mypy src
   pytest --cov
   ```

## Engineering Guidelines

- **Decimal safety:** Never use binary `float` for currency, quantities, discounts, or tax rates. Always use `Decimal`, `int`, or decimal strings converted via `to_decimal`.
- **Strict typing:** All public functions, methods, and dataclasses must have complete type annotations passing `mypy --strict`.
- **Clear assumptions:** Document scope and limitations explicitly (e.g., format-only validation vs official verification, rounding modes).
- **Tests required:** Include unit, edge-case, and invalid-input tests for every change. Target 90%+ coverage.
- **Zero core runtime dependencies:** Do not add third-party runtime dependencies to `[project.dependencies]` without prior discussion.

## Pull Request Process

1. Open or reference an issue describing the problem and acceptance criteria.
2. Work on a focused branch (e.g., `feature/npr-formatter`, `fix/vat-inclusive-rounding`).
3. Ensure `ruff`, `mypy`, and `pytest` pass cleanly.
4. Keep documentation and `CHANGELOG.md` accurate—do not claim planned features are already implemented.
