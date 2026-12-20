"""Create the raw schema and tables without loading anything (used by CI)."""
from ingestion.db import connect, ensure_schema

if __name__ == "__main__":
    with connect() as conn:
        ensure_schema(conn)
    print("raw schema ready")
