#!/usr/bin/env python3
"""
HubSpot Sales Activities Backfill Script

전체 히스토리 데이터를 동기화합니다.
sales_activities_sync.py의 full sync를 실행합니다.

Usage:
    python -m src.engagement_etl.backfill_sales_activities [options]

Options:
    --dry-run           데이터 조회만 하고 DB 저장하지 않음
    --types TYPE,...    동기화할 유형 (calls,meetings,notes,emails)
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

from src.engagement_etl.sales_activities_sync import run_sales_activities_sync, ACTIVITY_TYPES

logging.basicConfig(
    level=logging.INFO,
    format="%(asctime)s - %(name)s - %(levelname)s - %(message)s",
)
logger = logging.getLogger(__name__)


def main():
    parser = argparse.ArgumentParser(
        description="Backfill HubSpot sales activities (full sync)"
    )
    parser.add_argument(
        "--dry-run",
        action="store_true",
        help="Fetch data but don't save to database"
    )
    parser.add_argument(
        "--types",
        type=str,
        default=None,
        help="Comma-separated list of types to sync (calls,meetings,notes,emails)"
    )

    args = parser.parse_args()

    # Parse types
    types = None
    if args.types:
        types = [t.strip() for t in args.types.split(",")]
        invalid = [t for t in types if t not in ACTIVITY_TYPES]
        if invalid:
            logger.error(f"Invalid types: {invalid}. Valid: {ACTIVITY_TYPES}")
            sys.exit(1)

    logger.info("=" * 60)
    logger.info("Sales Activities Backfill - Full History Sync")
    logger.info("=" * 60)

    try:
        results = run_sales_activities_sync(
            dry_run=args.dry_run,
            incremental=False,  # Always full sync for backfill
            types=types,
            limit=None,  # No limit for backfill
        )

        # Print summary
        print("\n" + "=" * 60)
        print("Backfill Summary")
        print("=" * 60)
        for t in ACTIVITY_TYPES:
            if t in (types or ACTIVITY_TYPES):
                r = results[t]
                print(f"{t.capitalize():10} | Fetched: {r['fetched']:6} | Synced: {r['synced']:6} | Errors: {r['errors']}")
        print("-" * 60)
        print(f"Duration: {results['duration_seconds']:.1f} seconds")
        print("=" * 60)

    except Exception as e:
        logger.error(f"Backfill failed: {e}")
        sys.exit(1)


if __name__ == "__main__":
    main()
