# Python Testing

## Pytest Setup

- New config: `testpaths`, `--import-mode=importlib`, `--strict-markers`, `-ra`.
- Mark slow tiers (`integration`, `e2e`, `live`) and keep them out of the default run.
- Add `pytest-asyncio`, `pytest-cov`, `pytest-timeout`, `pytest-xdist`, `pytest-mock`, or Hypothesis only when tests need them or the project already has them.
- With `pytest-asyncio` in `asyncio_mode = "auto"`, async tests need no marker.

## Style

- Factory fixtures for data with per-test variation. Use autouse only for isolation every test needs.
- Prefer `tmp_path` over mocking the local filesystem.
- CLIs: Click's `CliRunner`, or call `main(argv)` and assert exit code plus `capsys` output. Spawn a subprocess only when `main(argv)` cannot give the same signal.
- Hypothesis fits parsers, serializers, and normalizers with many edge cases.
