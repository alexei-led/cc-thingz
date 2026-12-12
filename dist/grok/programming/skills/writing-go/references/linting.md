# Go Linting

- `--fast-only` belongs only in an explicit hot-path command; the finishing check is the full configured set.
- Keep the golangci-lint cache; `golangci-lint cache clean` is not a routine fix.
- Let golangci-lint choose concurrency (it reads container CPU quota). Do not run two instances in one repo at once.
- Exclude generated, vendor, and fixture code in config, not with ad hoc command filters.
- If one linter dominates runtime, propose a hot-path versus full-gate split instead of disabling it.
