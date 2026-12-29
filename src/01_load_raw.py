"""Load the raw SPARCS 2024 inpatient CSV into SQLite, untouched.

Every column is stored as TEXT on purpose: the raw table is an exact copy of
the source file, and all type conversion / cleaning happens in SQL
(sql/02_clean_heart_failure.sql) where it is visible and reviewable.

Usage:  python src/01_load_raw.py
"""
from pathlib import Path
import re
import sqlite3
import time

import pandas as pd

ROOT = Path(__file__).resolve().parents[1]
CSV = ROOT / "data" / "raw" / "sparcs_inpatient_2024.csv"
DB = ROOT / "data" / "sparcs.db"
CHUNK = 200_000


def snake(name: str) -> str:
    """'APR DRG Code' -> 'apr_drg_code'."""
    return re.sub(r"[^a-z0-9]+", "_", name.strip().lower()).strip("_")


def main() -> None:
    start = time.time()
    con = sqlite3.connect(DB)
    con.execute("DROP TABLE IF EXISTS raw_discharges")

    total = 0
    for i, chunk in enumerate(
        pd.read_csv(CSV, dtype=str, keep_default_na=False, chunksize=CHUNK)
    ):
        chunk.columns = [snake(c) for c in chunk.columns]
        chunk = chunk.replace({"": None})  # empty strings -> NULL
        chunk.to_sql("raw_discharges", con, if_exists="append", index=False)
        total += len(chunk)
        print(f"  chunk {i + 1}: {total:,} rows loaded")

    con.commit()
    n = con.execute("SELECT COUNT(*) FROM raw_discharges").fetchone()[0]
    con.close()
    print(f"Done: {n:,} rows in raw_discharges ({time.time() - start:.0f}s) -> {DB}")


if __name__ == "__main__":
    main()
