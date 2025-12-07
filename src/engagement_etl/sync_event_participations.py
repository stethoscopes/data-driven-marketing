"""
Marketing Events Participation 동기화 스크립트

HubSpot Participation API를 사용하여 이벤트 참석 데이터를 동기화합니다.
"""

import logging
from dotenv import load_dotenv

from src.engagement_etl.hubspot_marketing_events import HubSpotMarketingEventsClient
from src.engagement_etl.db_loader import EngagementDBLoader

# Configure logging
logging.basicConfig(
    level=logging.INFO,
    format='%(asctime)s - %(name)s - %(levelname)s - %(message)s'
)
logger = logging.getLogger(__name__)


def sync_event_participations(limit: int = None):
    """
    이벤트 참석 데이터 동기화

    Args:
        limit: 최대 Contact 수 (테스트용)
    """
    load_dotenv()

    logger.info("Starting event participation sync")

    # Initialize clients
    hubspot_client = HubSpotMarketingEventsClient()
    db_loader = EngagementDBLoader()

    try:
        # Fetch participations from HubSpot
        logger.info("Fetching participations from HubSpot Participation API")
        participations = hubspot_client.fetch_all_participations(limit=limit)
        logger.info(f"Fetched {len(participations)} participations")

        if not participations:
            logger.info("No participations found")
            return

        # Upsert to database
        logger.info("Upserting participations to database")
        success, errors = db_loader.upsert_event_attendance_batch(participations)

        logger.info(f"Sync completed: {success} success, {errors} errors")

        # Summary by event
        event_counts = {}
        for p in participations:
            event_name = p.get("event_name", "Unknown")
            status = p.get("attendance_status", "Unknown")
            key = f"{event_name}"
            if key not in event_counts:
                event_counts[key] = {"REGISTERED": 0, "ATTENDED": 0, "NO_SHOW": 0, "CANCELLED": 0}
            if status in event_counts[key]:
                event_counts[key][status] += 1

        logger.info("\n=== Participation Summary by Event ===")
        for event_name, counts in sorted(event_counts.items()):
            total = sum(counts.values())
            attended = counts.get("ATTENDED", 0)
            registered = counts.get("REGISTERED", 0)
            logger.info(f"  {event_name}: {attended} attended / {registered} registered / {total} total")

    finally:
        db_loader.close()


if __name__ == "__main__":
    import argparse

    parser = argparse.ArgumentParser(description="Sync event participations from HubSpot")
    parser.add_argument("--limit", type=int, default=None, help="Limit number of contacts to process")
    args = parser.parse_args()

    sync_event_participations(limit=args.limit)
