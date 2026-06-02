.PHONY: install run-backend run-frontend run test

install:
	pip install -r requirements.txt

run-backend:
	uvicorn api.main:app --reload --host 0.0.0.0 --port 8000

run-frontend:
	streamlit run dashboard/app.py --server.port 8501

run:
	$(MAKE) -j2 run-backend run-frontend

test:
	pytest ingestion/tests agent/tests etl/tests -v

docker-up:
	docker compose up --build

docker-down:
	docker compose down
