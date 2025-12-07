#!/usr/bin/env python3
"""
HubSpot Users (Owners) 동기화 스크립트

HubSpot에서 모든 Owner 데이터를 조회하여 MariaDB에 저장합니다.

Usage:
    python -m src.engagement_etl.hubspot_user_sync [--dry-run] [--include-archived]

Options:
    --dry-run           데이터 조회만 하고 DB 저장하지 않음
    --include-archived  비활성화된 사용자도 포함
"""

import os
import sys
import logging
import argparse
from datetime import datetime
from pathlib import Path

# Add project root to path
project_root = Path(__file__).parent.parent.parent
sys.path.insert(0, str(project_root))

from dotenv import load_dotenv

from src.engagement_etl.hubspot_owners import HubSpotOwnersClient
from src.engagement_etl.db_loader import EngagementDBLoader

logging.basicConfig(
    level=logging.INFO,
    format="%(asctime)s - %(name)s - %(levelname)s - %(message)s",
)
logger = logging.getLogger(__name__)


def run_hubspot_user_sync(dry_run: bool = False, include_archived: bool = False) -> dict:
    """
    HubSpot Users 동기화 실행

    Args:
        dry_run: True면 DB 저장하지 않음
        include_archived: True면 비활성화된 사용자도 포함

    Returns:
        동기화 결과 딕셔너리
    """
    start_time = datetime.now()
    logger.info(f"Starting HubSpot users sync - {'DRY RUN' if dry_run else 'LIVE'} mode")

    load_dotenv()

    results = {
        "start_time": start_time.isoformat(),
        "mode": "dry_run" if dry_run else "live",
        "include_archived": include_archived,
        "users_fetched": 0,
        "users_inserted": 0,
        "users_errors": 0,
        "errors": [],
    }

    db_loader = None

    try:
        # Initialize clients
        owners_client = HubSpotOwnersClient()

        if not dry_run:
            db_loader = EngagementDBLoader()

        # Fetch owners from HubSpot
        users = owners_client.fetch_all_owners(include_archived=include_archived)
        results["users_fetched"] = len(users)

        if dry_run:
            # Show sample
            logger.info(f"DRY RUN - Would insert {len(users)} users")
            for user in users[:10]:
                teams = user.get("teams") or []
                team_names = [t.get("name", "") for t in teams]
                logger.info(f"  {user.get('firstname')} {user.get('lastname')} | "
                           f"{user.get('email')} | "
                           f"Teams: {', '.join(team_names) if team_names else '-'}")
            if len(users) > 10:
                logger.info(f"  ... and {len(users) - 10} more")
            return results

        # Insert to database
        if users:
            success, errors = db_loader.upsert_hubspot_users_batch(users)
            results["users_inserted"] = success
            results["users_errors"] = errors

        # Log ETL run
        db_loader.log_etl_run(
            job_name="hubspot_user_sync",
            status="SUCCESS",
            records_processed=results["users_inserted"],
            start_time=start_time,
            end_time=datetime.now(),
        )

        logger.info(f"Sync completed: {results['users_inserted']} users synced")

    except Exception as e:
        logger.error(f"Sync failed: {e}", exc_info=True)
        results["errors"].append(str(e))

        if db_loader:
            db_loader.log_etl_run(
                job_name="hubspot_user_sync",
                status="FAILED",
                records_processed=results.get("users_inserted", 0),
                start_time=start_time,
                end_time=datetime.now(),
                error_message=str(e),
            )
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
        description="Sync HubSpot owners (users) to database"
    )
    parser.add_argument(
        "--dry-run",
        action="store_true",
        help="Fetch data but don't save to database"
    )
    parser.add_argument(
        "--include-archived",
        action="store_true",
        help="Include archived (inactive) users"
    )

    args = parser.parse_args()

    try:
        results = run_hubspot_user_sync(
            dry_run=args.dry_run,
            include_archived=args.include_archived
        )
        logger.info(f"Results: {results}")
    except Exception as e:
        logger.error(f"Failed: {e}")
        sys.exit(1)


if __name__ == "__main__":
    main()
