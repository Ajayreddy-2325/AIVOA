PYTHON ?= $(if $(wildcard .venv/bin/python),.venv/bin/python,python3)

.PHONY: install up down seed backend frontend frontend-test frontend-build check-models health test eval demo-cache

install:
	python3 -m venv .venv
	.venv/bin/python -m pip install -r backend/requirements.txt
	cd frontend && npm install

up:
	docker compose up -d db

down:
	docker compose down

seed:
	PYTHONPATH=backend $(PYTHON) -m app.seed

backend:
	PYTHONPATH=backend $(PYTHON) -m uvicorn app.main:app --reload --host 0.0.0.0 --port 8000

frontend:
	cd frontend && npm run dev -- --host 0.0.0.0

frontend-test:
	cd frontend && npm test

frontend-build:
	cd frontend && npm run build

check-models:
	PYTHONPATH=backend $(PYTHON) -m app.scripts.check_models

health:
	curl --fail --silent --show-error http://localhost:8000/api/health

test:
	PYTHONPATH=backend $(PYTHON) -m pytest -q backend/tests

eval:
	PYTHONPATH=backend $(PYTHON) -m app.ai.eval

demo-cache:
	PYTHONPATH=backend $(PYTHON) -m app.ai.demo_cache
