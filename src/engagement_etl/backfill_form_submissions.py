#!/usr/bin/env python3
"""
HubSpot Form Submissions Backfill Script
Fetches form submission events for all contacts in the leads table.

Features:
    - Incremental: Commits after each contact (no data loss on crash)
    - Resumable: Skips contacts that already have form_submit events
    - Retry logic for transient network errors

Usage:
    python -m src.engagement_etl.backfill_form_submissions [--limit N] [--dry-run] [--force]

Options:
    --limit N: Only process first N contacts (for testing)
    --dry-run: Fetch data but don't save to database
    --force: Re-process contacts even if they already have form_submit events
"""

import os
import sys
import logging
import argparse
import time
from datetime import datetime
from pathlib import Path

project_root = Path(__file__).parent.parent.parent
sys.path.insert(0, str(project_root))

from dotenv import load_dotenv
import requests
from requests.adapters import HTTPAdapter
from urllib3.util.retry import Retry

from src.engagement_etl.db_loader import EngagementDBLoader
from src.engagement_etl.url_mapper import URLMapper
from src.engagement_etl.utm_parser import extract_utm_params

logging.basicConfig(
    level=logging.INFO,
    format="%(asctime)s - %(name)s - %(levelname)s - %(message)s",
)
logger = logging.getLogger(__name__)


class FormSubmissionsFetcher:
    """Fetches form submission events from HubSpot with retry logic."""

    EVENTS_URL = "https://api.hubapi.com/events/v3/events"

    def __init__(self, api_key: str):
        self.api_key = api_key
        self.headers = {
            "Authorization": f"Bearer {api_key}",
            "Content-Type": "application/json"
        }
        # Setup session with retry
        self.session = requests.Session()
        retry_strategy = Retry(
            total=3,
            backoff_factor=1,
            status_forcelist=[429, 500, 502, 503, 504],
        )
        adapter = HTTPAdapter(max_retries=retry_strategy)
        self.session.mount("https://", adapter)

    def fetch_form_submissions_for_contact(self, contact_id: str) -> list[dict]:
        """
        Fetch all form submission events for a contact.

        Args:
            contact_id: HubSpot contact ID

        Returns:
            List of transformed form submission events
        """
        params = {
            "objectType": "contact",
            "objectId": contact_id,
            "eventType": "e_form_submission_v2",
        }

        all_events = []
        url = self.EVENTS_URL

        while True:
            try:
                response = self.session.get(
                    url,
                    headers=self.headers,
                    params=params,
                    timeout=30
                )
                response.raise_for_status()
                data = response.json()

                results = data.get("results", [])
                for event in results:
                    transformed = self._transform_event(event, contact_id)
                    if transformed:
                        all_events.append(transformed)

                # Pagination
                paging = data.get("paging", {})
                next_page = paging.get("next", {})
                url = next_page.get("link")

                if not url:
                    break

                params = {}
                time.sleep(0.05)

            except requests.exceptions.RequestException as e:
                logger.warning(f"Failed to fetch form submissions for contact {contact_id}: {e}")
                break

        return all_events

    def _transform_event(self, event: dict, contact_id: str) -> dict:
        """Transform HubSpot event to our schema."""
        properties = event.get("properties", {})
        url = properties.get("hs_page_url") or properties.get("hs_form_page_url")

        # Extract UTM parameters from URL
        utm_data = extract_utm_params(url)

        return {
            "hubspot_event_id": event.get("id"),
            "lead_id": contact_id,
            "event_type": "form_submit",
            "event_timestamp": event.get("occurredAt"),
            "url": url,
            "properties": properties,
            "page_url": utm_data.get("page_url"),
            "utm_source": utm_data.get("utm_source"),
            "utm_medium": utm_data.get("utm_medium"),
            "utm_campaign": utm_data.get("utm_campaign"),
            "utm_content": utm_data.get("utm_content"),
            "utm_term": utm_data.get("utm_term"),
        }


def get_contacts_to_process(db_loader: EngagementDBLoader, limit: int = None, force: bool = False) -> list[dict]:
    """
    Get contacts that need form submission backfill.

    Args:
        db_loader: Database loader
        limit: Max contacts to return
        force: If True, return all contacts. If False, skip those with existing form_submit events.

    Returns:
        List of contacts to process
    """
    cursor = db_loader.conn.cursor()
    try:
        if force:
            sql = "SELECT lead_id, email FROM leads"
        else:
            # Skip contacts that already have form_submit events
            sql = """
            SELECT l.lead_id, l.email
            FROM leads l
            LEFT JOIN (
                SELECT DISTINCT lead_id
                FROM engagement_events
                WHERE event_type = 'form_submit'
            ) e ON l.lead_id = e.lead_id
            WHERE e.lead_id IS NULL
            """

        if limit:
            sql += f" LIMIT {limit}"

        cursor.execute(sql)
        results = cursor.fetchall()
        return [{"lead_id": row[0], "email": row[1]} for row in results]
    finally:
        cursor.close()


