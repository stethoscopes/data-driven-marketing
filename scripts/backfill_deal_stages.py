#!/usr/bin/env python3
"""Backfill deal stages with labels"""
import os
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).parent.parent))

from dotenv import load_dotenv
import mariadb

from src.engagement_etl.deal_stage_mapper import DEAL_STAGE_MAP

load_dotenv()

conn = mariadb.connect(
    host=os.getenv("DB_HOST", "localhost"),
    port=int(os.getenv("DB_PORT", 3306)),
    user=os.getenv("DB_USER", "etl_user"),
    password=os.getenv("DB_PASSWORD", ""),
    database=os.getenv("DB_NAME", "engagement_dw")
)

cursor = conn.cursor()

print("Backfilling deal stages...")
print(f"Total mappings: {len(DEAL_STAGE_MAP)}")

updated = 0
for stage_id, label in DEAL_STAGE_MAP.items():
    cursor.execute(
        "UPDATE deals SET deal_stage = ? WHERE deal_stage = ?",
        (label, stage_id)
    )
    if cursor.rowcount > 0:
        print(f"  {stage_id} -> {label}: {cursor.rowcount} rows")
        updated += cursor.rowcount

conn.commit()
print(f"\nTotal updated: {updated} rows")

# 남은 숫자 ID 확인
cursor.execute("""
    SELECT deal_stage, COUNT(*) as cnt
    FROM deals
    WHERE deal_stage REGEXP '^[0-9]+$'
    GROUP BY deal_stage
    ORDER BY cnt DESC
    LIMIT 10
""")
remaining = cursor.fetchall()
if remaining:
    print(f"\nRemaining numeric IDs (top 10):")
    for stage, cnt in remaining:
        print(f"  {stage}: {cnt}")

cursor.close()
conn.close()
