# Python Linting

- Fall back to the project's mypy command when that is what it configures.
- Ask before changing rule config in `pyproject.toml` or `pyrightconfig.json`; fix the code instead of loosening rules.
- A `# type: ignore` or `# pyright: ignore` names the rule and the reason.
- Missing imports or stubs: check `uv.lock` and declared dependencies before adding a suppression.
- Exclude generated and vendored code in config, not with ad hoc command filters.
