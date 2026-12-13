
import sqlite3
from pathlib import Path
import csv

ROOT = Path(__file__).resolve().parent.parent
DATASET = ROOT / "dataset"

for db in sorted(DATASET.glob("*.sqlite")):
    print("\n" + "=" * 70)
    print("DATABASE:", db.name)

    with sqlite3.connect(db) as conn:
        tables = conn.execute(
            "SELECT name FROM sqlite_master WHERE type='table'"
        ).fetchall()

        for (table,) in tables:
            print("\nTABLE:", table)

            columns = conn.execute(
                f'PRAGMA table_info("{table}")'
            ).fetchall()

            print("COLUMNS:")
            for col in columns:
                print(col[1], "-", col[2])

            count = conn.execute(
                f'SELECT COUNT(*) FROM "{table}"'
            ).fetchone()[0]

            print("TOTAL ROWS:", count)

            rows = conn.execute(
                f'SELECT * FROM "{table}" LIMIT 2'
            ).fetchall()

            print("SAMPLE ROWS:")
            for row in rows:
                print(row)

print("\n" + "=" * 70)
print("CAMPAIGN BRIEFS")

briefs = sorted((DATASET / "campaign_briefs").rglob("*"))

for file in briefs:
    if file.is_file():
        print("FILE:", file.name)
        print(file.read_text(encoding="utf-8", errors="replace"))
        break

print("\nMARKETING REQUESTS")

with open(DATASET / "marketing_requests.csv",
          encoding="utf-8-sig") as f:
    reader = csv.DictReader(f)
    print("COLUMNS:", reader.fieldnames)
    rows = list(reader)
    print("TOTAL REQUESTS:", len(rows))
    print("FIRST REQUEST:", rows[0] if rows else None)

print("\nSTARTER MAIN.PY")
print((ROOT / "code" / "main.py").read_text(encoding="utf-8"))

print("\nINSPECTION COMPLETED")
