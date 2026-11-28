.PHONY: install run-backend run-frontend run test docker-up docker-down db-migrate

install:
	pip install -r requirements.txt
	cd frontend && npm install

run-backend:
	uvicorn api.main:app --reload --host 0.0.0.0 --port 8000

run-frontend:
	cd frontend && API_URL=http://localhost:8000 npm run dev

run:
	$(MAKE) -j2 run-backend run-frontend

test:
	pytest ingestion/tests agent/tests etl/tests -v

docker-up:
	docker compose up --build

docker-down:
	docker compose down

# Re-apply the idempotent schema to the running docker Postgres (keeps data).
db-migrate:
	docker compose exec -T postgres psql -U postgres -d auditflow -v ON_ERROR_STOP=1 -q < repository/schema.sql
