# CAMTHOMAS data pipeline (backend only — does not publish to frontend/)
#
# Usage:
#   make setup          # venv + pip deps
#   make data           # fetch + process (default BASE_YEAR=2027, the card snapshot)
#   make fetch          # BR totals + advanced for FETCH_SEASONS
#   make process        # projections → similarities → camthomas → player_cards
#
# BASE_YEAR is the season on the card (box score, header, actuals), even
# while that season is in progress. PROJ_YEAR is the last completed season
# (max GP >= 70, else step back). SPS, CARMELO, and comps use PROJ_YEAR.

ROOT        := $(CURDIR)
VENV        := $(ROOT)/.venv
PYTHON      := "$(VENV)/bin/python"
PIP         := "$(VENV)/bin/pip"

# Card snapshot end-year (2026-27 NBA → 2027), including an in-progress season.
BASE_YEAR   ?= 2027
# Last completed season for SPS / CARMELO / comps. Not a fixed year.
PROJ_YEAR   := $(shell PYTHONPATH="$(ROOT)" python3 -m src.data.seasons $(BASE_YEAR))
# Re-fetch full 2025-26 (2026) and in-season 2026-27 (2027)
FETCH_SEASONS ?= 2026 2027
FETCH_DELAY   ?= 4.0

export PYTHONPATH := $(ROOT)

.PHONY: setup fetch projections similarities camthomas player-cards process publish data historical eval-backtest eval-compare eval-search minutes-engine ratings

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
	@echo "SPS projection season $(PROJ_YEAR); card actual season $(BASE_YEAR)"
	$(PYTHON) -m src.models.projections $(PROJ_YEAR)

similarities: setup
	$(PYTHON) -m src.models.compute_similarities \
		--base-year $(PROJ_YEAR) \
		--out data/processed/similarities.json

camthomas: setup projections
	$(PYTHON) -m src.models.camthomas_adjust --base-year $(PROJ_YEAR)

# Fast: rebuild cards CSV only (needs projections + similarities + camthomas CSVs on disk)
player-cards-quick: setup
	$(PYTHON) -m src.data.build_player_cards \
		--base-year $(BASE_YEAR) \
		--projection-year $(PROJ_YEAR)

# Cards read the SPS and CARMELO vintages already on disk (PROJ_YEAR).
# Those files are not rebuilt here: year 0 is not an input, and the
# in-progress totals must not be blended in. Refresh them with
# `make projections` and `make camthomas` when the completed season moves.
player-cards: setup similarities player-cards-quick

# Rebuild historical tables through BASE_YEAR (slow; optional before player-cards)
historical:
	$(PYTHON) -m src.data.pipeline --end-year $(BASE_YEAR)

# All model steps (assumes raw CSVs already present — use `make data` for fetch too)
process: player-cards

# Sync data/processed → frontend/src/data/*.json (no CSV in UI)
publish: setup
	$(PYTHON) -m src.data.export_frontend \
		--base-year $(BASE_YEAR) \
		--projection-year $(PROJ_YEAR)

# Fetch from Basketball Reference, then rebuild processed artifacts
data: fetch process

# Full backend refresh + frontend JSON export
all: data publish

# Separate full-health minutes engine. Does not run SPS or CARMELO.
minutes-engine: setup
	$(PYTHON) -m src.minutes_engine --season $(BASE_YEAR)

# Chess-style team Elo from opening night. Does not run SPS.
ratings: setup
	$(PYTHON) -m src.ratings --season $(BASE_YEAR) --refresh
