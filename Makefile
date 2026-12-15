UV ?= uv
RUN = $(UV) run --locked --extra mcp
EXPORT = $(UV) export --locked --no-dev --no-emit-project --no-header --no-annotate

.PHONY: check lint test check-formats audit update export

check: lint test

lint:
	$(UV) lock --check
	$(EXPORT) | diff -u requirements.txt -
	$(RUN) ruff check . baktune
	$(RUN) ruff format --check . baktune
	$(RUN) ty check

test:
	$(RUN) python -m unittest relay.test_remote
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
