.PHONY: install setup welcome new-user dashboard demo test run report docs docs-serve wiki wiki-check

install:
	pip install -e ".[dev]"

setup: install
	python -m agentflow setup

welcome: install
	python3 -m agentflow welcome

new-user: welcome

dashboard:
	python -m agentflow dashboard --serve

demo:
	python -m agentflow setup
	python examples/run_life_framework.py

run:
	python -m agentflow runbook --name $(or $(NAME),incident) --goal "$(or $(GOAL),demo run)"

live-run:
	python -m agentflow runbook --live $(or $(NAME),production) --goal "$(or $(GOAL),live runbook retrieval)"

report:
	python -m agentflow runs --limit 1 | head -1 | awk '{print $$1}' | xargs -I{} python -m agentflow runs --id {} --export reports/last-run.md

test:
	python -m pytest -q

docs:
	pip install -e ".[docs]" -q
	mkdocs build

docs-serve:
	pip install -e ".[docs]" -q
	mkdocs serve -a 127.0.0.1:8000

wiki:
	git fetch origin '+refs/heads/*:refs/remotes/origin/*'
	python3 scripts/gen_wiki_branch_catalog.py --refresh-prs
	python3 -m pytest -q tests/test_wiki_knowledge_base.py

wiki-check:
	python3 scripts/gen_wiki_branch_catalog.py --check
	python3 -m pytest -q tests/test_wiki_knowledge_base.py
