import os
from pathlib import Path

import yaml

ROOT = Path(__file__).resolve().parent.parent
SOURCES_FILE = Path(os.getenv("SOURCES_FILE", ROOT / "config" / "sources.yml"))


def load_sources() -> dict:
    with open(SOURCES_FILE, encoding="utf-8") as f:
        return yaml.safe_load(f)


def warehouse_dsn() -> str:
    """Postgres connection string for the warehouse, built from env vars."""
    return (
        f"host={os.getenv('WAREHOUSE_HOST', 'localhost')} "
        f"port={os.getenv('WAREHOUSE_PORT', '5433')} "
        f"dbname={os.getenv('WAREHOUSE_DB', 'warehouse')} "
        f"user={os.getenv('WAREHOUSE_USER', 'warehouse')} "
        f"password={os.getenv('WAREHOUSE_PASSWORD', 'warehouse')}"
    )
