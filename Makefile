.PHONY: install run eval test frontend

install:
	pip install -r requirements.txt
	cd frontend && npm install

run:
	uvicorn backend.main:app --host 0.0.0.0 --port 8000

frontend:
	cd frontend && npm run dev

eval:
	python eval/harness.py

test:
	pytest -q
