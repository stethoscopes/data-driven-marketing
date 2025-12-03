"""
Engagement ETL Module
HubSpot 리드 참여 이벤트를 MariaDB로 동기화

Event Types:
    - page_view: 페이지 조회
    - form_submit: 폼 제출
    - email_open: 이메일 열람
    - email_click: 이메일 클릭

Usage:
    python -m src.engagement_etl.main
    python -m src.engagement_etl.backfill_contacts
    python -m src.engagement_etl.backfill_page_views
"""

from .hubspot_events import HubSpotEventsClient
from .hubspot_email import HubSpotEmailClient
from .db_loader import EngagementDBLoader
from .url_mapper import URLMapper

__all__ = [
    "HubSpotEventsClient",
    "HubSpotEmailClient",
    "EngagementDBLoader",
    "URLMapper",
]
