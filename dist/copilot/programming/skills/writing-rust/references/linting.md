# Rust Linting

- In a single-file edit hook, `rustfmt --edition <edition> path.rs` is fine; the final check is `cargo fmt --check` so Cargo applies crate settings.
- Fix Clippy warnings instead of adding `#[allow(...)]`; a needed allow stays narrow and states the false positive.
- Run `cargo clippy --fix --allow-dirty --allow-staged` only on a scoped package, after reviewing what it may change.
- Choose `--workspace`, `--all-targets`, or `--all-features` from `[workspace]`, `default-members`, features, and CI flags. Do not change default features to pass a check.
- Install missing components (`rustup component add rustfmt clippy`) only when the user asked for setup.
