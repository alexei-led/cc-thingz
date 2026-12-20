---
{"allowed-tools":["Task","TaskOutput","Read","Grep","Glob","LS","Edit","Write","AskUserQuestion","Bash(go test *)","Bash(go tool *)","Bash(golangci-lint *)","Bash(pytest *)","Bash(uv run pytest *)","Bash(bun test *)","Bash(bun run *)","Bash(npm test *)","Bash(pnpm test *)","Bash(yarn test *)","Bash(vitest *)","Bash(jest *)","Bash(npx vitest *)","Bash(npx jest *)","Bash(node --test *)","Bash(npx playwright *)","Bash(bunx playwright *)","Bash(cargo test *)","Bash(cargo nextest *)","Bash(dotnet test *)","Bash(./gradlew *)","Bash(./mvnw *)"],"argument-hint":"[review|refactor|coverage|tdd|performance|full]","description":"Improve test quality or speed, remove redundant cases, assess coverage gaps, or work in TDD when requested. For production bugs use fixing-code.","name":"improving-tests","user-invocable":true}
---

# Test Improvement

Keep the smallest readable suite that catches meaningful failures. Treat
tests as code: each case costs time to read, run, and maintain.

## What earns a test

- Identify a plausible failure that existing checks miss, including rare
  failures with serious consequences. Use coverage to find gaps, not to set a quota.
- Reuse a check or extend an existing case before adding one. A one-off
  reproduction can be enough.
- Check observable behavior at the cheapest reliable boundary. For example,
  exercise the installed command rather than assert a string in `package.json`.
  Mock only system boundaries. Prefer real wiring when wiring is the risk.
- Fold duplicates and remove obsolete cases in scope. Keep distinct failure
  paths, even if they have never failed. Don't hide failures to make a run fast.

## Scope and speed

Infer the goal from the request. Review without edits when asked for findings.
Ask before adding tools or changing production code outside an approved TDD
task. Use TDD only on request: see one case fail for the expected reason
before implementing it.

For speed work, time the same command before and after. Check discovery,
setup, sleeps, and external I/O. Isolate parallel workers. Keep expensive
checks out of the edit loop unless the change needs them.

Consult a language note only for relevant runner or isolation details:
[C#](references/csharp.md), [Go](references/go.md),
[Java/Kotlin](references/java-kotlin.md), [Python](references/python.md),
[Rust](references/rust.md), [TypeScript](references/typescript.md),
[browser](references/web.md).

Run the affected checks. Report any verification gap and, for speed work,
the measured change.

## Platform additions

`$ARGUMENTS` can specify `review`, `refactor`, `coverage`, `performance`,
`full`, or explicit `tdd`. `full` covers suite quality and speed, not TDD.
