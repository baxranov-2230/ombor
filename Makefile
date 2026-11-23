# Ombor POS — tez-tez ishlatiladigan buyruqlar.
.PHONY: up down restart build logs seed migrate revision shell-db shell-api ps clean

up:              ## Stack'ni ko'tarish
	docker compose up -d

build:           ## Qayta build qilib ko'tarish
	docker compose up -d --build

down:            ## To'xtatish
	docker compose down

restart:         ## Qayta ishga tushirish
	docker compose restart

ps:              ## Konteynerlar holati
	docker compose ps

logs:            ## Backend loglari
	docker compose logs -f backend

seed:            ## Namoyish ma'lumotini yuklash
	docker exec ombor_backend python scripts/seed.py

migrate:         ## Migratsiyalarni qo'llash
	docker exec ombor_backend alembic upgrade head

revision:        ## Yangi migratsiya (make revision m="izoh")
	docker exec ombor_backend alembic revision --autogenerate -m "$(m)"

shell-db:        ## psql
	docker exec -it ombor_db psql -U postgres -d ombor

shell-api:       ## Backend konteyneri ichida bash
	docker exec -it ombor_backend bash

clean:           ## Konteyner va TOMLARNI o'chirish (ma'lumot yo'qoladi!)
	docker compose down -v

help:
	@grep -E '^[a-zA-Z_-]+:.*?## .*$$' $(MAKEFILE_LIST) | awk 'BEGIN {FS = ":.*?## "}; {printf "  \033[36m%-12s\033[0m %s\n", $$1, $$2}'
