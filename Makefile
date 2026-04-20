.PHONY: install dev test lint fmt run ollama-pull ngrok clean

PY ?= python3
VENV ?= .venv
BIN = $(VENV)/bin

install:
	$(PY) -m venv $(VENV)
	$(BIN)/pip install -U pip
	$(BIN)/pip install -e ".[dev]"

run:
	$(BIN)/uvicorn app.main:app --host 0.0.0.0 --port 8000 --reload

dev: run

test:
	$(BIN)/pytest -q

lint:
	$(BIN)/ruff check app tests

fmt:
	$(BIN)/ruff check --fix app tests
	$(BIN)/ruff format app tests

ollama-pull:
	ollama pull qwen2.5:7b

# Start ngrok on port 8000 (requires ngrok installed + authed)
ngrok:
	ngrok http 8000

clean:
	rm -rf $(VENV) .pytest_cache .ruff_cache .mypy_cache build dist *.egg-info
	find . -name "__pycache__" -type d -exec rm -rf {} +
