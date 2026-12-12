.DEFAULT_GOAL := help

NODE_VERSION ?= $(shell cat .node-version 2>/dev/null || echo 24)
SKILL_EVAL_ROOT ?= /tmp/cc-thingz-skill-eval-root
SKILL_EVAL_WORKSPACE ?= /tmp/cc-thingz-skill-eval-workspace
SKILL_EVAL_INCLUDE ?= **
SKILL_EVAL_TARGET ?=
SKILL_EVAL_JUDGE ?=
SKILL_EVAL_BASE_URL ?= https://api.openai.com/v1
SKILL_EVAL_API_KEY_ENV ?= OPENAI_API_KEY
# Command line and environment beat .env, which beats the defaults above.
SKILL_EVAL_PROVIDER_VARS := SKILL_EVAL_TARGET SKILL_EVAL_JUDGE SKILL_EVAL_BASE_URL SKILL_EVAL_API_KEY_ENV
SKILL_EVAL_LOG_FORMAT ?= jsonl
SKILL_EVAL_LOG_FILE ?= $(SKILL_EVAL_WORKSPACE)/events.jsonl
SKILL_EVAL_REPORT ?= $(SKILL_EVAL_WORKSPACE)/summary.md
SKILL_EVAL_HTML_REPORT ?= 1
SKILL_EVAL_BASELINE ?= 1
SKILL_EVAL_CONCURRENCY ?= 4
SKILL_EVAL_STRICT ?= 1
SKILL_EVAL_CLI ?= $(shell if command -v agent-skills-eval >/dev/null 2>&1; then printf 'agent-skills-eval'; elif command -v bunx >/dev/null 2>&1; then printf 'bunx agent-skills-eval'; elif command -v fnm >/dev/null 2>&1; then printf 'fnm exec --using $(NODE_VERSION) -- npx --yes agent-skills-eval'; else printf 'npx --yes agent-skills-eval'; fi)
PLUGIN_EVAL_ROOT ?= /tmp/cc-thingz-plugin-eval-root
PLUGIN_EVAL_PACKAGE ?=
PLUGIN_EVAL_JUDGE ?=
PLUGIN_EVAL_MAX_COST ?= 1.00

# --- Lint ---

.PHONY: lint lint-python lint-shell lint-markdown lint-typescript
lint: lint-python lint-shell lint-markdown lint-typescript ## Run all linters (modern tools when available)

lint-python: ## Lint Python files with ruff
	uv run --locked ruff check .
	uv run --locked ruff format --check .

lint-shell: ## Lint shell scripts and Bats fixtures with the same tools as CI
	@command -v shellcheck >/dev/null 2>&1 || { echo "shellcheck not installed"; exit 1; }
	@command -v shfmt >/dev/null 2>&1 || { echo "shfmt not installed"; exit 1; }
	find src scripts -name '*.sh' -exec shellcheck {} +
	find src scripts -name '*.sh' -exec shfmt -i 0 -d {} +
	@# Cover .bats test files and extension-less shell scripts CI also lints
	find tests -name '*.bats' -exec shellcheck {} +
	find tests -name '*.bats' -exec shfmt -i 0 -d {} +
	shfmt -i 0 -d scripts/git-hooks/pre-commit scripts/git-hooks/pre-push scripts/release/release-tag

lint-markdown: ## Lint Markdown files
	bunx --no-install markdownlint-cli2 '**/*.md' '!**/node_modules/**' '!.pi-subagents/**' '!.revmux/**'

lint-typescript: ## Lint and type-check Pi extension TypeScript
	@scripts/tooling/js-tools.sh lint
	bun x tsc --noEmit

# --- Test ---

PYTEST_WORKERS ?= auto
PYTEST_ARGS ?= --durations=15
PYTEST = uv run --locked --extra test python -m pytest tests/ -n $(PYTEST_WORKERS) --dist worksteal $(PYTEST_ARGS)

# Excludes two kinds of slow suite: real-git/worktree/package-install
# end-to-end tests, and hook-validation suites that fork a subprocess (bash,
# python3, git) per case, which account for most of this subset's wall time.
# CI's full `make test` still runs all of them on push to master/main, and on
# a PR whose changed paths match its filter.
TEST_FAST_IGNORE = \
	--ignore=tests/test_agentbundler_release.py \
	--ignore=tests/hooks/test_git_guardrails_branch_cleanup.py \
	--ignore=tests/hooks/test_git_guardrails_e2e.py \
	--ignore=tests/hooks/test_file_protector.py \
	--ignore=tests/hooks/test_notify.py \
	--ignore=tests/hooks/test_smart_lint_compat.py \
	--ignore=tests/test_cleanup_git_script.py \
	--ignore=tests/test_cleanup_worktree_script.py \
	--ignore=tests/test_setup_worktree_script.py \
	--ignore=tests/test_setup_worktree_layout.py \
	--ignore=tests/test_commit_state_script.py \
	--ignore=tests/test_root_compatibility.py \
	--ignore=tests/test_js_tools.py \
	--ignore=tests/test_validate_hooks.py \
	--ignore=tests/test_generate_release_notes.py

