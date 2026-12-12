# Python Linting

Run the project's configured linters; the smart-lint hook runs them per edit where installed.

- Fall back to the project's mypy command when that is what it configures.
- Fix the code instead of loosening Ruff rules or type strictness. Ask before changing rule config in `pyproject.toml` or `pyrightconfig.json`.
- A `# type: ignore` or `# pyright: ignore` names the rule and the reason. No blanket ignores.
- Missing imports or stubs: check `uv.lock` and declared dependencies before adding a suppression.
- Exclude generated and vendored code in config, not with ad hoc command filters.
