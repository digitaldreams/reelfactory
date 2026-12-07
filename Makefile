.PHONY: check lint format-check typecheck layers test test-real

check: lint format-check typecheck layers test

lint:
	uv run ruff check .

format-check:
	uv run ruff format --check .

typecheck:
	uv run pyright

layers:
	uv run lint-imports

# Coverage bar applies to the domain and the application; adapters are covered by contract tests.
test:
	uv run pytest --cov --cov-report=term-missing

test-real:
	uv run pytest --real -m real
