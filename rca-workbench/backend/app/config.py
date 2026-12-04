"""Environment-backed settings for the local API."""

import os
from pathlib import Path

from dotenv import load_dotenv

PROJECT_ROOT = Path(__file__).resolve().parents[2]
load_dotenv(PROJECT_ROOT / ".env")

DATABASE_URL = os.getenv(
    "DATABASE_URL",
    "postgresql+psycopg://rca:rca_dev_only@localhost:5432/rca_workbench",
)
GROQ_MODEL = os.getenv("GROQ_MODEL", "openai/gpt-oss-120b")
GROQ_MODEL_DEV = os.getenv("GROQ_MODEL_DEV", "openai/gpt-oss-20b")
