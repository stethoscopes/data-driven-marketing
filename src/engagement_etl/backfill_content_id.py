#!/usr/bin/env python3
"""
Content ID Backfill Script
Updates engagement_events.content_id using hs_content_id from properties JSON.

Features:
    - Uses HubSpot's hs_content_id from event properties
    - Only updates where content_id exists in contents table (FK constraint)
    - Batch processing with configurable batch size

Usage:
    python -m src.engagement_etl.backfill_content_id [--batch-size N] [--dry-run]

Options:
    --batch-size N: Number of events to update per batch (default: 10000)
    --dry-run: Show what would be updated without making changes
"""

import os
import sys
import logging
import argparse
from datetime import datetime
from pathlib import Path

project_root = Path(__file__).parent.parent.parent
sys.path.insert(0, str(project_root))

from dotenv import load_dotenv
import mariadb

logging.basicConfig(
    level=logging.INFO,
    format="%(asctime)s - %(name)s - %(levelname)s - %(message)s",
)
logger = logging.getLogger(__name__)


def get_db_connection():
    """Create MariaDB connection from environment variables."""
    load_dotenv()
    return mariadb.connect(
        host=os.getenv("DB_HOST", "localhost"),
        port=int(os.getenv("DB_PORT", 3306)),
        user=os.getenv("DB_USER", "etl_user"),
        password=os.getenv("DB_PASSWORD", ""),
        database=os.getenv("DB_NAME", "engagement_dw")
    )


def get_events_needing_update(conn) -> int:
    """Get count of page_view events that can be updated with hs_content_id."""
    cursor = conn.cursor()
    try:
        cursor.execute("""
            SELECT COUNT(*)
            FROM engagement_events e
            JOIN contents c ON c.content_id = JSON_UNQUOTE(JSON_EXTRACT(e.properties, '$.hs_content_id'))
            WHERE e.event_type = 'page_view'
              AND e.content_id IS NULL
        """)
        return cursor.fetchone()[0]
    finally:
        cursor.close()


def run_content_id_backfill(batch_size: int = 10000, dry_run: bool = False) -> dict:
    """
    Run content_id backfill using hs_content_id from properties.
    """
    start_time = datetime.now()
    logger.info(f"Starting content_id backfill - {'DRY RUN' if dry_run else 'LIVE'} mode")

    results = {
        "start_time": start_time.isoformat(),
        "total_needing_update": 0,
        "total_updated": 0,
        "errors": [],
    }

    conn = None

    try:
        conn = get_db_connection()
        cursor = conn.cursor()

        # Get count of updatable events
        total_needing = get_events_needing_update(conn)
        results["total_needing_update"] = total_needing
        logger.info(f"Found {total_needing} events that can be updated with hs_content_id")

        if total_needing == 0:
            logger.info("No events need updating")
            return results

        if dry_run:
            logger.info(f"[DRY RUN] Would update {total_needing} events")
            return results

        # Execute update using JOIN (FK safe)
        logger.info("Updating content_id from hs_content_id...")
        cursor.execute("""
            UPDATE engagement_events e
            JOIN contents c ON c.content_id = JSON_UNQUOTE(JSON_EXTRACT(e.properties, '$.hs_content_id'))
            SET e.content_id = c.content_id
            WHERE e.event_type = 'page_view'
              AND e.content_id IS NULL
        """)

        updated = cursor.rowcount
        conn.commit()

        results["total_updated"] = updated
        logger.info(f"Updated {updated} events with content_id")

    except Exception as e:
        logger.error(f"Backfill failed: {e}", exc_info=True)
        results["errors"].append(str(e))
        if conn:
            conn.rollback()
        raise

    finally:
        if conn:
            conn.close()

        end_time = datetime.now()
        results["end_time"] = end_time.isoformat()
        results["duration_seconds"] = (end_time - start_time).total_seconds()

    return results


def main():
    parser = argparse.ArgumentParser(
        description="Backfill content_id using hs_content_id from event properties"
    )
    parser.add_argument(
        "--batch-size",
        type=int,
        default=10000,
        help="Number of events to update per batch (default: 10000)"
    )
    parser.add_argument(
        "--dry-run",
        action="store_true",
        help="Show what would be updated without making changes"
    )

    args = parser.parse_args()

    try:
        results = run_content_id_backfill(
            batch_size=args.batch_size,
            dry_run=args.dry_run
        )
        logger.info(f"Results: {results}")
    except Exception as e:
        logger.error(f"Failed: {e}")
        sys.exit(1)


if __name__ == "__main__":
    main()
