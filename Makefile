# BBAP-Sec Agentic SOC — Makefile
#
# One-time environment setup (do this MANUALLY first — not via make;
# `conda activate` cannot run inside a Makefile recipe):
#
#     conda create -n bbap-SOC python=3.11 -y
#     conda activate bbap-SOC
#     make setup
#
.PHONY: setup lint test smoke train eval serve mcp docker clean copilot-eval

setup:                       ## install deps + package (editable) + git hooks
	pip install -r requirements.txt
	pip install -e .
	pip install -r copilot-studio-policy-copilot/prototype/requirements.txt
	pre-commit install

lint:                        ## ruff check + format
	ruff check .
	ruff format .
	ruff check --fix .

test:                        ## unit tests
	pytest tests/unit

smoke:                       ## end-to-end offline smoke test (no API keys needed)
	pytest tests/smoke

train:                       ## train FP-reduction triage classifier -> MLflow
	python -m soc_triage.models.train

eval:                        ## run triage eval on the golden set
	python -m soc_triage.eval.run_eval

serve:                       ## run the FastAPI triage service
	uvicorn soc_triage.serving.app:app --host 0.0.0.0 --port 8000 --reload

mcp:                         ## run the MCP security-tools server (stdio)
	python -m soc_triage.mcp_server.server

docker:                      ## build the serving image
	docker build -f deployment/Dockerfile -t agentic-soc-triage:local .

clean:                       ## remove caches and local MLflow artifacts
	find . -type d -name __pycache__ -exec rm -rf {} +
	rm -rf .pytest_cache .ruff_cache mlruns mlflow.db

copilot-eval:                ## eval + guardrail tests for the Copilot Studio companion
	cd copilot-studio-policy-copilot && \
	python prototype/policy_copilot.py --eval eval/policy_golden_set.jsonl && \
	pytest -q tests