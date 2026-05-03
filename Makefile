.PHONY: up down lint typecheck test migrate seed clean

up:
	docker compose -f infra/docker-compose.yml up -d

down:
	docker compose -f infra/docker-compose.yml down

lint:
	cd backend && ruff check .
	cd frontend && pnpm lint

typecheck:
	cd backend && mypy app
	cd frontend && pnpm typecheck

test:
	cd backend && pytest -xvs
	cd frontend && pnpm test --run

migrate:
	cd backend && alembic upgrade head

seed:
	cd backend && python -m app.db.seed

clean:
	docker compose -f infra/docker-compose.yml down -v --remove-orphans
