"""
HubSpot Marketing Campaigns API Client
Fetches campaign details to derive funnel_stage from campaign names.

Campaign naming convention: [에이치닷 MKT] {FUNNEL_STAGE} 캠페인
Examples:
    - [에이치닷 MKT] TOFU 캠페인
    - [에이치닷 MKT] MOFU 캠페인
    - [에이치닷 MKT] BOFU 캠페인
"""

import os
import re
import logging
from typing import Optional
from functools import lru_cache

import requests

logger = logging.getLogger(__name__)


class HubSpotCampaignClient:
    """Client for HubSpot Marketing Campaigns API"""

    BASE_URL = "https://api.hubapi.com/marketing/v3/campaigns"

    # Valid funnel stages
    FUNNEL_STAGES = {"TOFU", "MOFU", "BOFU"}

    # Regex pattern to extract funnel stage from campaign name
    # Matches: [에이치닷 MKT] TOFU 캠페인, TOFU Campaign, etc.
    FUNNEL_PATTERN = re.compile(r"\b(TOFU|MOFU|BOFU)\b", re.IGNORECASE)

    def __init__(self, api_key: str = None):
        """
        Initialize the HubSpot Campaign client.

        Args:
            api_key: HubSpot Private App token. If not provided, reads from HUBSPOT_API_KEY env var.
        """
        self.api_key = api_key or os.getenv("HUBSPOT_API_KEY")
        if not self.api_key:
            raise ValueError("HubSpot API key is required. Set HUBSPOT_API_KEY environment variable.")

        self.headers = {
            "Authorization": f"Bearer {self.api_key}",
            "Content-Type": "application/json"
        }

        # Cache for campaign lookups (campaign_id -> funnel_stage)
        self._campaign_cache: dict[str, Optional[str]] = {}

    def get_campaign(self, campaign_id: str) -> Optional[dict]:
        """
        Fetch campaign details from HubSpot.

        Args:
            campaign_id: HubSpot campaign UUID

        Returns:
            Campaign dictionary with hs_name property, or None if not found
        """
        if not campaign_id:
            return None

        try:
            url = f"{self.BASE_URL}/{campaign_id}"
            params = {"properties": "hs_name"}

            response = requests.get(url, headers=self.headers, params=params, timeout=30)

            if response.status_code == 404:
                logger.warning(f"Campaign not found: {campaign_id}")
                return None

            response.raise_for_status()
            return response.json()

        except requests.exceptions.RequestException as e:
            logger.error(f"Failed to fetch campaign {campaign_id}: {e}")
            return None

    def get_campaign_name(self, campaign_id: str) -> Optional[str]:
        """
        Get campaign name by ID.

        Args:
            campaign_id: HubSpot campaign UUID

        Returns:
            Campaign name (hs_name) or None if not found
        """
        campaign = self.get_campaign(campaign_id)
        if campaign:
            return campaign.get("properties", {}).get("hs_name")
        return None

    def parse_funnel_stage(self, campaign_name: str) -> Optional[str]:
        """
        Parse funnel stage from campaign name.

        Args:
            campaign_name: Campaign name string (e.g., "[에이치닷 MKT] TOFU 캠페인")

        Returns:
            Funnel stage (TOFU, MOFU, BOFU) or None if not found
        """
        if not campaign_name:
            return None

        match = self.FUNNEL_PATTERN.search(campaign_name)
        if match:
            stage = match.group(1).upper()
            return stage if stage in self.FUNNEL_STAGES else None

        return None

    def get_funnel_stage(self, campaign_id: str) -> Optional[str]:
        """
        Get funnel stage for a campaign, with caching.

        Args:
            campaign_id: HubSpot campaign UUID

        Returns:
            Funnel stage (TOFU, MOFU, BOFU) or None if not determinable
        """
        if not campaign_id:
            return None

        # Check cache first
        if campaign_id in self._campaign_cache:
            return self._campaign_cache[campaign_id]

        # Fetch and parse
        campaign_name = self.get_campaign_name(campaign_id)
        funnel_stage = self.parse_funnel_stage(campaign_name) if campaign_name else None

        # Cache the result
        self._campaign_cache[campaign_id] = funnel_stage

        if funnel_stage:
            logger.debug(f"Campaign {campaign_id}: {campaign_name} -> {funnel_stage}")
        else:
            logger.warning(f"Could not determine funnel stage for campaign: {campaign_id} ({campaign_name})")

        return funnel_stage

    def get_funnel_stages_batch(self, campaign_ids: list[str]) -> dict[str, Optional[str]]:
        """
        Get funnel stages for multiple campaigns.

        Args:
            campaign_ids: List of HubSpot campaign UUIDs

        Returns:
            Dictionary mapping campaign_id to funnel_stage
        """
        result = {}
        unique_ids = set(campaign_ids) - {None, ""}

        for campaign_id in unique_ids:
            result[campaign_id] = self.get_funnel_stage(campaign_id)

        return result

    def clear_cache(self):
        """Clear the campaign cache."""
        self._campaign_cache.clear()
