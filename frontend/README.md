# CAMTHOMAS Frontend

Next.js app for the player card explorer and redraft projections board.

## Local development

```bash
cd frontend
npm install
npm run dev
# → http://localhost:3005
```

From the repo root you can also use `scripts/dev-frontend.sh` (uses `.tools/node` if present).

## Data

The UI reads committed JSON under `src/data/`:

- `player_cards.json` — from `make publish` / `python -m src.data.export_frontend`
- `similarities.json`, `projection_uncertainty.json`, `redraft_board_history.json`

If `player_cards.json` is missing or empty, the home page falls back to `mockPlayers.ts` for local dev.

## Production build

```bash
cd frontend
npm run build
npm run start
```

Deployed on [Vercel](https://camthomas.vercel.app/) from the `frontend/` directory.