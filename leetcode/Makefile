up:
	docker compose -f infra/docker-compose.yml up --build

down:
	docker compose -f infra/docker-compose.yml down

logs:
	docker compose -f infra/docker-compose.yml logs -f --tail=200

migrate:
	docker compose -f infra/docker-compose.yml run --rm --build api alembic upgrade head

seed:
	docker compose -f infra/docker-compose.yml run --rm --build api python -m app.seed
