.PHONY: setup check fix lint types test test-deploy build package release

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
	pytest -n auto --ignore tests/deploy

test-deploy: ## Deploy the Terraform module to an emulated AWS and use it
	python scripts/package.py --architecture $$(uname -m) --output deploy/aws/terraform/autoalarms-test.zip
	terraform fmt -check -recursive deploy examples
	pytest tests/deploy

package: ## Build the Lambda package that the Terraform module uses
	python scripts/package.py

fix: ## Apply formatting and safe lint fixes
	ruff check --fix .
	ruff format .

build:
	python -m build

release: package ## The Terraform module with the function inside, as one download
	mkdir -p dist
	rm -f dist/autoalarms-aws.zip
	cd deploy/aws/terraform && zip -q ../../../dist/autoalarms-aws.zip *.tf autoalarms.zip
