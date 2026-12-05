.PHONY: install test lint up down api console demo verify benchmark

install:
	pip install -e . -r requirements.txt

test:
	PYTHONPATH=src pytest -v

lint:
	ruff check src tests

up:
	docker compose -f deploy/docker-compose.yml up -d

down:
	docker compose -f deploy/docker-compose.yml down

api:
	PYTHONPATH=src uvicorn voxaudit.api.fastapi_server:app --host 0.0.0.0 --port 8000 --reload

console:
	PYTHONPATH=src streamlit run console/reviewer_console.py

verify:
	PYTHONPATH=src python -m voxaudit.cli verify-policies

benchmark:
	PYTHONPATH=src python -m voxaudit.cli inject-benchmark --calls 50

demo:
	PYTHONPATH=src python -m voxaudit.cli demo
