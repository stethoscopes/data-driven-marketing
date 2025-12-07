#!/usr/bin/env python3
"""
HubSpot Contacts Backfill Script
Fetches ALL contacts and saves to leads table (no events).

Usage:
    python -m src.engagement_etl.backfill_contacts [--dry-run]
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

from src.engagement_etl.db_loader import EngagementDBLoader
from src.engagement_etl.seniority_classifier import classify_seniority
from src.engagement_etl.lifecycle_mapper import map_lifecycle_stage

logging.basicConfig(
    level=logging.INFO,
    format="%(asctime)s - %(name)s - %(levelname)s - %(message)s",
)
logger = logging.getLogger(__name__)


def fetch_all_contacts(api_key: str) -> list[dict]:
    """
    Fetch ALL contacts from HubSpot CRM.

    Returns:
        List of lead dictionaries ready for DB insert
    """
    headers = {
        "Authorization": f"Bearer {api_key}",
        "Content-Type": "application/json"
    }
    url = "https://api.hubapi.com/crm/v3/objects/contacts"

    all_leads = []
    after = None
    batch_count = 0

    logger.info("Fetching all contacts from HubSpot...")

    while True:
        params = {
            "limit": 100,
            "properties": "email,firstname,lastname,company,jobtitle,createdate,lifecyclestage,hdot_combined_email_agreement,customer_mkt_score",
            "associations": "companies"
        }
        if after:
            params["after"] = after

        try:
            response = requests.get(url, headers=headers, params=params)
            response.raise_for_status()
            data = response.json()

            results = data.get("results", [])

            for contact in results:
                props = contact.get("properties", {})
                email = props.get("email")

                if not email:
                    continue

                # Extract company ID from associations
                associations = contact.get("associations", {})
                companies = associations.get("companies", {}).get("results", [])
                company_id = companies[0].get("id") if companies else None

                job_title = props.get("jobtitle")

                # 신뢰형성 필드
                hdot_agreement = props.get("hdot_combined_email_agreement")
                hdot_email_agreement = True if hdot_agreement == "true" else (False if hdot_agreement == "false" else None)

                customer_mkt_score_raw = props.get("customer_mkt_score")
                customer_mkt_score = float(customer_mkt_score_raw) if customer_mkt_score_raw else None

                lead = {
                    "lead_id": contact["id"],
                    "email": email,
                    "firstname": props.get("firstname"),
                    "lastname": props.get("lastname"),
                    "company": props.get("company"),
                    "company_id": company_id,
                    "job_title": job_title,
                    "jobtitle_seniority": classify_seniority(job_title),
                    "lifecyclestage": map_lifecycle_stage(props.get("lifecyclestage")),
                    "hdot_email_agreement": hdot_email_agreement,
                    "customer_mkt_score": customer_mkt_score,
                }
                all_leads.append(lead)

            batch_count += 1
            if batch_count % 10 == 0:
                logger.info(f"Fetched {len(all_leads)} contacts so far...")

            # Pagination
            paging = data.get("paging", {})
            after = paging.get("next", {}).get("after")

            if not after:
                break

            time.sleep(0.05)  # Rate limiting

        except requests.exceptions.RequestException as e:
            logger.error(f"Failed to fetch contacts: {e}")
            raise

    logger.info(f"Total contacts fetched: {len(all_leads)}")
    return all_leads


def run_contacts_backfill(dry_run: bool = False) -> dict:
    """Run the contacts-only backfill."""
    start_time = datetime.now()
    logger.info(f"Starting contacts backfill - {'DRY RUN' if dry_run else 'LIVE'} mode")

    load_dotenv()
    api_key = os.getenv("HUBSPOT_API_KEY")

    results = {
        "start_time": start_time.isoformat(),
        "contacts_fetched": 0,
        "leads_inserted": 0,
        "errors": [],
    }

    db_loader = None

    try:
        # Fetch all contacts
        leads = fetch_all_contacts(api_key)
        results["contacts_fetched"] = len(leads)

        if dry_run:
            logger.info(f"DRY RUN - Would insert {len(leads)} leads")
            return results

        # Save to database
        db_loader = EngagementDBLoader()

        logger.info(f"Inserting {len(leads)} leads to database...")

        # Insert in batches of 1000
        batch_size = 1000
        total_success = 0

        for i in range(0, len(leads), batch_size):
            batch = leads[i:i + batch_size]
            success, errors = db_loader.upsert_leads_batch(batch)
            total_success += success

            if (i + batch_size) % 5000 == 0:
                logger.info(f"Inserted {total_success} leads so far...")

        results["leads_inserted"] = total_success

        # Log ETL run
        db_loader.log_etl_run(
            job_name="backfill_contacts",
            status="SUCCESS",
            records_processed=total_success,
            start_time=start_time,
            end_time=datetime.now(),
        )

        logger.info(f"Contacts backfill completed: {total_success} leads inserted")

    except Exception as e:
        logger.error(f"Backfill failed: {e}", exc_info=True)
        results["errors"].append(str(e))

        if db_loader:
            db_loader.log_etl_run(
                job_name="backfill_contacts",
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
        description="Backfill all HubSpot contacts to leads table"
    )
    parser.add_argument(
        "--dry-run",
        action="store_true",
        help="Fetch data but don't save to database"
    )

    args = parser.parse_args()

    try:
        results = run_contacts_backfill(dry_run=args.dry_run)
        logger.info(f"Results: {results}")
    except Exception as e:
        logger.error(f"Failed: {e}")
        sys.exit(1)


if __name__ == "__main__":
    main()