def get_processed_count(db_loader: EngagementDBLoader) -> int:
    """Get count of contacts that already have form_submit events."""
    cursor = db_loader.conn.cursor()
    try:
        cursor.execute("""
            SELECT COUNT(DISTINCT lead_id)
            FROM engagement_events
            WHERE event_type = 'form_submit'
        """)
        return cursor.fetchone()[0]
    finally:
        cursor.close()


def run_form_submissions_backfill(limit: int = None, dry_run: bool = False, force: bool = False) -> dict:
    """
    Run form submissions backfill with incremental commits.

    Each contact's events are committed immediately after fetching,
    so progress is saved even if the script crashes.
    """
    start_time = datetime.now()
    logger.info(f"Starting form submissions backfill - {'DRY RUN' if dry_run else 'LIVE'} mode")

    load_dotenv()
    api_key = os.getenv("HUBSPOT_API_KEY")

    results = {
        "start_time": start_time.isoformat(),
        "contacts_total": 0,
        "contacts_processed": 0,
        "contacts_skipped": 0,
        "form_submissions_fetched": 0,
        "events_inserted": 0,
        "events_skipped": 0,
        "errors": [],
    }

    db_loader = None
    url_mapper = None

    try:
        db_loader = EngagementDBLoader()
        fetcher = FormSubmissionsFetcher(api_key)

        # Check how many already processed
        already_processed = get_processed_count(db_loader)
        logger.info(f"Already processed {already_processed} contacts with form_submit events")

        # Get contacts to process (skip already processed unless --force)
        contacts = get_contacts_to_process(db_loader, limit, force)
        results["contacts_total"] = len(contacts)
        logger.info(f"Found {len(contacts)} contacts to process")

        if not contacts:
            logger.info("No contacts to process")
            return results

        if not dry_run:
            url_mapper = URLMapper(db_loader.conn)
            url_mapper.preload_cache()

        total_inserted = 0
        total_skipped = 0
        total_form_submissions = 0

        # Process each contact and commit immediately
        for i, contact in enumerate(contacts):
            contact_id = contact["lead_id"]
            email = contact["email"]

            try:
                # Fetch form submissions for this contact
                events = fetcher.fetch_form_submissions_for_contact(contact_id)

                if not events:
                    results["contacts_skipped"] += 1
                    if (i + 1) % 100 == 0:
                        logger.info(f"Processed {i + 1}/{len(contacts)} contacts, {total_form_submissions} form submissions, {total_inserted} inserted")
                    continue

                total_form_submissions += len(events)

                # Add email and map URLs
                for event in events:
                    event["email"] = email
                    if not dry_run and event.get("url"):
                        event["content_id"] = url_mapper.get_content_id(event["url"])

                if dry_run:
                    results["contacts_processed"] += 1
                    if (i + 1) % 100 == 0:
                        logger.info(f"[DRY RUN] Processed {i + 1}/{len(contacts)} contacts, {total_form_submissions} form submissions so far")
                    continue

                # Insert events for this contact and COMMIT immediately
                inserted, skipped = db_loader.insert_events(events)
                total_inserted += inserted
                total_skipped += skipped
                results["contacts_processed"] += 1

                if (i + 1) % 100 == 0:
                    logger.info(f"Processed {i + 1}/{len(contacts)} contacts, {total_form_submissions} form submissions, {total_inserted} inserted")

            except Exception as e:
                logger.error(f"Error processing contact {contact_id}: {e}")
                results["errors"].append({"contact_id": contact_id, "error": str(e)})
                # Continue with next contact instead of failing completely
                continue

            time.sleep(0.05)  # Rate limiting

        results["form_submissions_fetched"] = total_form_submissions
        results["events_inserted"] = total_inserted
        results["events_skipped"] = total_skipped

        logger.info(f"Backfill completed: {results['contacts_processed']} contacts, {total_inserted} events inserted")

        # Log ETL run
        if not dry_run:
            db_loader.log_etl_run(
                job_name="backfill_form_submissions",
                status="SUCCESS",
                records_processed=total_inserted,
                start_time=start_time,
                end_time=datetime.now(),
            )

    except Exception as e:
        logger.error(f"Backfill failed: {e}", exc_info=True)
        results["errors"].append(str(e))

        if db_loader:
            db_loader.log_etl_run(
                job_name="backfill_form_submissions",
                status="FAILED",
                records_processed=results.get("events_inserted", 0),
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
        description="Backfill form submission events for all contacts"
    )
    parser.add_argument(
        "--limit",
        type=int,
        help="Maximum number of contacts to process (for testing)"
    )
    parser.add_argument(
        "--dry-run",
        action="store_true",
        help="Fetch data but don't save to database"
    )
    parser.add_argument(
        "--force",
        action="store_true",
        help="Re-process contacts even if they already have form_submit events"
    )

    args = parser.parse_args()

    try:
        results = run_form_submissions_backfill(
            limit=args.limit,
            dry_run=args.dry_run,
            force=args.force
        )
        logger.info(f"Results: {results}")
    except Exception as e:
        logger.error(f"Failed: {e}")
        sys.exit(1)


if __name__ == "__main__":
    main()
