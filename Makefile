.PHONY: setup check fix lint types test build

setup: ## Install the project with its development tools
	python -m pip install -e '.[dev]'
	git config core.hooksPath .githooks

check: lint types test ## Everything CI runs on the code

lint:
	ruff check .
	ruff format --check .

types:
	mypy

test:
	pytest -n auto

fix: ## Apply formatting and safe lint fixes
	ruff check --fix .
	ruff format .

build:
	python -m build
