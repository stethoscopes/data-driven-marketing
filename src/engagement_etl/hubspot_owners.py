"""
HubSpot Owners API Client

HubSpot CRM에서 Owner (사용자) 데이터를 조회하고 변환합니다.
"""

import os
import logging
import time
from typing import Optional
from datetime import datetime

import requests

logger = logging.getLogger(__name__)


class HubSpotOwnersClient:
    """HubSpot Owners API 클라이언트"""

    OWNERS_URL = "https://api.hubapi.com/crm/v3/owners"

    def __init__(self, api_key: str = None):
        """
        HubSpot Owners 클라이언트 초기화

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

    def fetch_all_owners(self, include_archived: bool = False) -> list[dict]:
        """
        모든 Owner 조회

        Args:
            include_archived: 비활성화된 Owner도 포함할지 여부

        Returns:
            변환된 Owner 딕셔너리 리스트
        """
        all_owners = []
        after = None
        batch_count = 0

        logger.info(f"Fetching owners from HubSpot (include_archived={include_archived})")

        while True:
            params = {
                "limit": 100,
                "archived": str(include_archived).lower(),
            }
            if after:
                params["after"] = after

            try:
                response = requests.get(
                    self.OWNERS_URL,
                    headers=self.headers,
                    params=params,
                    timeout=30
                )
                response.raise_for_status()
                data = response.json()

                owners = data.get("results", [])
                batch_count += 1

                for owner in owners:
                    transformed = self._transform_owner(owner)
                    if transformed:
                        all_owners.append(transformed)

                # Pagination
                paging = data.get("paging", {})
                next_link = paging.get("next", {})
                after = next_link.get("after")

                if not after:
                    break

                time.sleep(0.1)  # Rate limiting

            except requests.exceptions.RequestException as e:
                logger.error(f"Failed to fetch owners: {e}")
                break

        logger.info(f"Fetched {len(all_owners)} owners in {batch_count} batches")
        return all_owners

    def fetch_owner_by_id(self, owner_id: str) -> Optional[dict]:
        """
        특정 Owner 조회

        Args:
            owner_id: HubSpot Owner ID

        Returns:
            변환된 Owner 딕셔너리 또는 None
        """
        try:
            response = requests.get(
                f"{self.OWNERS_URL}/{owner_id}",
                headers=self.headers,
                timeout=30
            )
            response.raise_for_status()
            owner = response.json()
            return self._transform_owner(owner)

        except requests.exceptions.RequestException as e:
            logger.error(f"Failed to fetch owner {owner_id}: {e}")
            return None

    def fetch_owners_by_ids(self, owner_ids: list[str]) -> list[dict]:
        """
        여러 Owner ID로 조회

        Args:
            owner_ids: HubSpot Owner ID 리스트

        Returns:
            변환된 Owner 딕셔너리 리스트
        """
        results = []
        for i, owner_id in enumerate(owner_ids):
            owner = self.fetch_owner_by_id(owner_id)
            if owner:
                results.append(owner)

            if (i + 1) % 10 == 0:
                logger.info(f"Fetched {i + 1}/{len(owner_ids)} owners")

            time.sleep(0.05)  # Rate limiting

        logger.info(f"Fetched {len(results)} owners from {len(owner_ids)} IDs")
        return results

    def _transform_owner(self, owner: dict) -> Optional[dict]:
        """
        HubSpot Owner를 내부 스키마로 변환

        Args:
            owner: HubSpot API 응답 데이터

        Returns:
            변환된 Owner 딕셔너리
        """
        owner_id = owner.get("id")
        if not owner_id:
            return None

        # Teams 정보 추출
        teams = owner.get("teams", [])
        teams_data = [
            {"id": t.get("id"), "name": t.get("name")}
            for t in teams
        ] if teams else None

        return {
            "owner_id": owner_id,
            "email": owner.get("email"),
            "firstname": owner.get("firstName"),
            "lastname": owner.get("lastName"),
            "user_id": str(owner.get("userId")) if owner.get("userId") else None,
            "teams": teams_data,
            "archived": owner.get("archived", False),
            "hubspot_created_at": owner.get("createdAt"),
            "hubspot_updated_at": owner.get("updatedAt"),
        }
