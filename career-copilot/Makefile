# Career Copilot Makefile
# Common development tasks

.PHONY: help install test lint format typecheck clean eval run-autofill

# Default target
help:
	@echo "Career Copilot - Development Commands"
	@echo ""
	@echo "Setup:"
	@echo "  make install        Install dependencies with dev extras"
	@echo "  make install-playwright  Install Playwright browsers"
	@echo ""
	@echo "Code Quality:"
	@echo "  make format         Format code with ruff"
	@echo "  make lint           Lint code with ruff"
	@echo "  make typecheck      Type check with mypy"
	@echo "  make check          Run format, lint, and typecheck"
	@echo ""
	@echo "Testing:"
	@echo "  make test           Run all tests"
	@echo "  make test-unit      Run unit tests only"
	@echo "  make test-integration  Run integration tests"
	@echo "  make test-eval      Run evaluation tests"
	@echo "  make test-live      Run live tests (requires API keys)"
	@echo ""
	@echo "Evaluation:"
	@echo "  make eval           Run full evaluation pipeline"
	@echo "  make label-jobs     Interactive job labeling"
	@echo "  make setup-profile  Interactive profile setup"
	@echo ""
	@echo "Running:"
	@echo "  make run JOB=file   Run pipeline on job file"
	@echo "  make autofill JOB=file URL=url  Run autofill on job"
	@echo ""
	@echo "Docker:"
	@echo "  make docker-build   Build Docker image"
	@echo "  make docker-run     Run in Docker (with X11 for autofill)"
	@echo "  make docker-test    Run tests in Docker"
	@echo ""
	@echo "Maintenance:"
	@echo "  make clean          Clean build artifacts"
	@echo "  make clean-data     Clean generated data (screenshots, logs, DBs)"

# Installation
install:
	pip install -e ".[dev]"
	pre-commit install

install-playwright:
	playwright install --with-deps chromium

# Code quality
format:
	ruff format src tests

lint:
	ruff check src tests

typecheck:
	mypy src

check: format lint typecheck

# Testing
test:
	pytest -v

test-unit:
	pytest tests/unit -v

test-integration:
	pytest tests/integration -v

test-eval:
	pytest tests/eval -v

test-live:
	pytest -m live -v

# Evaluation
eval:
	python -m tests.eval.run_eval

label-jobs:
	python scripts/label_jobs.py

setup-profile:
	python scripts/setup_profile.py

# Running
run:
	@if [ -z "$(JOB)" ]; then echo "Usage: make run JOB=data/jobs/your_job.txt"; exit 1; fi
	career-copilot run --job-file $(JOB)

autofill:
	@if [ -z "$(JOB)" ] || [ -z "$(URL)" ]; then echo "Usage: make autofill JOB=data/jobs/your_job.txt URL=https://..."; exit 1; fi
	career-copilot autofill $(JOB) $(URL)

# Docker
docker-build:
	docker build -t career-copilot .

docker-run:
	@echo "Note: For visible browser (autofill), you need X11 forwarding:"
	@echo "  Linux: xhost +local:docker"
	@echo "  Mac: XQuartz with 'Allow connections from network clients'"
	@echo "  Windows: VcXsrv with 'Disable access control'"
	docker run -it --rm \
		-v $(PWD)/config.yaml:/app/config.yaml:ro \
		-v $(PWD)/profile.yaml:/app/profile.yaml:ro \
		-v $(PWD)/.env:/app/.env:ro \
		-v $(PWD)/data:/app/data \
		-v $(PWD)/screenshots:/app/screenshots \
		-v $(PWD)/run_logs:/app/run_logs \
		-v $(PWD)/ledger.db:/app/ledger.db \
		-v $(PWD)/tracker.db:/app/tracker.db \
		-v $(PWD)/consistency.db:/app/consistency.db \
		-e DISPLAY=$${DISPLAY} \
		-v /tmp/.X11-unix:/tmp/.X11-unix \
		career-copilot $(CMD)

docker-test:
	docker run --rm -v $(PWD):/app career-copilot pytest -v

# Cleaning
clean:
	rm -rf build dist *.egg-info
	rm -rf .pytest_cache .mypy_cache .ruff_cache
	find . -type d -name __pycache__ -exec rm -rf {} + 2>/dev/null || true
	find . -type f -name "*.pyc" -delete

clean-data:
	rm -rf screenshots/* run_logs/*
	rm -f ledger.db tracker.db consistency.db data/forms.db data/autofill_runs.db data/github_cache/*.json