#!/usr/bin/env python3
"""
HubSpot Engagement ETL Pipeline
Syncs engagement events from HubSpot to MariaDB engagement_events table.

Usage:
    python -m src.engagement_etl.main [--full-sync] [--dry-run]

Options:
    --full-sync: Sync all events instead of incremental sync
    --dry-run: Fetch events but don't save to database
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

from src.engagement_etl.hubspot_events import HubSpotEventsClient
from src.engagement_etl.hubspot_email import HubSpotEmailClient
from src.engagement_etl.db_loader import EngagementDBLoader
from src.engagement_etl.url_mapper import URLMapper

# Configure logging
logging.basicConfig(
    level=logging.INFO,
    format="%(asctime)s - %(name)s - %(levelname)s - %(message)s",
    handlers=[
        logging.StreamHandler(),
    ]
)
logger = logging.getLogger(__name__)


def run_engagement_etl(full_sync: bool = False) -> dict:
    """
    Run the engagement ETL pipeline.

    Args:
        full_sync: If True, sync all events. Otherwise, sync since last successful run.

    Returns:
        Dictionary with ETL results
    """
    start_time = datetime.now()
    logger.info(f"Starting engagement ETL - {'Full' if full_sync else 'Incremental'} mode")

    # Load environment variables
    load_dotenv()

    results = {
        "start_time": start_time.isoformat(),
        "mode": "full" if full_sync else "incremental",
        "page_views": 0,
        "form_submits": 0,
        "email_opens": 0,
        "email_clicks": 0,
        "total_events": 0,
        "events_inserted": 0,
        "events_skipped": 0,
        "leads_processed": 0,
        "campaigns_synced": 0,
        "forms_synced": 0,
        "errors": [],
    }

    db_loader = None

    try:
        # Initialize clients
        events_client = HubSpotEventsClient()
        email_client = HubSpotEmailClient()
        db_loader = EngagementDBLoader()

        # Determine sync window
        occurred_after = None
        start_timestamp_ms = None

        if not full_sync:
            last_sync = db_loader.get_last_sync_time("engagement_etl")
            if last_sync:
                # Add 1 second buffer to avoid missing events at boundary
                sync_start = last_sync - timedelta(seconds=1)
                # Format without microseconds for HubSpot API compatibility
                occurred_after = sync_start.replace(microsecond=0).isoformat()
                start_timestamp_ms = int(sync_start.timestamp() * 1000)
                logger.info(f"Incremental sync from: {occurred_after}")
            else:
                # First run - sync last 7 days
                sync_start = datetime.now() - timedelta(days=7)
                # Format without microseconds for HubSpot API compatibility
                occurred_after = sync_start.replace(microsecond=0).isoformat()
                start_timestamp_ms = int(sync_start.timestamp() * 1000)
                logger.info(f"First run - syncing from: {occurred_after}")

        # Initialize URL mapper with preloaded cache
        url_mapper = URLMapper(db_loader.conn)
        url_mapper.preload_cache()

        # Fetch events from HubSpot
        all_events = []

        # 1. Page views
        logger.info("Fetching page view events...")
        page_views = events_client.fetch_page_views(occurred_after)
        results["page_views"] = len(page_views)
        all_events.extend(page_views)

        # 2. Form submissions
        logger.info("Fetching form submission events...")
        form_submits = events_client.fetch_form_submissions(occurred_after)
        results["form_submits"] = len(form_submits)
        all_events.extend(form_submits)

        # 2.5. Sync missing forms
        if form_submits:
            form_ids = extract_unique_form_ids(form_submits)
            if form_ids:
                logger.info(f"Found {len(form_ids)} unique form IDs in submissions")
                existing_ids = db_loader.get_existing_form_ids(list(form_ids))
                missing_ids = form_ids - existing_ids

                if missing_ids:
                    logger.info(f"Fetching {len(missing_ids)} new forms...")
                    form_details = events_client.get_multiple_form_details(list(missing_ids))
                    if form_details:
                        success, _ = db_loader.upsert_forms_batch(form_details)
                        results["forms_synced"] = success
                else:
                    logger.info("All forms already in database")

        # 3. Email events (opens and clicks) - Contact-based approach
        logger.info("Fetching email events (opens and clicks)...")
        email_events = email_client.fetch_all_email_events(start_timestamp_ms)

        # Count by type
        email_opens = [e for e in email_events if e["event_type"] == "email_open"]
        email_clicks = [e for e in email_events if e["event_type"] == "email_click"]
        results["email_opens"] = len(email_opens)
        results["email_clicks"] = len(email_clicks)

        all_events.extend(email_events)

        # 4. Sync missing email campaigns
        if email_events:
            campaign_ids = extract_unique_campaign_ids(email_events)
            if campaign_ids:
                logger.info(f"Found {len(campaign_ids)} unique campaign IDs in email events")
                existing_ids = db_loader.get_existing_campaign_ids(list(campaign_ids))
                missing_ids = campaign_ids - existing_ids

                if missing_ids:
                    logger.info(f"Fetching {len(missing_ids)} new email campaigns...")
                    campaign_details = email_client.get_multiple_campaign_details(list(missing_ids))
                    if campaign_details:
                        success, _ = db_loader.upsert_email_campaigns_batch(campaign_details)
                        results["campaigns_synced"] = success
                else:
                    logger.info("All email campaigns already in database")

        results["total_events"] = len(all_events)
        logger.info(f"Total events fetched: {len(all_events)}")

        if not all_events:
            logger.info("No new events to process")
            results["end_time"] = datetime.now().isoformat()
            results["duration_seconds"] = (datetime.now() - start_time).total_seconds()
            return results

        # Extract and upsert unique leads
        unique_leads = extract_unique_leads(all_events)
        if unique_leads:
            logger.info(f"Processing {len(unique_leads)} unique leads...")
            success, errors = db_loader.upsert_leads_batch(unique_leads)
            results["leads_processed"] = success

        # Map URLs to content_ids
        logger.info("Mapping URLs to content_ids...")
        for event in all_events:
            if event.get("url"):
                event["content_id"] = url_mapper.get_content_id(event["url"])

        # Log URL mapping stats
        url_stats = url_mapper.get_stats()
        logger.info(f"URL mapping stats: {url_stats}")

        # Insert events to database
        logger.info("Inserting events to MariaDB...")
        inserted, skipped = db_loader.insert_events(all_events)
        results["events_inserted"] = inserted
        results["events_skipped"] = skipped

        # Get totals
        results["total_events_in_db"] = db_loader.get_event_count()
        results["total_leads_in_db"] = db_loader.get_lead_count()

        # Log successful run
        db_loader.log_etl_run(
            job_name="engagement_etl",
            status="SUCCESS",
            records_processed=inserted,
            start_time=start_time,
            end_time=datetime.now(),
        )

    except Exception as e:
        logger.error(f"Engagement ETL failed: {e}", exc_info=True)
        results["errors"].append(str(e))

        if db_loader:
            db_loader.log_etl_run(
                job_name="engagement_etl",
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
        logger.info(f"Engagement ETL completed in {results['duration_seconds']:.2f} seconds")

    return results


def extract_unique_leads(events: list[dict]) -> list[dict]:
    """
    Extract unique lead records from events.

    Args:
        events: List of event dictionaries

    Returns:
        List of unique lead dictionaries
    """
    leads = {}

    for event in events:
        lead_id = event.get("lead_id")
        if not lead_id:
            continue

        if lead_id not in leads:
            leads[lead_id] = {
                "lead_id": lead_id,
                "email": event.get("email"),
                "firstname": event.get("firstname"),
                "lastname": event.get("lastname"),
                "company": event.get("company"),
                "company_id": event.get("company_id"),  # From backfill, not available in incremental
                "job_title": event.get("job_title"),
            }

    return list(leads.values())


def extract_unique_campaign_ids(events: list[dict]) -> set[int]:
    """
    Extract unique email campaign IDs from email events.

    Args:
        events: List of email event dictionaries

    Returns:
        Set of unique campaign IDs
    """
    campaign_ids = set()

    for event in events:
        properties = event.get("properties", {})
        campaign_id = properties.get("email_campaign_id")
        if campaign_id:
            campaign_ids.add(int(campaign_id))

    return campaign_ids


def extract_unique_form_ids(events: list[dict]) -> set[str]:
    """
    Extract unique form IDs from form submission events.

    Args:
        events: List of form submission event dictionaries

    Returns:
        Set of unique form IDs (GUIDs)
    """
    form_ids = set()

    for event in events:
        properties = event.get("properties", {})
        form_id = properties.get("hs_form_id")
        if form_id:
            form_ids.add(form_id)

    return form_ids


def main():
    """Main entry point with CLI argument parsing."""
    parser = argparse.ArgumentParser(
        description="Sync HubSpot engagement events to MariaDB"
    )
    parser.add_argument(
        "--full-sync",
        action="store_true",
        help="Sync all events instead of incremental sync"
    )
    parser.add_argument(
        "--dry-run",
        action="store_true",
        help="Fetch events but don't save to database"
    )

    args = parser.parse_args()

    try:
        if args.dry_run:
            logger.info("DRY RUN MODE - Events will not be saved to database")
            load_dotenv()

            events_client = HubSpotEventsClient()
            email_client = HubSpotEmailClient()

            # Fetch sample events
            page_views = events_client.fetch_page_views()
            form_submits = events_client.fetch_form_submissions()
            email_events = email_client.fetch_all_email_events()

            email_opens = [e for e in email_events if e["event_type"] == "email_open"]
            email_clicks = [e for e in email_events if e["event_type"] == "email_click"]

            logger.info(f"Would sync:")
            logger.info(f"  - {len(page_views)} page views")
            logger.info(f"  - {len(form_submits)} form submissions")
            logger.info(f"  - {len(email_opens)} email opens")
            logger.info(f"  - {len(email_clicks)} email clicks")

            # Show samples
            if page_views:
                logger.info(f"Sample page view: {page_views[0]}")
            if form_submits:
                logger.info(f"Sample form submit: {form_submits[0]}")
            if email_opens:
                logger.info(f"Sample email open: {email_opens[0]}")
            if email_clicks:
                logger.info(f"Sample email click: {email_clicks[0]}")

        else:
            results = run_engagement_etl(full_sync=args.full_sync)
            logger.info(f"ETL results: {results}")

    except Exception as e:
        logger.error(f"ETL failed: {e}")
        sys.exit(1)


if __name__ == "__main__":
    main()
