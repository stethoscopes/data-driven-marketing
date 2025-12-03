#!/usr/bin/env python3
"""
Backfill UTM parameters for existing engagement events.

Usage:
    python scripts/backfill_utm.py [--dry-run]
"""

import json
import sys
import argparse
from pathlib import Path

# Add project root to path
project_root = Path(__file__).parent.parent
sys.path.insert(0, str(project_root))

import mariadb
from dotenv import load_dotenv
import os

from src.engagement_etl.utm_parser import extract_utm_params

load_dotenv()


def run_backfill(dry_run: bool = False):
    conn = mariadb.connect(
        host=os.getenv("DB_HOST", "localhost"),
        port=int(os.getenv("DB_PORT", 3306)),
        user=os.getenv("DB_USER", "etl_user"),
        password=os.getenv("DB_PASSWORD", ""),
        database=os.getenv("DB_NAME", "engagement_dw")
    )

    cursor = conn.cursor()

    # Get events with properties containing hs_url but no page_url yet
    cursor.execute("""
        SELECT event_id, properties
        FROM engagement_events
        WHERE page_url IS NULL
          AND properties IS NOT NULL
          AND JSON_EXTRACT(properties, '$.hs_url') IS NOT NULL
    """)

    rows = cursor.fetchall()
    print(f"Found {len(rows)} events to backfill")

    if dry_run:
        # Show sample
        for event_id, properties_str in rows[:5]:
            props = json.loads(properties_str) if isinstance(properties_str, str) else properties_str
            print(f"\nEvent {event_id}:")
            print(f"  hs_url: {props.get('hs_url', '')[:80]}...")
            print(f"  hs_utm_source: {props.get('hs_utm_source')}")
            print(f"  hs_utm_campaign: {props.get('hs_utm_campaign')}")
        print(f"\nDRY RUN - Would update {len(rows)} events")
        return

    updated = 0
    with_utm = 0

    for event_id, properties_str in rows:
        try:
            props = json.loads(properties_str) if isinstance(properties_str, str) else properties_str

            # Use pre-parsed UTM values from HubSpot
            page_url = props.get("hs_url")
            utm_source = props.get("hs_utm_source")
            utm_medium = props.get("hs_utm_medium")
            utm_campaign = props.get("hs_utm_campaign")
            utm_content = props.get("hs_utm_content")
            utm_term = props.get("hs_utm_term")

            cursor.execute("""
                UPDATE engagement_events
                SET page_url = ?, utm_source = ?, utm_medium = ?,
                    utm_campaign = ?, utm_content = ?, utm_term = ?
                WHERE event_id = ?
            """, (
                page_url,
                utm_source,
                utm_medium,
                utm_campaign,
                utm_content,
                utm_term,
                event_id
            ))
            updated += 1

            if utm_source:
                with_utm += 1

            if updated % 5000 == 0:
                conn.commit()
                print(f"Updated {updated} events...")

        except Exception as e:
            print(f"Error processing event {event_id}: {e}")

    conn.commit()
    print(f"\nBackfill complete:")
    print(f"  Total updated: {updated}")
    print(f"  With UTM params: {with_utm}")

    # Check results
    cursor.execute("""
        SELECT
            COUNT(*) as total,
            SUM(CASE WHEN utm_source IS NOT NULL THEN 1 ELSE 0 END) as with_utm
        FROM engagement_events
        WHERE event_type = 'page_view'
    """)
    row = cursor.fetchone()
    print(f"\nPage views summary: {row[1]} with UTM / {row[0]} total")

    cursor.close()
    conn.close()


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description="Backfill UTM parameters")
    parser.add_argument("--dry-run", action="store_true", help="Preview without updating")
    args = parser.parse_args()

    run_backfill(dry_run=args.dry_run)
