# C# /.NET Tests

Use writing-csharp for toolchain commands. Follow the project's xUnit, NUnit, or
MSTest style.

- Async tests return `async Task`; never `async void`.
- ASP.NET Core: use the project's existing host or `WebApplicationFactory` harness before adding one.
- EF-backed code: test through the real persistence seam (SQLite in-memory or a test container) instead of mocking LINQ providers.
- Cover nullability, cancellation, and permission paths when the code handles them.
- Replace sleeps with deterministic synchronization, a controllable `TimeProvider` (.NET 8+; `FakeTimeProvider` from `Microsoft.Extensions.TimeProvider.Testing` when the project accepts that package), or polling with a hard timeout.
