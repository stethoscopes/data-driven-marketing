#!/usr/bin/env python3
"""
HubSpot Email Events Backfill Script
Fetches email open/click events for all contacts in the leads table.

Features:
    - Incremental: Commits after each contact (no data loss on crash)
    - Resumable: Skips contacts that already have email_open/email_click events
    - Retry logic for transient network errors

Usage:
    python -m src.engagement_etl.backfill_email_events [--limit N] [--dry-run] [--force]

Options:
    --limit N: Only process first N contacts (for testing)
    --dry-run: Fetch data but don't save to database
    --force: Re-process contacts even if they already have email events
"""

import os
import sys
import logging
import argparse
import time
from datetime import datetime
from pathlib import Path
from typing import Optional

project_root = Path(__file__).parent.parent.parent
sys.path.insert(0, str(project_root))

from dotenv import load_dotenv
import requests
from requests.adapters import HTTPAdapter
from urllib3.util.retry import Retry

from src.engagement_etl.db_loader import EngagementDBLoader

logging.basicConfig(
    level=logging.INFO,
    format="%(asctime)s - %(name)s - %(levelname)s - %(message)s",
)
logger = logging.getLogger(__name__)

# Event type mapping from HubSpot to our schema
EMAIL_EVENT_TYPE_MAP = {
    "OPEN": "email_open",
    "CLICK": "email_click",
}


class EmailEventsFetcher:
    """Fetches email events from HubSpot with retry logic."""

    BASE_URL = "https://api.hubapi.com/email/public/v1/events"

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

    def fetch_email_events_for_contact(self, email: str, contact_id: str) -> list[dict]:
        """
        Fetch all email events (OPEN and CLICK) for a contact.

        Args:
            email: Contact's email address
            contact_id: HubSpot contact ID

        Returns:
            List of transformed email events
        """
        all_events = []

        for event_type in ["OPEN", "CLICK"]:
            events = self._fetch_events_by_type(email, contact_id, event_type)
            all_events.extend(events)

        return all_events

    def _fetch_events_by_type(
        self,
        email: str,
        contact_id: str,
        event_type: str
    ) -> list[dict]:
        """
        Fetch email events of a specific type for a contact.

        Args:
            email: Contact's email address
            contact_id: HubSpot contact ID
            event_type: Event type (OPEN, CLICK)

        Returns:
            List of transformed events
        """
        params = {
            "recipient": email,
            "eventType": event_type,
            "limit": 1000,
        }

        all_events = []
        has_more = True
        offset = None

        while has_more:
            try:
                if offset:
                    params["offset"] = offset

                response = self.session.get(
                    self.BASE_URL,
                    params=params,
                    headers=self.headers,
                    timeout=30
                )
                response.raise_for_status()
                data = response.json()

                events = data.get("events", [])
                for event in events:
                    transformed = self._transform_event(event, contact_id)
                    if transformed:
                        all_events.append(transformed)

                has_more = data.get("hasMore", False)
                offset = data.get("offset")

                time.sleep(0.05)  # Rate limiting

            except requests.exceptions.RequestException as e:
                logger.warning(f"Failed to fetch {event_type} events for {email}: {e}")
                break

        return all_events

    def _transform_event(self, event: dict, contact_id: str) -> Optional[dict]:
        """Transform HubSpot email event to our schema."""
        event_type = event.get("type")
        recipient = event.get("recipient")
        created = event.get("created")

        if not recipient:
            logger.warning(f"Email event missing recipient: {event.get('id')}")
            return None

        # Skip filtered events (bot detection)
        if event.get("filteredEvent"):
            logger.debug(f"Skipping filtered event: {event.get('id')}")
            return None

        # Generate unique event ID for email events
        # Format: {type}_{recipient_hash}_{created}
        hubspot_event_id = f"{event_type}_{hash(recipient) % 10**8}_{created}"

        # Extract URL for clicks
        url = event.get("url") if event_type == "CLICK" else None

        # Build properties
        properties = {
            "recipient": recipient,
            "email_campaign_id": event.get("emailCampaignId"),
            "portal_id": event.get("portalId"),
            "app_id": event.get("appId"),
        }

        if url:
            properties["clicked_url"] = url
        if event.get("linkId"):
            properties["link_id"] = event.get("linkId")

        return {
            "hubspot_event_id": hubspot_event_id,
            "email": recipient,
            "lead_id": contact_id,
            "event_type": EMAIL_EVENT_TYPE_MAP.get(event_type, event_type.lower()),
            "event_timestamp_ms": created,
            "url": url,
            "properties": properties,
        }


