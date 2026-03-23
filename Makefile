.PHONY: install start test smoke lint format

install:
	uv sync --all-extras

start:
	uv run keep-mcp

start-sse:
	uv run keep-mcp --sse

test:
	uv run pytest tests/test_keep_client.py tests/test_server.py -v

smoke:
	uv run pytest tests/test_smoke.py -v

lint:
	uv run ruff check src/ tests/
	uv run ruff format --check src/ tests/

format:
	uv run ruff check --fix src/ tests/
	uv run ruff format src/ tests/
