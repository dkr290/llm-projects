from __future__ import annotations

import os
from dataclasses import dataclass


@dataclass(frozen=True)
class AppConfig:
    base_url: str = os.getenv("PROMPT_DIRECTOR_BASE_URL", "http://localhost:1234/v1")
    api_key: str = os.getenv("PROMPT_DIRECTOR_API_KEY", "lm-studio")
    default_model: str = os.getenv("PROMPT_DIRECTOR_MODEL", "")
    prompts_dir: str = os.getenv("PROMPT_DIRECTOR_PROMPTS_DIR", "")
    data_dir: str = os.getenv("PROMPT_DIRECTOR_DATA_DIR", ".prompt-director")
    default_temperature: float = 0.7
    default_max_image_edge: int = 1024
    server_host: str = os.getenv("PROMPT_DIRECTOR_HOST", "127.0.0.1")
    server_port: int = int(os.getenv("PROMPT_DIRECTOR_PORT", "7860"))


CONFIG = AppConfig()
