.PHONY: install setup dashboard demo test

install:
	pip install -e ".[dev]"

setup: install
	python -m agentflow setup

dashboard:
	python -m agentflow dashboard --serve

demo:
	python -m agentflow setup
	python examples/run_life_framework.py

test:
	python -m pytest -q
