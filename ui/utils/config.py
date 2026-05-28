from __future__ import annotations

import os
from dataclasses import dataclass
from pathlib import Path

from dotenv import load_dotenv


@dataclass
class Settings:
    api_base_url: str
    request_timeout: float = 10.0
    canvas_width: int = 1200
    canvas_height: int = 800


def load_settings() -> Settings:
    """
    Load UI settings from environment.

    Resolution order (first match wins):
      1. File pointed to by UI_ENV_FILE (absolute or relative)
      2. ui/.env (next to this package)
      3. repo root .env
      4. Process environment only

    Environment variables:
      - API_BASE_URL: backend base URL (e.g., http://localhost:8000)
      - REQUEST_TIMEOUT: HTTP timeout in seconds
      - CANVAS_WIDTH / CANVAS_HEIGHT: default canvas size
    """
    ui_root = Path(__file__).resolve().parents[1]
    repo_root = ui_root.parent

    env_candidates = []

    ui_env_file = os.getenv("UI_ENV_FILE")
    if ui_env_file:
        env_candidates.append(Path(ui_env_file).expanduser())

    env_candidates.extend(
        [
            ui_root / ".env",
            repo_root / ".env",
        ]
    )

    for env_path in env_candidates:
        if env_path.is_file():
            load_dotenv(env_path, override=False)
            break
    else:
        load_dotenv(override=False)

    api_base_url = os.getenv("API_BASE_URL", "http://localhost:8000")
    timeout = float(os.getenv("REQUEST_TIMEOUT", "10"))
    canvas_w = int(os.getenv("CANVAS_WIDTH", "1200"))
    canvas_h = int(os.getenv("CANVAS_HEIGHT", "800"))

    return Settings(
        api_base_url=api_base_url.rstrip("/"),
        request_timeout=timeout,
        canvas_width=canvas_w,
        canvas_height=canvas_h,
    )


# API v2 Endpoints
settings = load_settings()
API_BASE_URL = settings.api_base_url
API_V2_BASE = f"{API_BASE_URL}/api/v2/ocr"

# Default TTL (10 minutes)
DEFAULT_TTL_SECONDS = 600