.PHONY: test test-fast test-ts test-ts-fast test-shell skill-evals-prepare skill-evals skill-evals-fast skill-evals-summary plugin-evals-prepare plugin-evals
test: ## Run pytest suite
	$(PYTEST)

test-fast: ## Run pytest, skipping the slow suites CI's full run also covers (used by pre-push; see CONTRIBUTING.md)
	$(PYTEST) $(TEST_FAST_IGNORE)

test-ts: ## Run Bun TypeScript tests (Pi extensions)
	bun test tests/pi-extensions --isolate

test-shell: ## Run all Bats hook suites in parallel, with isolated Git config
	@command -v bats >/dev/null 2>&1 || { echo "bats not installed"; exit 1; }
	@printf '%s\0' tests/hooks/*.bats | xargs -0 -n 1 -P 4 \
		env GIT_CONFIG_GLOBAL=/dev/null GIT_CONFIG_NOSYSTEM=1 bats --timing

test-ts-fast: ## Run Bun TypeScript tests, skipping the real-subprocess timeout suite (used by pre-push; see CONTRIBUTING.md)
	bun test tests/pi-extensions --isolate --path-ignore-patterns='**/dispatch.timeout.test.ts'

skill-evals-prepare: ## Build temporary Agent Skills eval tree under /tmp
	uv run --locked python scripts/evals/prepare-skill-evals.py --out $(SKILL_EVAL_ROOT)

skill-evals: skill-evals-prepare ## Run paid Agent Skills evals and print fix-focused summary
	@set -u; \
	if [ -f .env ]; then set -a; . ./.env; set +a; fi; \
	$(foreach v,$(SKILL_EVAL_PROVIDER_VARS),$(if $(filter command line environment,$(origin $(v))),$(v)='$($(v))';)) \
	target="$${SKILL_EVAL_TARGET:-}"; judge="$${SKILL_EVAL_JUDGE:-$$target}"; \
	base_url="$${SKILL_EVAL_BASE_URL:-$(SKILL_EVAL_BASE_URL)}"; \
	key_env="$${SKILL_EVAL_API_KEY_ENV:-$(SKILL_EVAL_API_KEY_ENV)}"; \
	test -n "$$target" || { echo "SKILL_EVAL_TARGET missing" >&2; exit 2; }; \
	test -n "$$(printenv "$$key_env")" || { echo "$$key_env missing" >&2; exit 2; }; \
	mkdir -p $(SKILL_EVAL_WORKSPACE); \
	baseline_flag=""; \
	if [ "$(SKILL_EVAL_BASELINE)" != "0" ]; then baseline_flag="--baseline"; fi; \
	report_flag="--no-report"; \
	if [ "$(SKILL_EVAL_HTML_REPORT)" != "0" ]; then report_flag="--report"; fi; \
	$(SKILL_EVAL_CLI) $(SKILL_EVAL_ROOT) \
		--include '$(SKILL_EVAL_INCLUDE)' \
		--workspace $(SKILL_EVAL_WORKSPACE) \
		$$baseline_flag \
		--target "$$target" \
		--judge "$$judge" \
		--base-url "$$base_url" \
		--api-key-env "$$key_env" \
		--concurrency $(SKILL_EVAL_CONCURRENCY) \
		--log-format $(SKILL_EVAL_LOG_FORMAT) \
		--log-file $(SKILL_EVAL_LOG_FILE) \
		--layout iteration \
		--strict \
		$$report_flag; \
	status=$$?; \
	uv run --locked python scripts/evals/summarize-skill-evals.py $(SKILL_EVAL_WORKSPACE) --markdown $(SKILL_EVAL_REPORT) || true; \
	if [ "$(SKILL_EVAL_STRICT)" = "0" ]; then exit 0; fi; \
	exit $$status

skill-evals-fast: ## Fast paid skill eval loop: no baseline, no HTML, higher concurrency, advisory
	$(MAKE) skill-evals SKILL_EVAL_BASELINE=0 SKILL_EVAL_HTML_REPORT=0 SKILL_EVAL_CONCURRENCY=8 SKILL_EVAL_STRICT=0

skill-evals-summary: ## Print summary for latest skill eval workspace
	uv run --locked python scripts/evals/summarize-skill-evals.py $(SKILL_EVAL_WORKSPACE) --markdown $(SKILL_EVAL_REPORT)

plugin-evals-prepare: ## Build a temp `claude plugin eval` tree for PLUGIN_EVAL_PACKAGE=<name>
	@test -n "$(PLUGIN_EVAL_PACKAGE)" || { echo "set PLUGIN_EVAL_PACKAGE=<package>, e.g. git-flow" >&2; exit 2; }
	uv run --locked python scripts/evals/prepare-plugin-evals.py \
		--package $(PLUGIN_EVAL_PACKAGE) --out $(PLUGIN_EVAL_ROOT)/$(PLUGIN_EVAL_PACKAGE)

