"""
HubSpot Marketing Events API Client

HubSpot Marketing Events 데이터를 조회하고 변환합니다.
"""

import os
import logging
import time
from typing import Optional
from datetime import datetime

import requests

logger = logging.getLogger(__name__)


class HubSpotMarketingEventsClient:
    """HubSpot Marketing Events API 클라이언트"""

    EVENTS_URL = "https://api.hubapi.com/marketing/v3/marketing-events"

    def __init__(self, api_key: str = None):
        """
        초기화

        Args:
            api_key: HubSpot Private App 토큰
        """
        self.api_key = api_key or os.getenv("HUBSPOT_API_KEY")
        if not self.api_key:
            raise ValueError("HubSpot API key is required")

        self.headers = {
            "Authorization": f"Bearer {self.api_key}",
            "Content-Type": "application/json"
        }

    def fetch_all_events(self, limit: Optional[int] = None) -> list[dict]:
        """
        모든 Marketing Events 조회

        Args:
            limit: 최대 조회 건수

        Returns:
            변환된 Event 딕셔너리 리스트
        """
        all_events = []
        after = None
        batch_count = 0

        logger.info("Fetching Marketing Events from HubSpot")

        while True:
            params = {"limit": 100}
            if after:
                params["after"] = after

            try:
                response = requests.get(
                    self.EVENTS_URL,
                    headers=self.headers,
                    params=params,
                    timeout=60
                )
                response.raise_for_status()
                data = response.json()

                results = data.get("results", [])
                batch_count += 1

                for event in results:
                    transformed = self._transform_event(event)
                    if transformed:
                        all_events.append(transformed)

                logger.info(f"Fetched batch {batch_count}: {len(results)} events (total: {len(all_events)})")

                # Limit check
                if limit and len(all_events) >= limit:
                    all_events = all_events[:limit]
                    break

                # Pagination
                paging = data.get("paging", {})
                after = paging.get("next", {}).get("after")

                if not after:
                    break

                time.sleep(0.1)

            except requests.exceptions.RequestException as e:
                logger.error(f"Failed to fetch events: {e}")
                break

        logger.info(f"Total events fetched: {len(all_events)}")
        return all_events

    def _transform_event(self, event: dict) -> Optional[dict]:
        """
        HubSpot Event를 내부 스키마로 변환

        Args:
            event: HubSpot API 응답 데이터

        Returns:
            변환된 Event 딕셔너리
        """
        event_id = event.get("objectId")
        if not event_id:
            return None

        # Custom properties 파싱
        custom_props = {}
        for prop in event.get("customProperties", []):
            custom_props[prop.get("name")] = prop.get("value")

        # 날짜 파싱
        def parse_datetime(value):
            if not value:
                return None
            try:
                return datetime.fromisoformat(value.replace("Z", "+00:00"))
            except (ValueError, TypeError):
                return None

        def parse_timestamp(value):
            """밀리초 타임스탬프 파싱"""
            if not value:
                return None
            try:
                return datetime.fromtimestamp(int(value) / 1000)
            except (ValueError, TypeError):
                return None

        return {
            "event_id": str(event_id),
            "event_name": event.get("eventName"),
            "event_type": custom_props.get("event_type") or custom_props.get("mbm_type"),
            "event_target": custom_props.get("event_target"),
            "event_district": custom_props.get("event_district"),
            "event_location": custom_props.get("event_location"),
            "start_datetime": parse_datetime(event.get("startDateTime")),
            "end_datetime": parse_datetime(event.get("endDateTime")),
            "event_organizer": event.get("eventOrganizer"),
            "event_description": event.get("eventDescription"),
            "event_url": event.get("eventUrl"),
            "landing_page_url": custom_props.get("landingpage_url"),
            "event_status": event.get("eventStatus"),
            "event_cancelled": event.get("eventCancelled", False),
            "event_completed": event.get("eventCompleted", False),
            "mbm_type": custom_props.get("mbm_type"),
            "mbm_topic": custom_props.get("mbm_topic"),
            "mbm_title": custom_props.get("mbm_title"),
            "mbm_progress_status": custom_props.get("mbm_progress_status"),
            "product": custom_props.get("product"),
            "registrants": event.get("registrants", 0),
            "attendees": event.get("attendees", 0),
            "no_shows": event.get("noShows", 0),
            "cancellations": event.get("cancellations", 0),
            "hubspot_created_at": parse_datetime(event.get("createdAt")),
            "hubspot_updated_at": parse_datetime(event.get("updatedAt")),
        }

    def fetch_all_participations(self, limit: Optional[int] = None) -> list[dict]:
        """
        모든 이벤트 참석 기록 조회 (Participation API 사용)

        전략: 이벤트별로 참석자 조회 (훨씬 효율적)
        1. 모든 Marketing Events 조회
        2. 각 Event별로 participations/breakdown API 호출
        3. 모든 참석 기록 수집

        Args:
            limit: 최대 조회 Event 수 (테스트용)

        Returns:
            이벤트 참석 기록 리스트
        """
        all_participations = []

        # Step 1: 모든 이벤트 조회
        events = self.fetch_all_events(limit=limit)
        logger.info(f"Found {len(events)} marketing events")

        # Step 2: 각 이벤트의 participation breakdown 조회
        for i, event in enumerate(events):
            event_id = event.get("event_id")
            event_name = event.get("event_name")

            participations = self._fetch_event_participations(event_id, event_name)
            all_participations.extend(participations)

            logger.info(f"[{i + 1}/{len(events)}] {event_name}: {len(participations)} participations")
            time.sleep(0.1)  # Rate limiting

        logger.info(f"Total participations fetched: {len(all_participations)}")
        return all_participations

    def _fetch_event_participations(self, event_id: str, event_name: str = None) -> list[dict]:
        """
        특정 이벤트의 모든 참석자 조회

        Args:
            event_id: HubSpot Marketing Event ID (objectId)
            event_name: 이벤트명 (로깅용)

        Returns:
            변환된 참석 기록 리스트
        """
        url = f"https://api.hubapi.com/marketing/v3/marketing-events/participations/{event_id}/breakdown"
        all_participations = []
        after = None

        while True:
            try:
                params = {"limit": 100}
                if after:
                    params["after"] = after

                response = requests.get(url, headers=self.headers, params=params, timeout=60)
                response.raise_for_status()
                data = response.json()

                for result in data.get("results", []):
                    transformed = self._transform_participation(result, event_id, event_name)
                    if transformed:
                        all_participations.append(transformed)

                # Pagination
                paging = data.get("paging", {})
                after = paging.get("next", {}).get("after")

                if not after:
                    break

                time.sleep(0.05)

            except requests.exceptions.RequestException as e:
                logger.warning(f"Failed to fetch participations for event {event_id}: {e}")
                break

        return all_participations

    def _transform_participation(
        self,
        participation: dict,
        fallback_event_id: str = None,
        fallback_event_name: str = None
    ) -> Optional[dict]:
        """
        Participation API 응답을 내부 스키마로 변환

        Args:
            participation: Participation API 응답 데이터
            fallback_event_id: API 응답에 없을 경우 사용할 이벤트 ID
            fallback_event_name: API 응답에 없을 경우 사용할 이벤트명

        Returns:
            변환된 참석 기록 딕셔너리
        """
        props = participation.get("properties", {})
        associations = participation.get("associations", {})

        contact_info = associations.get("contact", {})
        event_info = associations.get("marketingEvent", {})

        contact_id = contact_info.get("contactId")
        event_id = event_info.get("marketingEventId") or fallback_event_id
        event_name = event_info.get("name") or fallback_event_name

        if not contact_id:
            return None

        # 타임스탬프 파싱
        occurred_at = None
        if props.get("occurredAt"):
            try:
                occurred_at = datetime.fromtimestamp(int(props.get("occurredAt")) / 1000)
            except (ValueError, TypeError):
                pass

        created_at = None
        if participation.get("createdAt"):
            try:
                created_at = datetime.fromisoformat(
                    participation.get("createdAt").replace("Z", "+00:00")
                )
            except (ValueError, TypeError):
                pass

        return {
            "participation_id": participation.get("id"),
            "lead_id": contact_id,
            "email": contact_info.get("email"),
            "event_id": event_id,
            "event_name": event_name,
            "attendance_status": props.get("attendanceState"),  # REGISTERED, ATTENDED, CANCELLED, NO_SHOW
            "event_date": occurred_at.date() if occurred_at else None,
            "attended_at": occurred_at,
            "attendance_duration_seconds": props.get("attendanceDurationSeconds"),
            "attendance_percentage": props.get("attendancePercentage"),
            "source": "hubspot_participation_api",
            "created_at": created_at,
        }

    # Legacy method - deprecated
    def fetch_contacts_with_event_attendance(self, limit: Optional[int] = None) -> list[dict]:
        """
        [DEPRECATED] 이전 방식 - hdot_latest_attended_event 속성 기반
        fetch_all_participations() 사용 권장

        이 메서드는 Contact의 hdot_latest_attended_event 속성만 조회하므로
        최신 이벤트 1개만 반환됨. 전체 참석 이력이 필요하면 fetch_all_participations() 사용.
        """
        logger.warning(
            "fetch_contacts_with_event_attendance() is deprecated. "
            "Use fetch_all_participations() for complete attendance history."
        )
        all_contacts = []
        after = None
        batch_count = 0

        logger.info("Fetching contacts with event attendance data (legacy method)")

        while True:
            search_payload = {
                "filterGroups": [{
                    "filters": [{
                        "propertyName": "hdot_latest_attended_event",
                        "operator": "HAS_PROPERTY"
                    }]
                }],
                "properties": [
                    "email", "firstname", "lastname", "company",
                    "hdot_latest_attended_event", "hdot_latest_event_date"
                ],
                "limit": 100
            }
            if after:
                search_payload["after"] = after

            try:
                response = requests.post(
                    "https://api.hubapi.com/crm/v3/objects/contacts/search",
                    headers=self.headers,
                    json=search_payload,
                    timeout=60
                )
                response.raise_for_status()
                data = response.json()

                results = data.get("results", [])
                batch_count += 1

                for contact in results:
                    props = contact.get("properties", {})
                    all_contacts.append({
                        "lead_id": contact.get("id"),
                        "email": props.get("email"),
                        "event_name": props.get("hdot_latest_attended_event"),
                        "event_date": props.get("hdot_latest_event_date"),
                        "attendance_status": "ATTENDED",
                        "source": "hubspot_contact"
                    })

                logger.info(f"Fetched batch {batch_count}: {len(results)} contacts (total: {len(all_contacts)})")

                # Limit check
                if limit and len(all_contacts) >= limit:
                    all_contacts = all_contacts[:limit]
                    break

                # Pagination
                paging = data.get("paging", {})
                after = paging.get("next", {}).get("after")

                if not after:
                    break

                time.sleep(0.1)

            except requests.exceptions.RequestException as e:
                logger.error(f"Failed to fetch contacts: {e}")
                break

        logger.info(f"Total contacts with event data: {len(all_contacts)}")
        return all_contacts


# CLI 테스트
if __name__ == "__main__":
    import json
    from dotenv import load_dotenv

    load_dotenv()
    logging.basicConfig(level=logging.INFO)

    client = HubSpotMarketingEventsClient()

    # Events 조회
    print("\n=== Marketing Events ===")
    events = client.fetch_all_events()
    for e in events[:5]:
        print(f"\n{e['event_name']}")
        print(f"  Type: {e['event_type']}")
        print(f"  Attendees: {e['attendees']} / {e['registrants']}")

    # Participations 조회 (새로운 API)
    print("\n=== Event Participations (via Participation API) ===")
    participations = client.fetch_all_participations(limit=10)  # 테스트용 10명 제한
    print(f"Total participations: {len(participations)}")
    for p in participations[:10]:
        print(f"  {p['email']}: {p['event_name']} - {p['attendance_status']}")
