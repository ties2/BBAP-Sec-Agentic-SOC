.PHONY: setup lint test smoke train eval serve mcp docker clean

setup:                       ## install deps + package (editable) + git hooks
	pip install -r requirements.txt
	pip install -e .
	pre-commit install

lint:                        ## ruff check + format
	ruff check .
	ruff format .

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

clean:
	rm -rf .pytest_cache .ruff_cache **/__pycache__ mlruns mlflow.db
copilot-eval:  ## eval + guardrail tests for the Copilot Studio companion
	cd copilot-studio-policy-copilot && \
	pip install -r prototype/requirements.txt -q && \
	python prototype/policy_copilot.py --eval eval/policy_golden_set.jsonl && \
	pytest -q tests