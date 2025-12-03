"""
HubSpot Email Events API v1 Client
Fetches email engagement events (opens, clicks) from HubSpot.
"""

import os
import logging
from typing import Optional

import requests

logger = logging.getLogger(__name__)

# Event type mapping from HubSpot to our schema
EMAIL_EVENT_TYPE_MAP = {
    "OPEN": "email_open",
    "CLICK": "email_click",
}


class HubSpotEmailClient:
    """HubSpot Email Events API v1 Client"""

    BASE_URL = "https://api.hubapi.com/email/public/v1/events"
    CONTACTS_SEARCH_URL = "https://api.hubapi.com/crm/v3/objects/contacts/search"
    CAMPAIGN_API_URL = "https://api.hubapi.com/email/public/v1/campaigns"
    MARKETING_EMAIL_API_URL = "https://api.hubapi.com/marketing-emails/v1/emails"

    def __init__(self, api_key: str = None):
        """
        Initialize the HubSpot Email Events client.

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

    def fetch_all_email_events(
        self,
        start_timestamp_ms: Optional[int] = None
    ) -> list[dict]:
        """
        Fetch all email events (opens and clicks) for contacts with recent activity.
        Uses contact-based approach to avoid separate email->contact lookup.

        Args:
            start_timestamp_ms: Start timestamp in milliseconds for incremental sync

        Returns:
            List of transformed email events with lead_id populated
        """
        # Step 1: Find contacts with recent activity
        contacts = self._search_contacts_with_recent_activity(start_timestamp_ms)
        logger.info(f"Found {len(contacts)} contacts for email events")

        if not contacts:
            return []

        # Step 2: Fetch email events for each contact
        all_events = []
        for i, contact in enumerate(contacts):
            contact_id = contact["id"]
            props = contact.get("properties", {})
            email = props.get("email")

            if not email:
                continue

            # Fetch OPEN and CLICK events for this contact
            for event_type in ["OPEN", "CLICK"]:
                events = self._fetch_events_for_contact(
                    email=email,
                    contact_id=contact_id,
                    event_type=event_type,
                    start_timestamp_ms=start_timestamp_ms
                )
                # Add contact info to events
                for event in events:
                    event["firstname"] = props.get("firstname")
                    event["lastname"] = props.get("lastname")
                    event["company"] = props.get("company")
                    event["job_title"] = props.get("jobtitle")
                all_events.extend(events)

            if (i + 1) % 50 == 0:
                logger.info(f"Processed {i + 1}/{len(contacts)} contacts, {len(all_events)} email events so far")

        logger.info(f"Fetched {len(all_events)} total email events from {len(contacts)} contacts")
        return all_events

    def _search_contacts_with_recent_activity(
        self,
        start_timestamp_ms: Optional[int] = None
    ) -> list[dict]:
        """
        Search for contacts that have recent last_event_date.

        Args:
            start_timestamp_ms: Start timestamp in milliseconds for filtering

        Returns:
            List of contact dictionaries with id and properties
        """
        filters = []

        if start_timestamp_ms:
            filters.append({
                "propertyName": "last_event_date",
                "operator": "GTE",
                "value": str(start_timestamp_ms)
            })
        else:
            filters.append({
                "propertyName": "last_event_date",
                "operator": "HAS_PROPERTY"
            })

        all_contacts = []
        after = None

        while True:
            body = {
                "filterGroups": [{"filters": filters}],
                "properties": ["email", "firstname", "lastname", "company", "jobtitle"],
                "limit": 100,
            }

            if after:
                body["after"] = after

            try:
                response = requests.post(
                    self.CONTACTS_SEARCH_URL,
                    headers=self.headers,
                    json=body
                )
                response.raise_for_status()
                data = response.json()

                results = data.get("results", [])
                all_contacts.extend(results)

                paging = data.get("paging", {})
                next_page = paging.get("next", {})
                after = next_page.get("after")

                if not after:
                    break

            except requests.exceptions.RequestException as e:
                logger.error(f"Contact search failed: {e}")
                raise

        return all_contacts

    def _fetch_events_for_contact(
        self,
        email: str,
        contact_id: str,
        event_type: str,
        start_timestamp_ms: Optional[int] = None
    ) -> list[dict]:
        """
        Fetch email events for a specific contact by recipient email.

        Args:
            email: Contact's email address
            contact_id: HubSpot contact ID
            event_type: Event type (OPEN, CLICK)
            start_timestamp_ms: Start timestamp in milliseconds

        Returns:
            List of transformed events with lead_id populated
        """
        params = {
            "recipient": email,
            "eventType": event_type,
            "limit": 1000,
        }

        if start_timestamp_ms:
            params["startTimestamp"] = start_timestamp_ms

        all_events = []
        has_more = True
        offset = None

        while has_more:
            try:
                if offset:
                    params["offset"] = offset

                response = requests.get(self.BASE_URL, params=params, headers=self.headers)
                response.raise_for_status()
                data = response.json()

                events = data.get("events", [])
                for event in events:
                    transformed = self._transform_email_event(event, contact_id)
                    if transformed:
                        all_events.append(transformed)

                has_more = data.get("hasMore", False)
                offset = data.get("offset")

            except requests.exceptions.RequestException as e:
                logger.error(f"Email events fetch failed for {email}: {e}")
                break

        return all_events

    def _transform_email_event(self, event: dict, contact_id: str) -> Optional[dict]:
        """
        Transform HubSpot email event to our schema.

        Args:
            event: Raw HubSpot email event data
            contact_id: HubSpot contact ID (already known)

        Returns:
            Transformed event dictionary or None if invalid
        """
        event_type = event.get("type")
        recipient = event.get("recipient")
        created = event.get("created")

        if not recipient:
            logger.warning(f"Email event missing recipient: {event.get('id')}")
            return None

        # Skip filtered events (bot detection)
        if event.get("filteredEvent"):
            logger.debug(f"Skipping filtered event: {event.get('id')}")
            return None

        # Generate unique event ID for email events
        # Format: {type}_{recipient_hash}_{created}
        hubspot_event_id = f"{event_type}_{hash(recipient) % 10**8}_{created}"

        # Extract URL for clicks
        url = event.get("url") if event_type == "CLICK" else None

        # Build properties
        properties = {
            "recipient": recipient,
            "email_campaign_id": event.get("emailCampaignId"),
            "portal_id": event.get("portalId"),
            "app_id": event.get("appId"),
        }

        if url:
            properties["clicked_url"] = url
        if event.get("linkId"):
            properties["link_id"] = event.get("linkId")

        return {
            "hubspot_event_id": hubspot_event_id,
            "email": recipient,
            "lead_id": contact_id,  # Already known from contact search
            "event_type": EMAIL_EVENT_TYPE_MAP.get(event_type, event_type.lower()),
            "event_timestamp_ms": created,
            "url": url,
            "properties": properties,
            "_meta": {
                "original_event_type": event_type,
            }
        }

    def get_email_campaign_details(self, campaign_id: int) -> Optional[dict]:
        """
        Fetch email campaign details including subject, name, and HTML body.

        Args:
            campaign_id: HubSpot email campaign ID

        Returns:
            Dictionary with campaign details or None if not found
        """
        try:
            # Step 1: Get campaign metadata from Campaign API
            campaign_url = f"{self.CAMPAIGN_API_URL}/{campaign_id}"
            response = requests.get(campaign_url, headers=self.headers)
            response.raise_for_status()
            campaign_data = response.json()

            content_id = campaign_data.get("contentId")
            result = {
                "email_campaign_id": campaign_id,
                "content_id": content_id,
                "name": campaign_data.get("name"),
                "subject": campaign_data.get("subject"),
                "email_type": campaign_data.get("type"),
                "counters": campaign_data.get("counters"),
            }

            # Step 2: Get email content (including HTML body) from Marketing Email API
            if content_id:
                email_url = f"{self.MARKETING_EMAIL_API_URL}/{content_id}"
                email_response = requests.get(email_url, headers=self.headers)

                if email_response.status_code == 200:
                    email_data = email_response.json()
                    result["campaign_name"] = email_data.get("campaignName")
                    result["webversion_url"] = email_data.get("publishedUrl")

                    # Extract HTML body from widgets
                    html_body = self._extract_html_body(email_data)
                    result["html_body"] = html_body
                else:
                    logger.warning(f"Failed to fetch email content for content_id {content_id}: {email_response.status_code}")

            return result

        except requests.exceptions.RequestException as e:
            logger.error(f"Failed to fetch campaign details for {campaign_id}: {e}")
            return None

    def _extract_html_body(self, email_data: dict) -> Optional[str]:
        """
        Extract HTML body from email content widgets.
        Combines HTML from all widgets with content.

        Args:
            email_data: Marketing Email API response

        Returns:
            HTML body string or None
        """
        # Widgets are at top level, not inside 'content'
        widgets = email_data.get("widgets", {})

        if not widgets:
            return None

        # Collect HTML from all widgets that have body.html
        html_parts = []
        for widget_id, widget in widgets.items():
            body = widget.get("body", {})
            if isinstance(body, dict):
                html = body.get("html", "")
                if html:
                    html_parts.append(html)

        return "\n".join(html_parts) if html_parts else None

    def get_multiple_campaign_details(self, campaign_ids: list[int]) -> list[dict]:
        """
        Fetch details for multiple email campaigns.

        Args:
            campaign_ids: List of HubSpot email campaign IDs

        Returns:
            List of campaign detail dictionaries
        """
        results = []
        for i, campaign_id in enumerate(campaign_ids):
            details = self.get_email_campaign_details(campaign_id)
            if details:
                results.append(details)

            if (i + 1) % 20 == 0:
                logger.info(f"Fetched {i + 1}/{len(campaign_ids)} campaign details")

        logger.info(f"Fetched {len(results)} campaign details from {len(campaign_ids)} IDs")
        return results
