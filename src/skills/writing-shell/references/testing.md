# Shell Testing and Quality Gates

## Choose checks for the script

```bash
shfmt -d script.sh
shellcheck script.sh          # set --shell when the shebang is missing
checkbashisms script.sh       # /bin/sh scripts that claim POSIX
bats tests/                   # Bash-heavy projects
shellspec                     # POSIX or multi-shell behavior
```

- Semgrep shell rules for scripts that handle secrets, downloads, deletion, permissions, or user input.
- `bashate` only when the project already runs it. `shellharden` rewrites can change behavior; use it only with tests and a diff review.

## Test Design

- Use the entrypoint. Assert only the outcomes that distinguish the failure, such as an unsafe path writing outside the target directory.
- Work in temp directories; do not touch the real home, git config, cloud, or system state.
- Pin `PATH`, locale, env vars, and working directory; stub external commands with `PATH` fixtures.
