# Rust Tests

Use writing-rust for toolchain commands.

- Filter by package and test name in the edit loop; keep full workspace runs, coverage, Miri, and benchmarks as separate tiers. Never `cargo clean` as a routine step.
- Assert error variants or messages only when callers depend on them.
- Prefer small fakes behind local traits over mock frameworks.
- Async tests use the project's macro (`#[tokio::test]`); no blocking mutex guard across `.await`; channels, barriers, or paused time instead of sleeps.
- For unsafe or concurrency-sensitive code, run configured Miri, loom, or sanitizers and report when unavailable.
