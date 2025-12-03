#!/usr/bin/env python3
"""
Backfill Content Metadata Script
Processes existing contents through LLM to extract topic and tags.
Note: funnel_stage is derived from HubSpot campaigns, not LLM.

Usage:
    python -m src.content_sync.backfill [--limit N] [--dry-run]

Options:
    --limit N: Only process first N contents (for testing)
    --dry-run: Process data but don't save to database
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

from src.content_sync.db_loader import ContentDBLoader
from src.content_sync.llm_processor import ContentLLMProcessor
from src.content_sync.hubspot_client import HubSpotCMSClient

logging.basicConfig(
    level=logging.INFO,
    format="%(asctime)s - %(name)s - %(levelname)s - %(message)s",
)
logger = logging.getLogger(__name__)


def fetch_content_body(client: HubSpotCMSClient, post_id: str) -> str:
    """Fetch full post body from HubSpot if needed."""
    try:
        post = client.get_post_details(post_id)
        return post.get("post_body", "") if post else ""
    except Exception as e:
        logger.warning(f"Failed to fetch body for {post_id}: {e}")
        return ""


def run_metadata_backfill(limit: int = None, dry_run: bool = False) -> dict:
    """
    Run metadata backfill for contents without LLM-generated metadata.

    Args:
        limit: Maximum number of contents to process
        dry_run: If True, don't save to database

    Returns:
        Dictionary with backfill results
    """
    start_time = datetime.now()
    logger.info(f"Starting metadata backfill - {'DRY RUN' if dry_run else 'LIVE'} mode")

    load_dotenv()

    results = {
        "start_time": start_time.isoformat(),
        "contents_found": 0,
        "contents_processed": 0,
        "contents_updated": 0,
        "errors": [],
    }

    db_loader = None
    hubspot_client = None

    try:
        db_loader = ContentDBLoader()
        hubspot_client = HubSpotCMSClient()
        llm_processor = ContentLLMProcessor()

        # Get contents without metadata
        contents = db_loader.get_contents_without_metadata(limit)
        results["contents_found"] = len(contents)
        logger.info(f"Found {len(contents)} contents without metadata")

        if not contents:
            logger.info("No contents to process")
            return results

        processed_metadata = []

        for i, content in enumerate(contents):
            content_id = content["content_id"]
            title = content.get("title", "")

            logger.info(f"[{i+1}/{len(contents)}] Processing: {title[:50]}...")

            try:
                # Use title, meta_description, and post_body from DB
                content_data = {
                    "title": title,
                    "meta_description": content.get("meta_description") or "",
                    "post_body": content.get("post_body") or "",
                }

                # Process through LLM
                metadata = llm_processor.process_content(content_data)
                metadata["content_id"] = content_id
                processed_metadata.append(metadata)

                logger.info(
                    f"  -> topic: {metadata['topic']}, "
                    f"tags: {metadata['keywords']}"
                )

            except Exception as e:
                logger.error(f"Failed to process {content_id}: {e}")
                results["errors"].append({"content_id": content_id, "error": str(e)})

        results["contents_processed"] = len(processed_metadata)

        if dry_run:
            logger.info(f"DRY RUN - Would update {len(processed_metadata)} contents")
            for meta in processed_metadata[:5]:
                logger.info(f"  {meta['content_id']}: topic={meta['topic']}, tags={meta.get('keywords', meta.get('tags', ''))}")
            return results

        # Batch update metadata
        if processed_metadata:
            success, errors = db_loader.update_content_metadata_batch(processed_metadata)
            results["contents_updated"] = success
            logger.info(f"Updated {success} contents, {errors} errors")

    except Exception as e:
        logger.error(f"Backfill failed: {e}", exc_info=True)
        results["errors"].append({"error": str(e)})
        raise

    finally:
        if db_loader:
            db_loader.close()

        end_time = datetime.now()
        results["end_time"] = end_time.isoformat()
        results["duration_seconds"] = (end_time - start_time).total_seconds()

    return results


def run_full_backfill_with_body(limit: int = None, dry_run: bool = False) -> dict:
    """
    Run metadata backfill fetching full post body from HubSpot.
    This provides better keyword extraction but is slower due to API calls.

    Args:
        limit: Maximum number of contents to process
        dry_run: If True, don't save to database

    Returns:
        Dictionary with backfill results
    """
    start_time = datetime.now()
    logger.info(f"Starting FULL metadata backfill - {'DRY RUN' if dry_run else 'LIVE'} mode")

    load_dotenv()

    results = {
        "start_time": start_time.isoformat(),
        "contents_found": 0,
        "contents_processed": 0,
        "contents_updated": 0,
        "api_calls": 0,
        "errors": [],
    }

    db_loader = None

    try:
        db_loader = ContentDBLoader()
        hubspot_client = HubSpotCMSClient()
        llm_processor = ContentLLMProcessor()

        # Fetch all posts from HubSpot with full content
        logger.info("Fetching all posts from HubSpot...")
        posts = hubspot_client.fetch_all_posts()
        results["api_calls"] = len(posts)
        logger.info(f"Fetched {len(posts)} posts from HubSpot")

        # Get contents without metadata
        contents_without_meta = db_loader.get_contents_without_metadata(limit)
        content_ids_to_process = {c["content_id"] for c in contents_without_meta}
        results["contents_found"] = len(content_ids_to_process)

        # Filter posts that need processing
        posts_to_process = []
        for post in posts:
            content_id = hubspot_client._extract_content_id(post.get("url", ""))
            if content_id in content_ids_to_process:
                posts_to_process.append(post)

        if limit:
            posts_to_process = posts_to_process[:limit]

        logger.info(f"Processing {len(posts_to_process)} posts...")

        processed_metadata = []

        for i, post in enumerate(posts_to_process):
            content_id = hubspot_client._extract_content_id(post.get("url", ""))
            title = post.get("name", "")

            logger.info(f"[{i+1}/{len(posts_to_process)}] Processing: {title[:50]}...")

            try:
                content_data = {
                    "title": title,
                    "meta_description": post.get("meta_description", ""),
                    "post_body": post.get("post_body", ""),
                }

                # Process through LLM
                metadata = llm_processor.process_content(content_data)
                metadata["content_id"] = content_id
                processed_metadata.append(metadata)

                logger.info(
                    f"  -> topic: {metadata['topic']}, "
                    f"tags: {metadata['keywords']}"
                )

            except Exception as e:
                logger.error(f"Failed to process {content_id}: {e}")
                results["errors"].append({"content_id": content_id, "error": str(e)})

        results["contents_processed"] = len(processed_metadata)

        if dry_run:
            logger.info(f"DRY RUN - Would update {len(processed_metadata)} contents")
            return results

        # Batch update metadata
        if processed_metadata:
            success, errors = db_loader.update_content_metadata_batch(processed_metadata)
            results["contents_updated"] = success
            logger.info(f"Updated {success} contents, {errors} errors")

    except Exception as e:
        logger.error(f"Backfill failed: {e}", exc_info=True)
        results["errors"].append({"error": str(e)})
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
        description="Backfill LLM-generated metadata for existing contents"
    )
    parser.add_argument(
        "--limit",
        type=int,
        help="Maximum number of contents to process (for testing)"
    )
    parser.add_argument(
        "--dry-run",
        action="store_true",
        help="Process data but don't save to database"
    )
    parser.add_argument(
        "--full",
        action="store_true",
        help="Fetch full post body from HubSpot (slower but more accurate)"
    )

    args = parser.parse_args()

    try:
        if args.full:
            results = run_full_backfill_with_body(limit=args.limit, dry_run=args.dry_run)
        else:
            results = run_metadata_backfill(limit=args.limit, dry_run=args.dry_run)

        logger.info(f"Results: {results}")

    except Exception as e:
        logger.error(f"Failed: {e}")
        sys.exit(1)


if __name__ == "__main__":
    main()