def get_contacts_to_process(db_loader: EngagementDBLoader, limit: int = None, force: bool = False) -> list[dict]:
    """
    Get contacts that need email events backfill.

    Args:
        db_loader: Database loader
        limit: Max contacts to return
        force: If True, return all contacts. If False, skip those with existing email events.

    Returns:
        List of contacts to process
    """
    cursor = db_loader.conn.cursor()
    try:
        if force:
            sql = "SELECT lead_id, email FROM leads WHERE email IS NOT NULL"
        else:
            # Skip contacts that already have email_open or email_click events
            sql = """
            SELECT l.lead_id, l.email
            FROM leads l
            LEFT JOIN (
                SELECT DISTINCT lead_id
                FROM engagement_events
                WHERE event_type IN ('email_open', 'email_click')
            ) e ON l.lead_id = e.lead_id
            WHERE e.lead_id IS NULL
              AND l.email IS NOT NULL
            """

        if limit:
            sql += f" LIMIT {limit}"

        cursor.execute(sql)
        results = cursor.fetchall()
        return [{"lead_id": row[0], "email": row[1]} for row in results]
    finally:
        cursor.close()


def get_processed_count(db_loader: EngagementDBLoader) -> int:
    """Get count of contacts that already have email events."""
    cursor = db_loader.conn.cursor()
    try:
        cursor.execute("""
            SELECT COUNT(DISTINCT lead_id)
            FROM engagement_events
            WHERE event_type IN ('email_open', 'email_click')
        """)
        return cursor.fetchone()[0]
    finally:
        cursor.close()


def run_email_events_backfill(limit: int = None, dry_run: bool = False, force: bool = False) -> dict:
    """
    Run email events backfill with incremental commits.

    Each contact's events are committed immediately after fetching,
    so progress is saved even if the script crashes.
    """
    start_time = datetime.now()
    logger.info(f"Starting email events backfill - {'DRY RUN' if dry_run else 'LIVE'} mode")

    load_dotenv()
    api_key = os.getenv("HUBSPOT_API_KEY")

    results = {
        "start_time": start_time.isoformat(),
        "contacts_total": 0,
        "contacts_processed": 0,
        "contacts_skipped": 0,
        "email_events_fetched": 0,
        "events_inserted": 0,
        "events_skipped": 0,
        "errors": [],
    }

    db_loader = None

    try:
        db_loader = EngagementDBLoader()
        fetcher = EmailEventsFetcher(api_key)

        # Check how many already processed
        already_processed = get_processed_count(db_loader)
        logger.info(f"Already processed {already_processed} contacts with email events")

        # Get contacts to process (skip already processed unless --force)
        contacts = get_contacts_to_process(db_loader, limit, force)
        results["contacts_total"] = len(contacts)
        logger.info(f"Found {len(contacts)} contacts to process")

        if not contacts:
            logger.info("No contacts to process")
            return results

        total_inserted = 0
        total_skipped = 0
        total_email_events = 0

        # Process each contact and commit immediately
        for i, contact in enumerate(contacts):
            contact_id = contact["lead_id"]
            email = contact["email"]

            if not email:
                results["contacts_skipped"] += 1
                continue

            try:
                # Fetch email events for this contact
                events = fetcher.fetch_email_events_for_contact(email, contact_id)

                if not events:
                    results["contacts_skipped"] += 1
                    if (i + 1) % 100 == 0:
                        logger.info(f"Processed {i + 1}/{len(contacts)} contacts, {total_email_events} email events, {total_inserted} inserted")
                    continue

                total_email_events += len(events)

                if dry_run:
                    results["contacts_processed"] += 1
                    if (i + 1) % 100 == 0:
                        logger.info(f"[DRY RUN] Processed {i + 1}/{len(contacts)} contacts, {total_email_events} email events so far")
                    continue

                # Insert events for this contact and COMMIT immediately
                inserted, skipped = db_loader.insert_events(events)
                total_inserted += inserted
                total_skipped += skipped
                results["contacts_processed"] += 1

                if (i + 1) % 100 == 0:
                    logger.info(f"Processed {i + 1}/{len(contacts)} contacts, {total_email_events} email events, {total_inserted} inserted")

            except Exception as e:
                logger.error(f"Error processing contact {contact_id}: {e}")
                results["errors"].append({"contact_id": contact_id, "error": str(e)})
                # Continue with next contact instead of failing completely
                continue

            time.sleep(0.05)  # Rate limiting

        results["email_events_fetched"] = total_email_events
        results["events_inserted"] = total_inserted
        results["events_skipped"] = total_skipped

        logger.info(f"Backfill completed: {results['contacts_processed']} contacts, {total_inserted} events inserted")

        # Log ETL run
        if not dry_run:
            db_loader.log_etl_run(
                job_name="backfill_email_events",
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
                job_name="backfill_email_events",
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
        description="Backfill email open/click events for all contacts"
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
        help="Re-process contacts even if they already have email events"
    )

    args = parser.parse_args()

    try:
        results = run_email_events_backfill(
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
