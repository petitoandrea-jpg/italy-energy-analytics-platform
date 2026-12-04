.PHONY: up down reset build psql lint format test ingest ingest-sample dbt-build dbt-full dbt-test dbt-docs all

up:
	docker compose up -d postgres

down:
	docker compose down

reset:
	docker compose down -v
	docker compose up -d postgres

build:
	docker compose --profile cli build app

psql:
	docker compose exec postgres psql -U energy_user -d energy_analytics

lint:
	docker compose --profile cli run --rm app ruff check src tests

format:
	docker compose --profile cli run --rm app ruff format src tests

test:
	docker compose --profile cli run --rm app pytest -v

ingest:
	docker compose --profile cli run --rm app python -m ingestion.main --mode live --days 365

ingest-sample:
	docker compose --profile cli run --rm app python -m ingestion.main --mode sample --days 45

dbt-build:
	docker compose --profile cli run --rm app dbt build --project-dir dbt_project --profiles-dir dbt_project

dbt-full:
	docker compose --profile cli run --rm app dbt build --full-refresh --project-dir dbt_project --profiles-dir dbt_project

dbt-test:
	docker compose --profile cli run --rm app dbt test --project-dir dbt_project --profiles-dir dbt_project

dbt-docs:
	docker compose --profile cli run --rm --service-ports app sh -c "dbt docs generate --project-dir dbt_project --profiles-dir dbt_project && dbt docs serve --project-dir dbt_project --profiles-dir dbt_project --host 0.0.0.0 --port 8080"

all: up build ingest dbt-full
