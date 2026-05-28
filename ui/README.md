# OCR UI

The Streamlit UI now lives in the top-level `ui/` folder (sibling to `src/`).

## Run locally
- `cd ui`
- `uv run python main.py` (or `uv run streamlit run app.py`)

## Configuration
- Environment is loaded in this order: `UI_ENV_FILE` (if set) → `ui/.env` → repo `.env` → process env.
- Key variables: `API_BASE_URL`, `REQUEST_TIMEOUT`, `CANVAS_WIDTH`, `CANVAS_HEIGHT`.
