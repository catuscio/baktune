UV ?= uv
RUN = $(UV) run --locked --extra mcp
EXPORT = $(UV) export --locked --no-dev --no-emit-project --no-header --no-annotate

.PHONY: check lint test check-formats audit update export

check: lint test

# Private, owner-scored comparisons. Tests of this gate also run in normal CI.
# Pass the audited directory and two digests via the environment, never a shell command.
.PHONY: check-benchmark check-evidence check-promotion
check-benchmark:
	$(RUN) python -m unittest discover -s tools -p 'test_agent_gate.py'
	$(RUN) python -m unittest discover -s tools -p 'test_decision*.py'

check-evidence:
	$(RUN) python tools/agent_gate.py

check-promotion:
	$(RUN) python tools/agent_gate.py --promote
	$(MAKE) check check-tla

lint:
	$(UV) lock --check
	$(EXPORT) | diff -u requirements.txt -
	$(RUN) ruff check . baktune
	$(RUN) ruff format --check . baktune
	$(RUN) ty check

test:
	$(RUN) python -m unittest discover -s tools
	$(RUN) python -m unittest discover -s scripts
	$(RUN) python -m unittest discover -s assets/player

# Keep the optional native decoder outside the default environment.
check-formats:
	$(RUN) --isolated --extra formats --no-dev python -m unittest discover -s assets/player

audit:
	$(UV) tree --locked --universal --outdated
	$(UV) audit --locked

export:
	$(EXPORT) --output-file requirements.txt > /dev/null

# Review the resulting lockfile and hashes before committing.
update:
	$(UV) lock --upgrade --refresh
	$(UV) audit --locked
	$(MAKE) export
	$(MAKE) check

.PHONY: check-tla check-p0

check-tla:
	./formal/check.sh

check-p0: check check-tla
	./desktop/check-mac.sh
	cd desktop/src-tauri && PATH="$$HOME/.cargo/bin:$$PATH" cargo test --release --locked
