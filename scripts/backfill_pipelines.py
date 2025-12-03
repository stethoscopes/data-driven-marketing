#!/usr/bin/env python3
"""Backfill pipeline IDs with labels"""
import os
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).parent.parent))

from dotenv import load_dotenv
import mariadb

from src.engagement_etl.pipeline_mapper import PIPELINE_MAP

load_dotenv()

conn = mariadb.connect(
    host=os.getenv("DB_HOST", "localhost"),
    port=int(os.getenv("DB_PORT", 3306)),
    user=os.getenv("DB_USER", "etl_user"),
    password=os.getenv("DB_PASSWORD", ""),
    database=os.getenv("DB_NAME", "engagement_dw")
)

cursor = conn.cursor()

print("Backfilling pipeline IDs...")
print(f"Total mappings: {len(PIPELINE_MAP)}")

updated = 0
for pipeline_id, label in PIPELINE_MAP.items():
    cursor.execute(
        "UPDATE deals SET pipeline_id = ? WHERE pipeline_id = ?",
        (label, pipeline_id)
    )
    if cursor.rowcount > 0:
        print(f"  {pipeline_id} -> {label}: {cursor.rowcount} rows")
        updated += cursor.rowcount

conn.commit()
print(f"\nTotal updated: {updated} rows")

# 결과 확인
cursor.execute("""
    SELECT pipeline_id, COUNT(*) as cnt
    FROM deals
    GROUP BY pipeline_id
    ORDER BY cnt DESC
""")
print("\nPipeline distribution:")
for pipeline, cnt in cursor.fetchall():
    print(f"  {pipeline}: {cnt}")

cursor.close()
conn.close()
