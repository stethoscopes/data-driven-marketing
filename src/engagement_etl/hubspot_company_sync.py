#!/usr/bin/env python3
"""
HubSpot Companies 동기화 스크립트

HubSpot에서 Company 데이터를 조회하여 MariaDB에 저장합니다.
증분 동기화(updated_after)를 지원합니다.

Usage:
    python -m src.engagement_etl.hubspot_company_sync [--dry-run] [--full-sync] [--limit N]

Options:
    --dry-run    데이터 조회만 하고 DB 저장하지 않음
    --full-sync  전체 동기화 (증분이 아닌)
    --limit N    최대 N개만 조회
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

from src.engagement_etl.hubspot_companies import HubSpotCompaniesClient
from src.engagement_etl.db_loader import EngagementDBLoader

logging.basicConfig(
    level=logging.INFO,
    format="%(asctime)s - %(name)s - %(levelname)s - %(message)s",
)
logger = logging.getLogger(__name__)


def run_hubspot_company_sync(
    dry_run: bool = False,
    full_sync: bool = False,
    limit: int = None
) -> dict:
    """
    HubSpot Companies 동기화 실행

    Args:
        dry_run: True면 DB 저장하지 않음
        full_sync: True면 전체 동기화 (증분이 아닌)
        limit: 최대 조회 건수

    Returns:
        동기화 결과 딕셔너리
    """
    start_time = datetime.now()
    logger.info(f"Starting HubSpot companies sync - {'DRY RUN' if dry_run else 'LIVE'} mode")

    load_dotenv()

    results = {
        "start_time": start_time.isoformat(),
        "mode": "dry_run" if dry_run else "live",
        "full_sync": full_sync,
        "companies_fetched": 0,
        "companies_inserted": 0,
        "companies_errors": 0,
        "errors": [],
    }

    db_loader = None

    try:
        # Initialize clients
        companies_client = HubSpotCompaniesClient()

        if not dry_run:
            db_loader = EngagementDBLoader()

        # Determine if incremental sync
        updated_after = None
        if not full_sync and db_loader:
            last_sync = db_loader.get_last_sync_time("hubspot_company_sync")
            if last_sync:
                updated_after = last_sync
                logger.info(f"Incremental sync from {updated_after}")
            else:
                logger.info("No previous sync found, running full sync")

        # Fetch companies from HubSpot
        companies = companies_client.fetch_all_companies(
            updated_after=updated_after,
            limit=limit
        )
        results["companies_fetched"] = len(companies)

        if dry_run:
            # Show sample
            logger.info(f"DRY RUN - Would insert {len(companies)} companies")
            for c in companies[:10]:
                logger.info(f"  {c.get('company_id')} | {c.get('name')} | "
                           f"{c.get('domain')} | {c.get('lifecyclestage')}")
            if len(companies) > 10:
                logger.info(f"  ... and {len(companies) - 10} more")
            return results

        # Insert to database
        if companies:
            success, errors = db_loader.upsert_companies_batch(companies)
            results["companies_inserted"] = success
            results["companies_errors"] = errors

        # Log ETL run
        db_loader.log_etl_run(
            job_name="hubspot_company_sync",
            status="SUCCESS",
            records_processed=results["companies_inserted"],
            start_time=start_time,
            end_time=datetime.now(),
        )

        logger.info(f"Sync completed: {results['companies_inserted']} companies synced")

    except Exception as e:
        logger.error(f"Sync failed: {e}", exc_info=True)
        results["errors"].append(str(e))

        if db_loader:
            db_loader.log_etl_run(
                job_name="hubspot_company_sync",
                status="FAILED",
                records_processed=results.get("companies_inserted", 0),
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
        description="Sync HubSpot companies to database"
    )
    parser.add_argument(
        "--dry-run",
        action="store_true",
        help="Fetch data but don't save to database"
    )
    parser.add_argument(
        "--full-sync",
        action="store_true",
        help="Run full sync instead of incremental"
    )
    parser.add_argument(
        "--limit",
        type=int,
        default=None,
        help="Maximum number of companies to fetch"
    )

    args = parser.parse_args()

    try:
        results = run_hubspot_company_sync(
            dry_run=args.dry_run,
            full_sync=args.full_sync,
            limit=args.limit
        )
        logger.info(f"Results: {results}")
    except Exception as e:
        logger.error(f"Failed: {e}")
        sys.exit(1)


if __name__ == "__main__":
    main()