plugin-evals: plugin-evals-prepare ## Run claude plugin eval (paid) for PLUGIN_EVAL_PACKAGE=<name>; pass EXTRA_ARGS for --case/--tag/etc
	@test -n "$(PLUGIN_EVAL_JUDGE)" || { echo "set PLUGIN_EVAL_JUDGE=<model>" >&2; exit 2; }
	claude plugin eval $(PLUGIN_EVAL_ROOT)/$(PLUGIN_EVAL_PACKAGE) \
		--ablation with-without --trust-plugin \
		--judge-model "$(PLUGIN_EVAL_JUDGE)" \
		--max-cost-usd $(PLUGIN_EVAL_MAX_COST) \
		$(EXTRA_ARGS)

# --- Validate ---

# `make build` regenerates every derived artifact idempotently and `make check`
# fails if anything diverges from canonical sources. Per-artifact --check
# targets are gone — they duplicated what `make check` already proves
# end-to-end, and disagreed with each other when generators changed.

.PHONY: validate validate-executables validate-genericity validate-hooks lint-instructions
validate: validate-genericity validate-executables validate-hooks check-agbun ## Validate canonical sources and Agent Bundler availability

validate-genericity: ## Reject Claude-only tokens in vendor-neutral base SKILL.md/AGENT.md
	uv run --locked python scripts/validate/validate_genericity.py

validate-hooks: ## Check every generated hook config: events, matchers, and referenced files
	uv run --locked python scripts/validate/validate_hooks.py

lint-instructions: ## Lint agent/skill instructions (advisory)
	@uv run --locked python src/skills/writing-skills/scripts/lint-instructions.py

validate-executables: ## Check shell + Python entry scripts have executable bit
	@fail=0; \
	for f in $$(find src -name 'hook.py' -type f) \
		$$(find src scripts -name '*.sh') \
		scripts/git-hooks/pre-commit scripts/git-hooks/pre-push scripts/release/release-tag; do \
		[ -x "$$f" ] || { echo "ERROR: $$f is not executable"; fail=1; }; \
	done; \
	[ $$fail -eq 0 ] || exit 1

# --- Format ---

.PHONY: fmt
fmt: ## Auto-format Python, JavaScript/TypeScript, and shell files
	uv run --locked ruff check --fix .
	uv run --locked ruff format .
	@scripts/tooling/js-tools.sh format
	find src scripts -name '*.sh' -exec shfmt -i 0 -w {} +
	shfmt -i 0 -w scripts/git-hooks/pre-commit scripts/git-hooks/pre-push scripts/release/release-tag

# --- Agent Bundler build and drift checks ---

.PHONY: build check check-generated check-agbun
check-agbun: ## Require the pinned Agent Bundler with package support
	@command -v agbun >/dev/null 2>&1 || { echo "agbun is required"; exit 1; }
	@test "$$(agbun --version)" = "agbun $$(cat .agentbundler-version)" || { echo "Install the pinned compiler: scripts/setup/install-agbun.sh"; exit 1; }
	@agbun package --help >/dev/null 2>&1 || { echo "agbun with package support is required"; exit 1; }

build: check-agbun ## Regenerate active target layouts with Agent Bundler
	agbun build --root .

check: check-agbun ## Ask Agent Bundler to check generated drift without mutating output
	agbun check --root .

check-generated: build ## Rebuild clean-checkout dependencies and fail if tracked dist output drifts
	@git diff --exit-code -- dist
	agbun check --root .

# --- CI (runs everything) ---

.PHONY: ci
ci: lint validate check-generated ## Validate generated output, then run Python and Bun suites together
	$(MAKE) -j3 test test-ts test-shell

.PHONY: doctor
doctor: ## Inspect installed plugins without changing configuration
	uv run --locked python scripts/diagnostics/doctor.py

# --- Setup ---

.PHONY: setup
setup: ## Install repo-tracked git hooks (pre-commit + pre-push) and dev deps
	git config core.hooksPath scripts/git-hooks
	uv sync --locked --extra test
	@echo "Setup complete — git hooks active via core.hooksPath=scripts/git-hooks"

# --- Push ---

.PHONY: push
push: ## Push master to origin
	git push origin master

# --- Release ---

.PHONY: release release-finalize
release: ## Prepare release metadata and changelog for review (usage: make release V=1.2.0)
ifndef V
	$(error Usage: make release V=1.2.0)
endif
	scripts/release/release-tag prepare v$(V)

release-finalize: ## Validate a clean reviewed release commit and create its local tag (usage: make release-finalize V=1.2.0)
ifndef V
	$(error Usage: make release-finalize V=1.2.0)
endif
	scripts/release/release-tag finalize v$(V)

# --- Help ---

.PHONY: help
help: ## Show this help
	@grep -E '^[a-zA-Z_-]+:.*?## .*$$' $(MAKEFILE_LIST) | sort | \
		awk 'BEGIN {FS = ":.*?## "}; {printf "  \033[36m%-18s\033[0m %s\n", $$1, $$2}'
