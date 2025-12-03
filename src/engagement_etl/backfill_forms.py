#!/usr/bin/env python3
"""
Forms Backfill Script
Syncs form metadata for forms referenced in engagement_events.

Features:
    - Extracts unique form_ids from engagement_events (form_submit events)
    - Skips forms already in forms table
    - Fetches form details from HubSpot API

Usage:
    python -m src.engagement_etl.backfill_forms [--dry-run]

Options:
    --dry-run: Show what would be synced without making changes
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

from src.engagement_etl.db_loader import EngagementDBLoader
from src.engagement_etl.hubspot_events import HubSpotEventsClient

logging.basicConfig(
    level=logging.INFO,
    format="%(asctime)s - %(name)s - %(levelname)s - %(message)s",
)
logger = logging.getLogger(__name__)


def get_form_ids_from_events(db_loader: EngagementDBLoader) -> set[str]:
    """
    Extract unique form_ids from engagement_events.

    Returns:
        Set of form IDs found in form_submit events
    """
    cursor = db_loader.conn.cursor()
    try:
        cursor.execute("""
            SELECT DISTINCT form_id
            FROM engagement_events
            WHERE event_type = 'form_submit'
              AND form_id IS NOT NULL
              AND form_id != ''
        """)
        results = cursor.fetchall()

        form_ids = set()
        for row in results:
            if row[0]:
                form_ids.add(row[0])

        return form_ids
    finally:
        cursor.close()


def run_forms_backfill(dry_run: bool = False) -> dict:
    """
    Run forms backfill.

    Args:
        dry_run: If True, don't save to database

    Returns:
        Dictionary with backfill results
    """
    start_time = datetime.now()
    logger.info(f"Starting forms backfill - {'DRY RUN' if dry_run else 'LIVE'} mode")

    load_dotenv()
    api_key = os.getenv("HUBSPOT_API_KEY")

    results = {
        "start_time": start_time.isoformat(),
        "form_ids_in_events": 0,
        "already_synced": 0,
        "forms_to_sync": 0,
        "forms_synced": 0,
        "errors": [],
    }

    db_loader = None

    try:
        db_loader = EngagementDBLoader()
        events_client = HubSpotEventsClient(api_key)

        # Get form IDs from events
        logger.info("Extracting form IDs from engagement_events...")
        form_ids = get_form_ids_from_events(db_loader)
        results["form_ids_in_events"] = len(form_ids)
        logger.info(f"Found {len(form_ids)} unique form IDs in events")

        if not form_ids:
            logger.info("No form IDs found in events")
            return results

        # Get existing forms
        existing_ids = db_loader.get_existing_form_ids(list(form_ids))
        results["already_synced"] = len(existing_ids)
        logger.info(f"Already synced: {len(existing_ids)} forms")

        # Find missing forms
        missing_ids = form_ids - existing_ids
        results["forms_to_sync"] = len(missing_ids)
        logger.info(f"Forms to sync: {len(missing_ids)}")

        if not missing_ids:
            logger.info("All forms already synced")
            return results

        if dry_run:
            logger.info(f"[DRY RUN] Would sync {len(missing_ids)} forms")
            for i, fid in enumerate(list(missing_ids)[:10]):
                logger.info(f"  - Form ID: {fid}")
            if len(missing_ids) > 10:
                logger.info(f"  ... and {len(missing_ids) - 10} more")
            return results

        # Fetch and sync forms
        logger.info(f"Fetching {len(missing_ids)} form details from HubSpot...")
        form_details = events_client.get_multiple_form_details(list(missing_ids))

        if form_details:
            success, errors = db_loader.upsert_forms_batch(form_details)
            results["forms_synced"] = success
            logger.info(f"Synced {success} forms")

    except Exception as e:
        logger.error(f"Backfill failed: {e}", exc_info=True)
        results["errors"].append(str(e))
        raise

    finally:
        if db_loader:
            db_loader.close()

        end_time = datetime.now()
        results["end_time"] = end_time.isoformat()
        results["duration_seconds"] = (end_time - start_time).total_seconds()

    return results


def main():
    parser = argparse.ArgumentParser(
        description="Backfill form metadata from HubSpot"
    )
    parser.add_argument(
        "--dry-run",
        action="store_true",
        help="Show what would be synced without making changes"
    )

    args = parser.parse_args()

    try:
        results = run_forms_backfill(dry_run=args.dry_run)
        logger.info(f"Results: {results}")
    except Exception as e:
        logger.error(f"Failed: {e}")
        sys.exit(1)


if __name__ == "__main__":
    main()
