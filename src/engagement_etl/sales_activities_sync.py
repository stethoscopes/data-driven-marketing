#!/usr/bin/env python3
"""
HubSpot Sales Activities (Engagements) 동기화 스크립트

Call, Meeting, Note, Email 데이터를 HubSpot에서 조회하여 MariaDB에 저장합니다.

Usage:
    python -m src.engagement_etl.sales_activities_sync [options]

Options:
    --dry-run           데이터 조회만 하고 DB 저장하지 않음
    --incremental       마지막 동기화 이후 데이터만 조회
    --types TYPE,...    동기화할 유형 (calls,meetings,notes,emails)
    --limit N           최대 조회 건수 (테스트용)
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

from src.engagement_etl.hubspot_engagements import HubSpotEngagementsClient
from src.engagement_etl.db_loader import EngagementDBLoader
from src.engagement_etl.error_logger import ETLErrorLogger

logging.basicConfig(
    level=logging.INFO,
    format="%(asctime)s - %(name)s - %(levelname)s - %(message)s",
)
logger = logging.getLogger(__name__)


ACTIVITY_TYPES = ["calls", "meetings", "notes", "emails"]


def run_sales_activities_sync(
    dry_run: bool = False,
    incremental: bool = False,
    types: list[str] = None,
    limit: int = None
) -> dict:
    """
    Sales Activities 동기화 실행

    Args:
        dry_run: True면 DB 저장하지 않음
        incremental: True면 마지막 동기화 이후 데이터만 조회
        types: 동기화할 유형 리스트 (기본: 전체)
        limit: 최대 조회 건수

    Returns:
        동기화 결과 딕셔너리
    """
    start_time = datetime.now()
    mode = "DRY RUN" if dry_run else "LIVE"
    sync_mode = "INCREMENTAL" if incremental else "FULL"
    logger.info(f"Starting sales activities sync - {mode} mode, {sync_mode} sync")

    load_dotenv()

    # Default to all types
    if not types:
        types = ACTIVITY_TYPES

    results = {
        "start_time": start_time.isoformat(),
        "mode": "dry_run" if dry_run else "live",
        "sync_mode": "incremental" if incremental else "full",
        "types": types,
        "calls": {"fetched": 0, "synced": 0, "errors": 0},
        "meetings": {"fetched": 0, "synced": 0, "errors": 0},
        "notes": {"fetched": 0, "synced": 0, "errors": 0},
        "emails": {"fetched": 0, "synced": 0, "errors": 0},
        "errors": [],
        "error_log_file": None,
    }

    db_loader = None
    error_logger = None
    updated_after = None

    try:
        # Initialize clients
        engagements_client = HubSpotEngagementsClient()

        if not dry_run:
            db_loader = EngagementDBLoader()
            error_logger = ETLErrorLogger("sales_activities_sync")

            if incremental:
                updated_after = db_loader.get_last_sync_time("sales_activities_sync")
                if updated_after:
                    logger.info(f"Incremental sync from: {updated_after}")
                else:
                    logger.info("No previous sync found, doing full sync")

        # Sync each type
        if "calls" in types:
            logger.info("=== Syncing Calls ===")
            calls = engagements_client.fetch_all_calls(updated_after, limit)
            results["calls"]["fetched"] = len(calls)

            if dry_run:
                logger.info(f"[DRY RUN] Would sync {len(calls)} calls")
                _log_sample(calls, "call")
            elif calls:
                success, errors = db_loader.upsert_sales_calls_batch(calls, error_logger)
                results["calls"]["synced"] = success
                results["calls"]["errors"] = errors

        if "meetings" in types:
            logger.info("=== Syncing Meetings ===")
            meetings = engagements_client.fetch_all_meetings(updated_after, limit)
            results["meetings"]["fetched"] = len(meetings)

            if dry_run:
                logger.info(f"[DRY RUN] Would sync {len(meetings)} meetings")
                _log_sample(meetings, "meeting")
            elif meetings:
                success, errors = db_loader.upsert_sales_meetings_batch(meetings, error_logger)
                results["meetings"]["synced"] = success
                results["meetings"]["errors"] = errors

        if "notes" in types:
            logger.info("=== Syncing Notes ===")
            notes = engagements_client.fetch_all_notes(updated_after, limit)
            results["notes"]["fetched"] = len(notes)

            if dry_run:
                logger.info(f"[DRY RUN] Would sync {len(notes)} notes")
                _log_sample(notes, "note")
            elif notes:
                success, errors = db_loader.upsert_sales_notes_batch(notes, error_logger)
                results["notes"]["synced"] = success
                results["notes"]["errors"] = errors

        if "emails" in types:
            logger.info("=== Syncing Emails ===")
            emails = engagements_client.fetch_all_emails(updated_after, limit)
            results["emails"]["fetched"] = len(emails)

            if dry_run:
                logger.info(f"[DRY RUN] Would sync {len(emails)} emails")
                _log_sample(emails, "email")
            elif emails:
                success, errors = db_loader.upsert_sales_emails_batch(emails, error_logger)
                results["emails"]["synced"] = success
                results["emails"]["errors"] = errors

        # Log ETL run
        if not dry_run and db_loader:
            total_synced = sum(
                results[t]["synced"] for t in ACTIVITY_TYPES if t in types
            )
            db_loader.log_etl_run(
                job_name="sales_activities_sync",
                status="SUCCESS",
                records_processed=total_synced,
                start_time=start_time,
                end_time=datetime.now(),
            )

        logger.info("Sync completed successfully")

    except Exception as e:
        logger.error(f"Sync failed: {e}", exc_info=True)
        results["errors"].append(str(e))

        if db_loader:
            db_loader.log_etl_run(
                job_name="sales_activities_sync",
                status="FAILED",
                records_processed=0,
                start_time=start_time,
                end_time=datetime.now(),
                error_message=str(e),
            )
        raise

    finally:
        # Save error log if any errors occurred
        if error_logger:
            error_log_file = error_logger.save()
            if error_log_file:
                results["error_log_file"] = error_log_file
                logger.info(f"Error log saved: {error_log_file}")

        if db_loader:
            db_loader.close()

        end_time = datetime.now()
        results["end_time"] = end_time.isoformat()
        results["duration_seconds"] = (end_time - start_time).total_seconds()

    return results


def _log_sample(items: list[dict], item_type: str, count: int = 3):
    """샘플 데이터 로깅"""
    for i, item in enumerate(items[:count]):
        id_key = f"{item_type}_id"
        title_key = f"{item_type}_title" if item_type != "note" else "note_body"
        timestamp_key = f"{item_type}_timestamp"

        item_id = item.get(id_key, "N/A")
        title = item.get(title_key, "")[:50] if item.get(title_key) else "N/A"
        timestamp = item.get(timestamp_key, "N/A")

        logger.info(f"  [{i+1}] ID: {item_id} | {title} | {timestamp}")

    if len(items) > count:
        logger.info(f"  ... and {len(items) - count} more")


def main():
    parser = argparse.ArgumentParser(
        description="Sync HubSpot sales activities to database"
    )
    parser.add_argument(
        "--dry-run",
        action="store_true",
        help="Fetch data but don't save to database"
    )
    parser.add_argument(
        "--incremental",
        action="store_true",
        help="Only sync data modified since last sync"
    )
    parser.add_argument(
        "--types",
        type=str,
        default=None,
        help="Comma-separated list of types to sync (calls,meetings,notes,emails)"
    )
    parser.add_argument(
        "--limit",
        type=int,
        default=None,
        help="Maximum number of records to fetch per type"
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

    try:
        results = run_sales_activities_sync(
            dry_run=args.dry_run,
            incremental=args.incremental,
            types=types,
            limit=args.limit,
        )

        # Print summary
        print("\n=== Sync Summary ===")
        for t in ACTIVITY_TYPES:
            if t in (types or ACTIVITY_TYPES):
                r = results[t]
                print(f"{t.capitalize()}: fetched={r['fetched']}, synced={r['synced']}, errors={r['errors']}")
        print(f"Duration: {results['duration_seconds']:.1f}s")

        # Print error log file if any
        if results.get("error_log_file"):
            print(f"\nError log: {results['error_log_file']}")

    except Exception as e:
        logger.error(f"Failed: {e}")
        sys.exit(1)


if __name__ == "__main__":
    main()
