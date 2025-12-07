#!/usr/bin/env python3
"""
HubSpot Users Backfill Script
deals 테이블에 참조된 owner_id 중 hubspot_users에 없는 사용자를 동기화합니다.

Features:
    - deals.hubspot_owner_id에서 unique owner ID 추출
    - hubspot_users 테이블에 이미 있는 ID 제외
    - 없는 사용자만 HubSpot API에서 조회 → 저장

Usage:
    python -m src.engagement_etl.backfill_hubspot_users [--dry-run]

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
from src.engagement_etl.hubspot_owners import HubSpotOwnersClient

logging.basicConfig(
    level=logging.INFO,
    format="%(asctime)s - %(name)s - %(levelname)s - %(message)s",
)
logger = logging.getLogger(__name__)


def run_hubspot_users_backfill(dry_run: bool = False) -> dict:
    """
    Run HubSpot users backfill.

    Args:
        dry_run: If True, don't save to database

    Returns:
        Dictionary with backfill results
    """
    start_time = datetime.now()
    logger.info(f"Starting HubSpot users backfill - {'DRY RUN' if dry_run else 'LIVE'} mode")

    load_dotenv()

    results = {
        "start_time": start_time.isoformat(),
        "owner_ids_in_deals": 0,
        "already_synced": 0,
        "users_to_sync": 0,
        "users_synced": 0,
        "errors": [],
    }

    db_loader = None

    try:
        db_loader = EngagementDBLoader()
        owners_client = HubSpotOwnersClient()

        # Get owner IDs from deals
        logger.info("Extracting owner IDs from deals...")
        owner_ids = db_loader.get_owner_ids_from_deals()
        results["owner_ids_in_deals"] = len(owner_ids)
        logger.info(f"Found {len(owner_ids)} unique owner IDs in deals")

        if not owner_ids:
            logger.info("No owner IDs found in deals")
            return results

        # Get existing users
        existing_ids = db_loader.get_existing_hubspot_user_ids(list(owner_ids))
        results["already_synced"] = len(existing_ids)
        logger.info(f"Already synced: {len(existing_ids)} users")

        # Find missing users
        missing_ids = owner_ids - existing_ids
        results["users_to_sync"] = len(missing_ids)
        logger.info(f"Users to sync: {len(missing_ids)}")

        if not missing_ids:
            logger.info("All users already synced")
            return results

        if dry_run:
            logger.info(f"[DRY RUN] Would sync {len(missing_ids)} users")
            for i, oid in enumerate(list(missing_ids)[:10]):
                logger.info(f"  - Owner ID: {oid}")
            if len(missing_ids) > 10:
                logger.info(f"  ... and {len(missing_ids) - 10} more")
            return results

        # Fetch and sync users
        logger.info(f"Fetching {len(missing_ids)} user details from HubSpot...")
        user_details = owners_client.fetch_owners_by_ids(list(missing_ids))

        if user_details:
            success, errors = db_loader.upsert_hubspot_users_batch(user_details)
            results["users_synced"] = success
            logger.info(f"Synced {success} users")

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
        description="Backfill HubSpot users from deals.hubspot_owner_id"
    )
    parser.add_argument(
        "--dry-run",
        action="store_true",
        help="Show what would be synced without making changes"
    )

    args = parser.parse_args()

    try:
        results = run_hubspot_users_backfill(dry_run=args.dry_run)
        logger.info(f"Results: {results}")
    except Exception as e:
        logger.error(f"Failed: {e}")
        sys.exit(1)


if __name__ == "__main__":
    main()
