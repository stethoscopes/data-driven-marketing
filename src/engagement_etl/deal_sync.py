#!/usr/bin/env python3
"""
HubSpot Deals 동기화 스크립트

HubSpot CRM에서 Deal 데이터를 조회하여 MariaDB에 저장합니다.

Usage:
    python -m src.engagement_etl.deal_sync [--dry-run] [--incremental]

Options:
    --dry-run       데이터 조회만 하고 DB 저장하지 않음
    --incremental   마지막 동기화 이후 변경분만 동기화
"""

import os
import sys
import logging
import argparse
from datetime import datetime, timedelta
from pathlib import Path

# Add project root to path
project_root = Path(__file__).parent.parent.parent
sys.path.insert(0, str(project_root))

from dotenv import load_dotenv

from src.engagement_etl.hubspot_deals import HubSpotDealsClient
from src.engagement_etl.db_loader import EngagementDBLoader

logging.basicConfig(
    level=logging.INFO,
    format="%(asctime)s - %(name)s - %(levelname)s - %(message)s",
)
logger = logging.getLogger(__name__)


def run_deals_sync(dry_run: bool = False, incremental: bool = False) -> dict:
    """
    Deals 동기화 실행

    Args:
        dry_run: True면 DB 저장하지 않음
        incremental: True면 마지막 동기화 이후 변경분만

    Returns:
        동기화 결과 딕셔너리
    """
    start_time = datetime.now()
    logger.info(f"Starting deals sync - {'DRY RUN' if dry_run else 'LIVE'} mode, "
               f"{'incremental' if incremental else 'full'} sync")

    load_dotenv()

    results = {
        "start_time": start_time.isoformat(),
        "mode": "dry_run" if dry_run else "live",
        "sync_type": "incremental" if incremental else "full",
        "deals_fetched": 0,
        "deals_inserted": 0,
        "deals_errors": 0,
        "contacts_linked": 0,
        "errors": [],
    }

    db_loader = None

    try:
        # Initialize clients
        deals_client = HubSpotDealsClient()

        if not dry_run:
            db_loader = EngagementDBLoader()

        # Determine sync window
        updated_after = None
        if incremental and db_loader:
            last_sync = db_loader.get_last_sync_time("deal_sync")
            if last_sync:
                updated_after = last_sync - timedelta(seconds=1)
                logger.info(f"Incremental sync from: {updated_after}")
            else:
                logger.info("No previous sync found, doing full sync")

        # Fetch deals from HubSpot
        # dry-run 모드에서는 100건만 조회
        fetch_limit = 100 if dry_run else None
        deals = deals_client.fetch_all_deals(updated_after=updated_after, limit=fetch_limit)
        results["deals_fetched"] = len(deals)

        if dry_run:
            # Show sample
            logger.info(f"DRY RUN - Would insert {len(deals)} deals")
            for deal in deals[:5]:
                logger.info(f"  Deal: {deal['deal_name']} | "
                           f"Stage: {deal['deal_stage']} | "
                           f"Amount: {deal['amount']} | "
                           f"Contacts: {len(deal.get('contact_ids', []))}")
            return results

        # Save to database
        if deals:
            success, errors, contacts = db_loader.upsert_deals_batch(deals)
            results["deals_inserted"] = success
            results["deals_errors"] = errors
            results["contacts_linked"] = contacts

        # Log ETL run
        db_loader.log_etl_run(
            job_name="deal_sync",
            status="SUCCESS",
            records_processed=results["deals_inserted"],
            start_time=start_time,
            end_time=datetime.now(),
        )

        logger.info(f"Deals sync completed: {results['deals_inserted']} deals, "
                   f"{results['contacts_linked']} contact links")

    except Exception as e:
        logger.error(f"Deals sync failed: {e}", exc_info=True)
        results["errors"].append(str(e))

        if db_loader:
            db_loader.log_etl_run(
                job_name="deal_sync",
                status="FAILED",
                records_processed=0,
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
        description="Sync HubSpot deals to MariaDB"
    )
    parser.add_argument(
        "--dry-run",
        action="store_true",
        help="Fetch data but don't save to database"
    )
    parser.add_argument(
        "--incremental",
        action="store_true",
        help="Only sync deals updated since last sync"
    )

    args = parser.parse_args()

    try:
        results = run_deals_sync(
            dry_run=args.dry_run,
            incremental=args.incremental
        )
        logger.info(f"Results: {results}")

        if results["deals_errors"] > 0:
            sys.exit(1)

    except Exception as e:
        logger.error(f"Failed: {e}")
        sys.exit(1)


if __name__ == "__main__":
    main()
