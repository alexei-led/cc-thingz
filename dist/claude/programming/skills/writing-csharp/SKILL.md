---
{"description":"Write C# and .NET code, ASP.NET Core apps, tests, and project files. For test-suite cleanup use improving-tests.","name":"writing-csharp","user-invocable":false}
---

# C# /.NET Development

Check the nearest `*.csproj`, `Directory.Build.props`, `global.json`, and CI for `TargetFramework(s)`, `LangVersion`, nullable context, and analyzer policy before using newer syntax. Without an explicit `LangVersion`, the C# version follows the TFM (`net8.0` defaults to C# 12; `net6.0` defaults to C# 10, which lacks primary constructors and collection expressions). Raising `LangVersion` or the TFM to unlock syntax needs the user's approval.

## Defaults

- Keep the app's existing choices: controllers vs minimal APIs, DI container, ORM, test framework, NuGet packages.
- Nullable reference types stay on. Model absence with `?` and handle a missing result explicitly (e.g. `NotFound`/`Problem`) instead of `!`; fix warnings at the source.
- Async end to end: no `.Result`, `.Wait()`, or `GetAwaiter().GetResult()`. Pass `CancellationToken` through cancellable boundaries, including EF calls.
- Never let a singleton capture a scoped service (e.g. a `DbContext`); use `IServiceScopeFactory` or `IDbContextFactory` when a singleton needs scoped data.
- Validate request DTOs and message payloads at the handler before mapping to domain types; model binding alone is not validation. Return response DTOs from API boundaries, not entities.
- Bind and validate options at startup (`ValidateOnStart`); inject typed options instead of reading config ad hoc.
- Background services honor the stopping token; replace `Thread.Sleep` with a cancellable wait (`Task.Delay` with the token, or `PeriodicTimer`).

## CLIs

- Existing CLI stack first; the BCL is enough for small tools. Add `System.CommandLine` or Spectre.Console only when the command surface justifies it.
- Keep `Program.cs` thin. For CLI behavior, check exit status and output through the command handler or entrypoint.

## References

- [testing.md](references/testing.md): read when adding or reshaping tests, or when `dotnet test` is slow.
- [linting.md](references/linting.md): read when changing `dotnet format`, analyzers, or warning policy.

Use `dotnet build` or filtered `dotnet test` for the affected project. Include consumers of shared changes. Report gaps.
