#!/usr/bin/env python3
"""
실패 레코드 재처리 스크립트

에러 로그 파일에서 실패한 레코드를 읽어 다시 동기화합니다.

Usage:
    python -m src.engagement_etl.retry_failed_records <error_log_file> [options]

Options:
    --dry-run     실제 저장하지 않고 확인만
    --table NAME  특정 테이블만 재처리

Example:
    python -m src.engagement_etl.retry_failed_records logs/etl_errors/sales_activities_sync_20241204_150000.json
    python -m src.engagement_etl.retry_failed_records logs/etl_errors/sales_activities_sync_20241204_150000.json --table sales_calls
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
from src.engagement_etl.error_logger import load_error_log, get_failed_records, ETLErrorLogger

logging.basicConfig(
    level=logging.INFO,
    format="%(asctime)s - %(name)s - %(levelname)s - %(message)s",
)
logger = logging.getLogger(__name__)


TABLE_UPSERT_METHODS = {
    "sales_calls": "upsert_sales_calls_batch",
    "sales_meetings": "upsert_sales_meetings_batch",
    "sales_notes": "upsert_sales_notes_batch",
    "sales_emails": "upsert_sales_emails_batch",
}


def retry_failed_records(
    error_log_file: str,
    dry_run: bool = False,
    table_filter: str = None
) -> dict:
    """
    실패 레코드 재처리

    Args:
        error_log_file: 에러 로그 파일 경로
        dry_run: True면 실제 저장하지 않음
        table_filter: 특정 테이블만 재처리

    Returns:
        재처리 결과 딕셔너리
    """
    start_time = datetime.now()
    logger.info(f"Loading error log: {error_log_file}")

    load_dotenv()

    # Load error log
    error_log = load_error_log(error_log_file)

    logger.info(f"Original job: {error_log['job_name']}")
    logger.info(f"Original time: {error_log['start_time']}")
    logger.info(f"Total errors: {error_log['total_errors']}")
    logger.info(f"Errors by table: {error_log['errors_by_table']}")

    results = {
        "error_log_file": error_log_file,
        "start_time": start_time.isoformat(),
        "tables": {},
        "total_retried": 0,
        "total_success": 0,
        "total_failed": 0,
    }

    db_loader = None
    new_error_logger = None

    try:
        if not dry_run:
            db_loader = EngagementDBLoader()
            new_error_logger = ETLErrorLogger("retry_failed_records")

        # Process each table
        for table_name in error_log["errors_by_table"].keys():
            if table_filter and table_name != table_filter:
                continue

            if table_name not in TABLE_UPSERT_METHODS:
                logger.warning(f"Unknown table: {table_name}, skipping")
                continue

            records = get_failed_records(error_log_file, table_name)
            logger.info(f"\n=== Retrying {table_name}: {len(records)} records ===")

            results["tables"][table_name] = {
                "total": len(records),
                "success": 0,
                "failed": 0,
            }
            results["total_retried"] += len(records)

            if dry_run:
                logger.info(f"[DRY RUN] Would retry {len(records)} records")
                for i, record in enumerate(records[:5]):
                    id_key = table_name.replace("sales_", "") + "_id"
                    if table_name == "sales_emails":
                        id_key = "email_id"
                    record_id = record.get(id_key, "N/A")
                    logger.info(f"  [{i+1}] {record_id}")
                if len(records) > 5:
                    logger.info(f"  ... and {len(records) - 5} more")
                continue

            # Get upsert method
            method_name = TABLE_UPSERT_METHODS[table_name]
            upsert_method = getattr(db_loader, method_name)

            # Retry
            success, failed = upsert_method(records, new_error_logger)
            results["tables"][table_name]["success"] = success
            results["tables"][table_name]["failed"] = failed
            results["total_success"] += success
            results["total_failed"] += failed

            logger.info(f"  Results: {success} success, {failed} failed")

    except Exception as e:
        logger.error(f"Retry failed: {e}", exc_info=True)
        raise

    finally:
        if new_error_logger:
            new_error_file = new_error_logger.save()
            if new_error_file:
                results["new_error_log_file"] = new_error_file

        if db_loader:
            db_loader.close()

        end_time = datetime.now()
        results["end_time"] = end_time.isoformat()
        results["duration_seconds"] = (end_time - start_time).total_seconds()

    return results


def main():
    parser = argparse.ArgumentParser(
        description="Retry failed records from error log"
    )
    parser.add_argument(
        "error_log_file",
        help="Path to error log JSON file"
    )
    parser.add_argument(
        "--dry-run",
        action="store_true",
        help="Don't save, just show what would be retried"
    )
    parser.add_argument(
        "--table",
        type=str,
        default=None,
        help="Only retry specific table (e.g., sales_calls)"
    )

    args = parser.parse_args()

    if not os.path.exists(args.error_log_file):
        logger.error(f"Error log file not found: {args.error_log_file}")
        sys.exit(1)

    try:
        results = retry_failed_records(
            error_log_file=args.error_log_file,
            dry_run=args.dry_run,
            table_filter=args.table,
        )

        # Print summary
        print("\n" + "=" * 50)
        print("Retry Summary")
        print("=" * 50)
        for table, r in results["tables"].items():
            print(f"{table}: total={r['total']}, success={r['success']}, failed={r['failed']}")
        print("-" * 50)
        print(f"Total: retried={results['total_retried']}, success={results['total_success']}, failed={results['total_failed']}")
        print(f"Duration: {results['duration_seconds']:.1f}s")

        if results.get("new_error_log_file"):
            print(f"\nRemaining errors logged to: {results['new_error_log_file']}")

    except Exception as e:
        logger.error(f"Failed: {e}")
        sys.exit(1)


if __name__ == "__main__":
    main()
