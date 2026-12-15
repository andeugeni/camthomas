"""
Fetch NBA person IDs for headshot links (optional; used by export_frontend).

    python -m src.data.fetch_nba_ids
"""

from __future__ import annotations

import logging
from pathlib import Path

from nba_api.stats.endpoints import commonallplayers

ROOT = Path(__file__).resolve().parents[2]
RAW_DIR = ROOT / "data" / "raw"
OUT_PATH = RAW_DIR / "nba_api_ids.csv"

logging.basicConfig(
    level=logging.INFO,
    format="%(asctime)s  %(levelname)s  %(message)s",
    datefmt="%H:%M:%S",
)
log = logging.getLogger(__name__)


def main() -> None:
    RAW_DIR.mkdir(parents=True, exist_ok=True)
    players = commonallplayers.CommonAllPlayers(is_only_current_season=0).get_data_frames()[0]
    df_ids = players[["PERSON_ID", "DISPLAY_FIRST_LAST"]]
    df_ids.to_csv(OUT_PATH, index=False)
    log.info("Wrote %s rows -> %s", len(df_ids), OUT_PATH)


if __name__ == "__main__":
    main()