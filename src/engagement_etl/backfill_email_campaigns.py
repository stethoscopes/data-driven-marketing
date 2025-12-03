#!/usr/bin/env python3
"""
Email Campaigns Backfill Script
Syncs email campaign metadata for campaigns referenced in engagement_events.

Features:
    - Extracts unique email_campaign_ids from engagement_events
    - Skips campaigns already in email_campaigns table
    - Fetches campaign details from HubSpot API

Usage:
    python -m src.engagement_etl.backfill_email_campaigns [--dry-run]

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
from src.engagement_etl.hubspot_email import HubSpotEmailClient

logging.basicConfig(
    level=logging.INFO,
    format="%(asctime)s - %(name)s - %(levelname)s - %(message)s",
)
logger = logging.getLogger(__name__)


def get_campaign_ids_from_events(db_loader: EngagementDBLoader) -> set[int]:
    """
    Extract unique email_campaign_ids from engagement_events.

    Returns:
        Set of campaign IDs found in email events
    """
    cursor = db_loader.conn.cursor()
    try:
        cursor.execute("""
            SELECT DISTINCT JSON_UNQUOTE(JSON_EXTRACT(properties, '$.email_campaign_id'))
            FROM engagement_events
            WHERE event_type IN ('email_open', 'email_click')
              AND JSON_EXTRACT(properties, '$.email_campaign_id') IS NOT NULL
        """)
        results = cursor.fetchall()

        campaign_ids = set()
        for row in results:
            if row[0] and row[0] != 'null':
                try:
                    campaign_ids.add(int(row[0]))
                except (ValueError, TypeError):
                    pass

        return campaign_ids
    finally:
        cursor.close()


def run_email_campaigns_backfill(dry_run: bool = False) -> dict:
    """
    Run email campaigns backfill.

    Args:
        dry_run: If True, don't save to database

    Returns:
        Dictionary with backfill results
    """
    start_time = datetime.now()
    logger.info(f"Starting email campaigns backfill - {'DRY RUN' if dry_run else 'LIVE'} mode")

    load_dotenv()
    api_key = os.getenv("HUBSPOT_API_KEY")

    results = {
        "start_time": start_time.isoformat(),
        "campaign_ids_in_events": 0,
        "already_synced": 0,
        "campaigns_to_sync": 0,
        "campaigns_synced": 0,
        "errors": [],
    }

    db_loader = None

    try:
        db_loader = EngagementDBLoader()
        email_client = HubSpotEmailClient(api_key)

        # Get campaign IDs from events
        logger.info("Extracting campaign IDs from engagement_events...")
        campaign_ids = get_campaign_ids_from_events(db_loader)
        results["campaign_ids_in_events"] = len(campaign_ids)
        logger.info(f"Found {len(campaign_ids)} unique campaign IDs in events")

        if not campaign_ids:
            logger.info("No campaign IDs found in events")
            return results

        # Get existing campaigns
        existing_ids = db_loader.get_existing_campaign_ids(list(campaign_ids))
        results["already_synced"] = len(existing_ids)
        logger.info(f"Already synced: {len(existing_ids)} campaigns")

        # Find missing campaigns
        missing_ids = campaign_ids - existing_ids
        results["campaigns_to_sync"] = len(missing_ids)
        logger.info(f"Campaigns to sync: {len(missing_ids)}")

        if not missing_ids:
            logger.info("All campaigns already synced")
            return results

        if dry_run:
            logger.info(f"[DRY RUN] Would sync {len(missing_ids)} campaigns")
            for i, cid in enumerate(list(missing_ids)[:10]):
                logger.info(f"  - Campaign ID: {cid}")
            if len(missing_ids) > 10:
                logger.info(f"  ... and {len(missing_ids) - 10} more")
            return results

        # Fetch and sync campaigns
        logger.info(f"Fetching {len(missing_ids)} campaign details from HubSpot...")
        campaign_details = email_client.get_multiple_campaign_details(list(missing_ids))

        if campaign_details:
            success, errors = db_loader.upsert_email_campaigns_batch(campaign_details)
            results["campaigns_synced"] = success
            logger.info(f"Synced {success} campaigns")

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
        description="Backfill email campaign metadata from HubSpot"
    )
    parser.add_argument(
        "--dry-run",
        action="store_true",
        help="Show what would be synced without making changes"
    )

    args = parser.parse_args()

    try:
        results = run_email_campaigns_backfill(dry_run=args.dry_run)
        logger.info(f"Results: {results}")
    except Exception as e:
        logger.error(f"Failed: {e}")
        sys.exit(1)


if __name__ == "__main__":
    main()
