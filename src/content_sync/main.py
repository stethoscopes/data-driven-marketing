#!/usr/bin/env python3
"""
HubSpot Content Sync Pipeline
Syncs all content (blog posts, landing pages, site pages) from HubSpot CMS to MariaDB contents table.

Usage:
    python -m src.content_sync.main [--full-sync]

Options:
    --full-sync: Sync all content instead of incremental sync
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

from src.content_sync.hubspot_client import HubSpotCMSClient
from src.content_sync.hubspot_campaign import HubSpotCampaignClient
from src.content_sync.db_loader import ContentDBLoader

# Configure logging
logging.basicConfig(
    level=logging.INFO,
    format="%(asctime)s - %(name)s - %(levelname)s - %(message)s",
    handlers=[
        logging.StreamHandler(),
    ]
)
logger = logging.getLogger(__name__)


def run_content_sync(full_sync: bool = False) -> dict:
    """
    Run the content synchronization pipeline.

    Args:
        full_sync: If True, sync all content. Otherwise, sync content updated in last 7 days.

    Returns:
        Dictionary with sync results
    """
    start_time = datetime.now()
    logger.info(f"Starting content sync - {'Full' if full_sync else 'Incremental'} mode")

    # Load environment variables
    load_dotenv()

    results = {
        "start_time": start_time.isoformat(),
        "mode": "full" if full_sync else "incremental",
        "posts_fetched": 0,
        "inserted": 0,
        "updated": 0,
        "errors": [],
    }

    try:
        # Initialize clients
        hubspot_client = HubSpotCMSClient()
        db_loader = ContentDBLoader()

        # Determine sync window
        updated_after = None
        if not full_sync:
            # Incremental: last 7 days (with buffer for missed syncs)
            updated_after = (datetime.now() - timedelta(days=7)).isoformat()
            logger.info(f"Syncing content updated after: {updated_after}")

        # Fetch all content from HubSpot (blog posts, landing pages, site pages)
        logger.info("Fetching all content from HubSpot CMS...")
        posts = hubspot_client.fetch_all_content(updated_after=updated_after)
        results["posts_fetched"] = len(posts)
        logger.info(f"Fetched {len(posts)} content items from HubSpot")

        if not posts:
            logger.info("No content to sync")
            results["end_time"] = datetime.now().isoformat()
            results["duration_seconds"] = (datetime.now() - start_time).total_seconds()
            return results

        # Derive funnel_stage from campaign names
        campaign_client = HubSpotCampaignClient()
        campaign_ids = list(set(p.get("campaign_id") for p in posts if p.get("campaign_id")))
        logger.info(f"Looking up {len(campaign_ids)} unique campaigns for funnel_stage...")

        funnel_stages = campaign_client.get_funnel_stages_batch(campaign_ids)
        funnel_stage_count = sum(1 for v in funnel_stages.values() if v)
        logger.info(f"Resolved funnel_stage for {funnel_stage_count}/{len(campaign_ids)} campaigns")

        # Add funnel_stage to posts
        for post in posts:
            campaign_id = post.get("campaign_id")
            if campaign_id and campaign_id in funnel_stages:
                post["funnel_stage"] = funnel_stages[campaign_id]

        # Upsert to MariaDB
        logger.info("Upserting posts to MariaDB...")
        inserted, updated = db_loader.upsert_contents(posts)
        results["inserted"] = inserted
        results["updated"] = updated

        # Get total count
        total_count = db_loader.get_content_count()
        results["total_contents"] = total_count
        logger.info(f"Total contents in database: {total_count}")

        # Cleanup
        db_loader.close()

    except Exception as e:
        logger.error(f"Content sync failed: {e}", exc_info=True)
        results["errors"].append(str(e))
        raise

    finally:
        end_time = datetime.now()
        results["end_time"] = end_time.isoformat()
        results["duration_seconds"] = (end_time - start_time).total_seconds()
        logger.info(f"Content sync completed in {results['duration_seconds']:.2f} seconds")

    return results


def main():
    """Main entry point with CLI argument parsing."""
    parser = argparse.ArgumentParser(
        description="Sync HubSpot content (blog posts, landing pages, site pages) to MariaDB contents table"
    )
    parser.add_argument(
        "--full-sync",
        action="store_true",
        help="Sync all posts instead of incremental sync"
    )
    parser.add_argument(
        "--dry-run",
        action="store_true",
        help="Fetch posts but don't save to database"
    )

    args = parser.parse_args()

    try:
        if args.dry_run:
            logger.info("DRY RUN MODE - Content will not be saved to database")
            load_dotenv()
            hubspot_client = HubSpotCMSClient()
            posts = hubspot_client.fetch_all_content()
            logger.info(f"Would sync {len(posts)} content items")
            for post in posts[:5]:  # Show first 5
                logger.info(f"  - {post['content_id']} ({post['content_type']}): {post['title'][:50]}...")
            if len(posts) > 5:
                logger.info(f"  ... and {len(posts) - 5} more")
        else:
            results = run_content_sync(full_sync=args.full_sync)
            logger.info(f"Sync results: {results}")

    except Exception as e:
        logger.error(f"Sync failed: {e}")
        sys.exit(1)


if __name__ == "__main__":
    main()
