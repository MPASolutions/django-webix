.PHONY: help setup test test-browser coverage lint docs demo-setup demo demo-test screenshots clean clean-build clean-pyc sdist
.DEFAULT_GOAL := help

# Every command runs from the root of the repository. docs/demo_and_tests.rst describes them step by step.
PYTHON_VERSION ?= 3.12
VENV_PYTHON := .venv/bin/python
DEMO_PYTHON := demo/.venv/bin/python
DEMO_PORT ?= 8000
BROWSER_TESTS := $(wildcard tests/*_browser.py) tests/test_webix_template_injection.py

# $(call require,<check>,<what is missing>,<command that fixes it>): stops with a message when the check fails.
# The arguments cannot contain commas.
require = @$(1) >/dev/null 2>&1 || { printf '\n  Missing: %s\n  Fix:     %s\n\n' "$(2)" "$(3)" >&2; exit 1; }

REQUIRE_UV = $(call require,command -v uv,uv (https://docs.astral.sh/uv/),curl -LsSf https://astral.sh/uv/install.sh | sh)
REQUIRE_VENV = $(call require,test -x $(VENV_PYTHON),the virtualenv of the tests in .venv,make setup)
# the original django-user-agents package hides the django_user_agents module of this repository
REQUIRE_USER_AGENTS = $(call require,$(VENV_PYTHON) -c "import django_user_agents.parsers",the django_user_agents module of this repository (the original django-user-agents package hides it),uv sync --extra dev --group docs --group browser --reinstall-package django-webix)
REQUIRE_DEMO = $(call require,test -x $(DEMO_PYTHON),the virtualenv of the demo in demo/.venv,make demo-setup)
REQUIRE_DEMO_WEBIX = $(call require,test -f "$$DJANGO_WEBIX_DEMO_WEBIX/skins/compact.min.css",Webix PRO: DJANGO_WEBIX_DEMO_WEBIX must point to its codebase folder (webix.min.js and skins/),export DJANGO_WEBIX_DEMO_WEBIX=/path/to/webix/codebase)

help: ## list the commands
	@perl -nle'print $& if m{^[a-zA-Z_-]+:.*?## .*$$}' $(MAKEFILE_LIST) | awk 'BEGIN {FS = ":.*?## "}; {printf "\033[36m%-14s\033[0m %s\n", $$1, $$2}'

setup: ## create .venv with the package, the dev extra, sphinx and playwright
	$(REQUIRE_UV)
	uv sync --python $(PYTHON_VERSION) --extra dev --group docs --group browser

test: ## run the test suite without the browser tests
	$(REQUIRE_VENV)
	$(REQUIRE_USER_AGENTS)
	env -u DJANGO_WEBIX_TEST_WEBIX $(VENV_PYTHON) -m pytest tests/ -q

test-browser: ## run the browser tests: playwright, chromium and Webix PRO in DJANGO_WEBIX_TEST_WEBIX
	$(REQUIRE_VENV)
	$(REQUIRE_USER_AGENTS)
	DJANGO_WEBIX_TEST_BROWSER_REQUIRED=1 $(VENV_PYTHON) -m pytest $(BROWSER_TESTS) -q

coverage: ## run the test suite with the coverage report in htmlcov/
	$(REQUIRE_VENV)
	$(VENV_PYTHON) -m coverage run --source django_webix -m pytest tests/ -q
	$(VENV_PYTHON) -m coverage report
	$(VENV_PYTHON) -m coverage html

lint: ## check the style with black, isort and flake8
	$(REQUIRE_UV)
	uvx black --check django_webix tests
	uvx isort --check-only django_webix tests
	uvx --from pyproject-flake8 pflake8 django_webix tests

docs: ## build the documentation in docs/_build/html
	$(REQUIRE_VENV)
	$(call require,$(VENV_PYTHON) -c "import sphinx",sphinx in .venv,make setup)
	$(VENV_PYTHON) -m sphinx -b html docs docs/_build/html
	@echo "Open docs/_build/html/index.html"

demo-setup: ## create demo/.venv and the sample data of the demo
	$(REQUIRE_UV)
	demo/setup.sh

demo: ## run the demo on http://127.0.0.1:8000 (DEMO_PORT=8080 make demo for another port), user demo/demo
	$(REQUIRE_DEMO)
	$(REQUIRE_DEMO_WEBIX)
	$(DEMO_PYTHON) demo/manage.py runserver $(DEMO_PORT)

demo-test: ## run the tests of the demo
	$(REQUIRE_DEMO)
	cd demo && .venv/bin/python -m pytest -q

screenshots: ## take the screenshots of the documentation from the demo (docs/static/screens)
	$(REQUIRE_DEMO)
	$(REQUIRE_DEMO_WEBIX)
	$(call require,$(DEMO_PYTHON) -c "import playwright",playwright in demo/.venv,make demo-setup)
	$(call require,$(DEMO_PYTHON) -c "from playwright.sync_api import sync_playwright as s; p = s().start(); p.chromium.launch().close(); p.stop()",the browser of playwright,$(DEMO_PYTHON) -m playwright install --only-shell chromium)
	$(DEMO_PYTHON) demo/screenshots.py

clean: clean-build clean-pyc ## remove build and Python file artifacts

clean-build: ## remove build artifacts
	rm -fr build/ dist/ *.egg-info

clean-pyc: ## remove Python file artifacts
	find . -path ./.venv -prune -o -path ./demo/.venv -prune -o \( -name '*.pyc' -o -name '*.pyo' -o -name '*~' \) -exec rm -f {} +

sdist: clean ## build the source and wheel packages in dist/
	$(REQUIRE_UV)
	uv build
	ls -l dist
