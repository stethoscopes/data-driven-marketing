"""
HubSpot Engagements API Client

HubSpot CRM에서 Sales Activities (Call, Meeting, Note, Email) 데이터를 조회하고 변환합니다.
"""

import os
import logging
import time
from typing import Optional
from datetime import datetime

import requests

logger = logging.getLogger(__name__)


class HubSpotEngagementsClient:
    """HubSpot Engagements (Sales Activities) API 클라이언트"""

    BASE_URL = "https://api.hubapi.com/crm/v3/objects"

    # 조회할 속성 목록 (실제 사용 중인 필드만)
    CALL_PROPERTIES = [
        "hs_timestamp",
        "hubspot_owner_id",
        "hs_call_status",
        "hs_call_title",
        "hs_call_body",
        "hs_createdate",
        "hs_lastmodifieddate",
    ]

    MEETING_PROPERTIES = [
        "hs_timestamp",
        "hubspot_owner_id",
        "hs_meeting_start_time",
        "hs_meeting_end_time",
        "hs_meeting_title",
        "hs_meeting_body",
        "hs_meeting_location",
        "hs_createdate",
        "hs_lastmodifieddate",
    ]

    NOTE_PROPERTIES = [
        "hs_timestamp",
        "hubspot_owner_id",
        "hs_note_body",
        "hs_createdate",
        "hs_lastmodifieddate",
    ]

    EMAIL_PROPERTIES = [
        "hs_timestamp",
        "hubspot_owner_id",
        "hs_email_direction",
        "hs_email_status",
        "hs_email_subject",
        "hs_email_text",
        "hs_email_html",
        "hs_email_from_email",
        "hs_email_to_email",
        "hs_email_from_firstname",
        "hs_email_from_lastname",
        "hs_attachment_ids",
        "hs_createdate",
        "hs_lastmodifieddate",
    ]

    def __init__(self, api_key: str = None):
        """
        HubSpot Engagements 클라이언트 초기화

        Args:
            api_key: HubSpot Private App 토큰. 없으면 환경변수에서 읽음.
        """
        self.api_key = api_key or os.getenv("HUBSPOT_API_KEY")
        if not self.api_key:
            raise ValueError("HubSpot API key is required. Set HUBSPOT_API_KEY environment variable.")

        self.headers = {
            "Authorization": f"Bearer {self.api_key}",
            "Content-Type": "application/json"
        }

    def _fetch_engagements(
        self,
        object_type: str,
        properties: list[str],
        updated_after: Optional[datetime] = None,
        limit: Optional[int] = None
    ) -> list[dict]:
        """
        공통 Engagement 조회 메서드

        Args:
            object_type: HubSpot 객체 타입 (calls, meetings, notes, emails)
            properties: 조회할 속성 목록
            updated_after: 이 시간 이후 수정된 데이터만 조회
            limit: 최대 조회 건수

        Returns:
            HubSpot API 응답 리스트 (raw)
        """
        url = f"{self.BASE_URL}/{object_type}"
        all_results = []
        after = None
        batch_count = 0

        logger.info(f"Fetching {object_type} from HubSpot" +
                   (f" (updated after {updated_after})" if updated_after else " (full sync)"))

        while True:
            params = {
                "limit": 100,
                "properties": ",".join(properties),
                "associations": "contacts,deals",
            }
            if after:
                params["after"] = after

            try:
                response = requests.get(url, headers=self.headers, params=params, timeout=30)
                response.raise_for_status()
                data = response.json()

                results = data.get("results", [])

                for item in results:
                    # 증분 필터링
                    if updated_after:
                        modified_str = item.get("properties", {}).get("hs_lastmodifieddate")
                        if modified_str:
                            try:
                                modified = datetime.fromisoformat(modified_str.replace("Z", "+00:00"))
                                if modified.replace(tzinfo=None) < updated_after:
                                    continue
                            except (ValueError, TypeError):
                                pass

                    all_results.append(item)

                batch_count += 1
                if batch_count % 10 == 0:
                    logger.info(f"Fetched {len(all_results)} {object_type} so far...")

                # 페이지네이션
                paging = data.get("paging", {})
                after = paging.get("next", {}).get("after")

                if not after:
                    break

                # Limit 도달 시 종료
                if limit and len(all_results) >= limit:
                    all_results = all_results[:limit]
                    break

                time.sleep(0.05)  # Rate limiting

            except requests.exceptions.RequestException as e:
                logger.error(f"Failed to fetch {object_type}: {e}")
                raise

        logger.info(f"Total {object_type} fetched: {len(all_results)}")
        return all_results

    def _extract_associations(self, item: dict) -> tuple[list[str], list[str]]:
        """
        Engagement에서 Contact, Deal associations 추출

        Args:
            item: HubSpot API 응답 객체

        Returns:
            (contact_ids, deal_ids) 튜플
        """
        associations = item.get("associations", {})

        contact_results = associations.get("contacts", {}).get("results", [])
        contact_ids = [assoc["id"] for assoc in contact_results]

        deal_results = associations.get("deals", {}).get("results", [])
        deal_ids = [assoc["id"] for assoc in deal_results]

        return contact_ids, deal_ids

    def _parse_datetime(self, value: Optional[str]) -> Optional[str]:
        """ISO datetime 문자열을 MySQL DATETIME 형식으로 변환"""
        if not value:
            return None
        try:
            dt = datetime.fromisoformat(value.replace("Z", "+00:00"))
            return dt.strftime("%Y-%m-%d %H:%M:%S")
        except (ValueError, TypeError):
            return None

    # ========== Calls ==========

    def fetch_all_calls(
        self,
        updated_after: Optional[datetime] = None,
        limit: Optional[int] = None
    ) -> list[dict]:
        """모든 Call 조회 및 변환"""
        raw_results = self._fetch_engagements("calls", self.CALL_PROPERTIES, updated_after, limit)
        return [self._transform_call(item) for item in raw_results]

    def _transform_call(self, item: dict) -> dict:
        """Call을 DB 스키마에 맞게 변환"""
        props = item.get("properties", {})
        contact_ids, deal_ids = self._extract_associations(item)

        return {
            "call_id": item["id"],
            "hubspot_owner_id": props.get("hubspot_owner_id"),
            "call_timestamp": self._parse_datetime(props.get("hs_timestamp")),
            "call_status": props.get("hs_call_status"),
            "call_title": props.get("hs_call_title"),
            "call_body": props.get("hs_call_body"),
            "contact_ids": contact_ids if contact_ids else None,
            "deal_ids": deal_ids if deal_ids else None,
            "hubspot_created_at": self._parse_datetime(props.get("hs_createdate")),
            "hubspot_updated_at": self._parse_datetime(props.get("hs_lastmodifieddate")),
        }

    # ========== Meetings ==========

    def fetch_all_meetings(
        self,
        updated_after: Optional[datetime] = None,
        limit: Optional[int] = None
    ) -> list[dict]:
        """모든 Meeting 조회 및 변환"""
        raw_results = self._fetch_engagements("meetings", self.MEETING_PROPERTIES, updated_after, limit)
        return [self._transform_meeting(item) for item in raw_results]

    def _transform_meeting(self, item: dict) -> dict:
        """Meeting을 DB 스키마에 맞게 변환"""
        props = item.get("properties", {})
        contact_ids, deal_ids = self._extract_associations(item)

        return {
            "meeting_id": item["id"],
            "hubspot_owner_id": props.get("hubspot_owner_id"),
            "meeting_timestamp": self._parse_datetime(props.get("hs_timestamp")),
            "meeting_start_time": self._parse_datetime(props.get("hs_meeting_start_time")),
            "meeting_end_time": self._parse_datetime(props.get("hs_meeting_end_time")),
            "meeting_title": props.get("hs_meeting_title"),
            "meeting_body": props.get("hs_meeting_body"),
            "meeting_location": props.get("hs_meeting_location"),
            "contact_ids": contact_ids if contact_ids else None,
            "deal_ids": deal_ids if deal_ids else None,
            "hubspot_created_at": self._parse_datetime(props.get("hs_createdate")),
            "hubspot_updated_at": self._parse_datetime(props.get("hs_lastmodifieddate")),
        }

    # ========== Notes ==========

    def fetch_all_notes(
        self,
        updated_after: Optional[datetime] = None,
        limit: Optional[int] = None
    ) -> list[dict]:
        """모든 Note 조회 및 변환"""
        raw_results = self._fetch_engagements("notes", self.NOTE_PROPERTIES, updated_after, limit)
        return [self._transform_note(item) for item in raw_results]

    def _transform_note(self, item: dict) -> dict:
        """Note를 DB 스키마에 맞게 변환"""
        props = item.get("properties", {})
        contact_ids, deal_ids = self._extract_associations(item)

        return {
            "note_id": item["id"],
            "hubspot_owner_id": props.get("hubspot_owner_id"),
            "note_timestamp": self._parse_datetime(props.get("hs_timestamp")),
            "note_body": props.get("hs_note_body"),
            "contact_ids": contact_ids if contact_ids else None,
            "deal_ids": deal_ids if deal_ids else None,
            "hubspot_created_at": self._parse_datetime(props.get("hs_createdate")),
            "hubspot_updated_at": self._parse_datetime(props.get("hs_lastmodifieddate")),
        }

    # ========== Emails ==========

    def fetch_all_emails(
        self,
        updated_after: Optional[datetime] = None,
        limit: Optional[int] = None
    ) -> list[dict]:
        """모든 Email 조회 및 변환"""
        raw_results = self._fetch_engagements("emails", self.EMAIL_PROPERTIES, updated_after, limit)
        return [self._transform_email(item) for item in raw_results]

    def _transform_email(self, item: dict) -> dict:
        """Email을 DB 스키마에 맞게 변환"""
        props = item.get("properties", {})
        contact_ids, deal_ids = self._extract_associations(item)

        # attachment_ids 파싱 (세미콜론 구분)
        attachment_ids = None
        if props.get("hs_attachment_ids"):
            attachment_ids = props.get("hs_attachment_ids").split(";")

        return {
            "email_id": item["id"],
            "hubspot_owner_id": props.get("hubspot_owner_id"),
            "email_timestamp": self._parse_datetime(props.get("hs_timestamp")),
            "email_direction": props.get("hs_email_direction"),
            "email_status": props.get("hs_email_status"),
            "email_subject": props.get("hs_email_subject"),
            "email_text": props.get("hs_email_text"),
            "email_html": props.get("hs_email_html"),
            "from_email": props.get("hs_email_from_email"),
            "to_email": props.get("hs_email_to_email"),
            "from_firstname": props.get("hs_email_from_firstname"),
            "from_lastname": props.get("hs_email_from_lastname"),
            "attachment_ids": attachment_ids,
            "contact_ids": contact_ids if contact_ids else None,
            "deal_ids": deal_ids if deal_ids else None,
            "hubspot_created_at": self._parse_datetime(props.get("hs_createdate")),
            "hubspot_updated_at": self._parse_datetime(props.get("hs_lastmodifieddate")),
        }
