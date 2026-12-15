# CAMTHOMAS data pipeline (backend only — does not publish to frontend/)
#
# Usage:
#   make setup          # venv + pip deps
#   make data           # fetch + process (default BASE_YEAR=2027)
#   make fetch          # BR totals + advanced for FETCH_SEASONS
#   make process        # projections → similarities → carmelo → player_cards

ROOT        := $(CURDIR)
VENV        := $(ROOT)/.venv
PYTHON      := "$(VENV)/bin/python"
PIP         := "$(VENV)/bin/pip"

# BR season end-year for the current snapshot (2026-27 NBA → 2027)
BASE_YEAR   ?= 2027
# Re-fetch full 2025-26 (2026) and in-season 2026-27 (2027)
FETCH_SEASONS ?= 2026 2027
FETCH_DELAY   ?= 4.0

export PYTHONPATH := $(ROOT)

.PHONY: setup fetch projections similarities carmelo player-cards process publish data historical eval-backtest eval-compare eval-search

eval-backtest: setup
	$(PYTHON) -m src.models.eval backtest --config config/projection_v1.json

eval-compare: setup
	$(PYTHON) -m src.models.eval compare-v1 --config config/projection_v1.json

eval-search: setup
	$(PYTHON) -m src.models.eval search --grid config/search_grid_v2.json

setup:
	test -d "$(VENV)" || python3 -m venv "$(VENV)"
	$(PIP) install -U pip
	$(PIP) install -r requirements.txt

fetch: setup
	$(PYTHON) -m src.data.fetch --seasons $(FETCH_SEASONS) --force --delay $(FETCH_DELAY)

projections: setup
	$(PYTHON) -m src.models.projections $(BASE_YEAR)
	$(PYTHON) -m src.models.projections $$(($(BASE_YEAR) - 1))

similarities: setup
	$(PYTHON) -m src.models.compute_similarities \
		--base-year $(BASE_YEAR) \
		--out data/processed/similarities.json

carmelo: setup projections
	$(PYTHON) -m src.models.carmelo_adjust --base-year $(BASE_YEAR)

# Fast: rebuild cards CSV only (needs projections + similarities + carmelo CSVs on disk)
player-cards-quick: setup
	$(PYTHON) -m src.data.build_player_cards --base-year $(BASE_YEAR)

player-cards: setup projections similarities carmelo player-cards-quick

# Rebuild historical tables through BASE_YEAR (slow; optional before player-cards)
historical:
	$(PYTHON) -m src.data.pipeline --end-year $(BASE_YEAR)

# All model steps (assumes raw CSVs already present — use `make data` for fetch too)
process: player-cards

# Sync data/processed → frontend/src/data/*.json (no CSV in UI)
publish: setup
	$(PYTHON) -m src.data.export_frontend --base-year $(BASE_YEAR)

# Fetch from Basketball Reference, then rebuild processed artifacts
data: fetch process

# Full backend refresh + frontend JSON export
all: data publish