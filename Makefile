.PHONY: help build up down restart logs seed ps db-shell clean test-model setup-notebook run-notebook run-notebook-2025 etl-era5 etl-tomtom etl-aqms-dishub etl-merge etl-all install-gat

help:
	@echo "JAK-AIR AI Docker, ETL, API & Research Commands:"
	@echo "  make build             - Build Docker images"
	@echo "  make up                - Start PostgreSQL, FastAPI (:8000), and Streamlit (:8501)"
	@echo "  make down              - Stop and remove containers"
	@echo "  make restart           - Restart all services"
	@echo "  make seed              - Seed PostgreSQL database from CSVs in data/"
	@echo "  make install-gat       - Install PyTorch CPU & sklearn inside app container for GAT-BiLSTM-AT"
	@echo "  make etl-era5          - Run ETL 1: Fetch ERA5 meteorology (dummy/live)"
	@echo "  make etl-tomtom        - Run ETL 2: Fetch TomTom traffic (dummy/live)"
	@echo "  make etl-aqms-dishub   - Run ETL 3: Ingest AQMS & Dishub data (dummy/live)"
	@echo "  make etl-merge         - Run ETL 4: Merge 4 sources, compute lags & upsert PostgreSQL"
	@echo "  make etl-all           - Run full ETL pipeline (all 4 modules)"
	@echo "  make logs              - Tail logs from all services"
	@echo "  make ps                - Show running containers"
	@echo "  make db-shell          - Open psql shell in PostgreSQL container"
	@echo "  make test-model        - Run automated model & notebook verification inside Docker"
	@echo "  make setup-notebook    - Create local .venv_research for running .ipynb notebooks"
	@echo "  make run-notebook      - Open 2024 local research notebook in Jupyter Lab"
	@echo "  make run-notebook-2025 - Open 2025 Transformer + ERA5 notebook in Jupyter Lab"
	@echo "  make clean             - Stop containers and remove database volume"

build:
	docker compose build

up:
	docker compose up -d

down:
	docker compose down

restart:
	docker compose restart

seed:
	docker compose exec app python db/seed_db.py

logs:
	docker compose logs -f

ps:
	docker compose ps

db-shell:
	docker compose exec db psql -U jakair -d jakair_db

clean:
	docker compose down -v


test-model:
	docker compose exec app python scripts/test_model_and_notebook.py

setup-notebook:
	python3 -m venv .venv_research
	.venv_research/bin/pip install --upgrade pip
	.venv_research/bin/pip install jupyterlab ipykernel cdsapi tensorflow torch scikit-learn pandas numpy matplotlib seaborn shap tigramite networkx

run-notebook:
	.venv_research/bin/jupyter lab research_reference/Transformer_AQI_Jakarta_2024_Local.ipynb

run-notebook-2025:
	.venv_research/bin/jupyter lab research_reference/Transformer_AQI_Jakarta_2025_L.ipynb


etl-era5:
	docker compose exec api python -m etl.fetch_era5

etl-tomtom:
	docker compose exec api python -m etl.fetch_tomtom

etl-aqms-dishub:
	docker compose exec api python -m etl.ingest_aqms_dishub

etl-merge:
	docker compose exec api python -m etl.merge_to_postgres

etl-all: etl-era5 etl-tomtom etl-aqms-dishub etl-merge


install-gat:
	docker compose exec app pip install --no-cache-dir -r requirements-gat.txt
