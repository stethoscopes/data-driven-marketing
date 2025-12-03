"""
HubSpot Events API v3 Client
Fetches behavioral events (page views, form submissions) from HubSpot.

Note: Events API requires objectId, so we first search for contacts
with recent activity, then fetch events per contact.
"""

import os
import logging
from typing import Optional
from datetime import datetime

import requests

from src.engagement_etl.utm_parser import extract_utm_params

logger = logging.getLogger(__name__)

# Event type mapping from HubSpot to our schema
EVENT_TYPE_MAP = {
    "e_visited_page": "page_view",
    "e_form_submission_v2": "form_submit",
}


class HubSpotEventsClient:
    """HubSpot Events API v3 Client for behavioral events"""

    EVENTS_URL = "https://api.hubapi.com/events/v3/events"
    CONTACTS_SEARCH_URL = "https://api.hubapi.com/crm/v3/objects/contacts/search"
    FORMS_API_URL = "https://api.hubapi.com/marketing/v3/forms"

    def __init__(self, api_key: str = None):
        """
        Initialize the HubSpot Events client.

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

    def fetch_page_views(self, occurred_after: Optional[str] = None) -> list[dict]:
        """
        Fetch page view events from HubSpot.

        Args:
            occurred_after: ISO 8601 datetime string for incremental sync

        Returns:
            List of transformed page view events
        """
        return self._fetch_all_events("e_visited_page", occurred_after)

    def fetch_form_submissions(self, occurred_after: Optional[str] = None) -> list[dict]:
        """
        Fetch form submission events from HubSpot.

        Args:
            occurred_after: ISO 8601 datetime string for incremental sync

        Returns:
            List of transformed form submission events
        """
        return self._fetch_all_events("e_form_submission_v2", occurred_after)

    def _fetch_all_events(self, event_type: str, occurred_after: Optional[str] = None) -> list[dict]:
        """
        Fetch events by first finding contacts with recent activity,
        then fetching events for each contact.

        Args:
            event_type: HubSpot event type (e_visited_page, e_form_submission_v2)
            occurred_after: ISO 8601 datetime string for filtering

        Returns:
            List of transformed event dictionaries
        """
        # Step 1: Find contacts with recent last_event_date
        contacts = self._search_contacts_with_recent_activity(occurred_after)
        logger.info(f"Found {len(contacts)} contacts with recent activity")

        if not contacts:
            return []

        # Step 2: Fetch events for each contact
        all_events = []
        for i, contact in enumerate(contacts):
            contact_id = contact["id"]
            events = self._fetch_events_for_contact(contact_id, event_type, occurred_after)

            # Add contact info to events
            props = contact.get("properties", {})
            for event in events:
                event["email"] = props.get("email")
                event["firstname"] = props.get("firstname")
                event["lastname"] = props.get("lastname")
                event["company"] = props.get("company")
                event["job_title"] = props.get("jobtitle")

            all_events.extend(events)

            if (i + 1) % 50 == 0:
                logger.info(f"Processed {i + 1}/{len(contacts)} contacts, {len(all_events)} events so far")

        logger.info(f"Fetched {len(all_events)} {event_type} events from {len(contacts)} contacts")
        return all_events

    def _search_contacts_with_recent_activity(self, occurred_after: Optional[str] = None) -> list[dict]:
        """
        Search for contacts that have recent last_event_date.

        Args:
            occurred_after: ISO 8601 datetime string for filtering

        Returns:
            List of contact dictionaries with id and properties
        """
        filters = []

        # Filter by last_event_date if provided
        if occurred_after:
            # Convert ISO string to Unix timestamp in milliseconds for HubSpot
            try:
                filter_date = occurred_after.split("T")[0]
                # Parse date and convert to midnight UTC timestamp in milliseconds
                from datetime import datetime as dt
                date_obj = dt.strptime(filter_date, "%Y-%m-%d")
                timestamp_ms = int(date_obj.timestamp() * 1000)
                filters.append({
                    "propertyName": "last_event_date",
                    "operator": "GTE",
                    "value": str(timestamp_ms)
                })
            except Exception as e:
                logger.warning(f"Failed to parse occurred_after date: {e}")
                # Fall back to has property filter
                filters.append({
                    "propertyName": "last_event_date",
                    "operator": "HAS_PROPERTY"
                })
        else:
            # Full sync - get all contacts with last_event_date
            filters.append({
                "propertyName": "last_event_date",
                "operator": "HAS_PROPERTY"
            })

        all_contacts = []
        after = None

        while True:
            body = {
                "filterGroups": [{"filters": filters}],
                "properties": ["email", "firstname", "lastname", "company", "jobtitle", "last_event_date"],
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

                # Handle pagination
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
        contact_id: str,
        event_type: str,
        occurred_after: Optional[str] = None
    ) -> list[dict]:
        """
        Fetch events for a specific contact.

        Args:
            contact_id: HubSpot contact ID
            event_type: Event type to fetch
            occurred_after: ISO 8601 datetime for filtering

        Returns:
            List of transformed events
        """
        params = {
            "objectType": "contact",
            "objectId": contact_id,
            "eventType": event_type,
        }

        if occurred_after:
            # Convert ISO string to Unix timestamp in milliseconds for HubSpot API
            try:
                from datetime import datetime as dt
                # Handle both formats: with and without microseconds
                dt_obj = dt.fromisoformat(occurred_after.replace("Z", "+00:00"))
                params["occurredAfter"] = int(dt_obj.timestamp() * 1000)
            except Exception:
                # Fallback to original string
                params["occurredAfter"] = occurred_after

        all_events = []
        url = self.EVENTS_URL

        while True:
            try:
                response = requests.get(url, headers=self.headers, params=params)
                response.raise_for_status()
                data = response.json()

                results = data.get("results", [])
                for event in results:
                    transformed = self._transform_event(event)
                    if transformed:
                        all_events.append(transformed)

                # Handle pagination
                paging = data.get("paging", {})
                next_page = paging.get("next", {})
                url = next_page.get("link")

                if not url:
                    break

                # Clear params for next page (link already includes them)
                params = {}

            except requests.exceptions.RequestException as e:
                logger.error(f"Events fetch failed for contact {contact_id}: {e}")
                # Continue with other contacts
                break

        return all_events

    def _transform_event(self, event: dict) -> Optional[dict]:
        """
        Transform HubSpot event to our schema.

        Args:
            event: Raw HubSpot event data

        Returns:
            Transformed event dictionary or None if invalid
        """
        event_type = event.get("eventType")
        object_id = event.get("objectId")

        if not object_id:
            logger.warning(f"Event missing objectId: {event.get('id')}")
            return None

        properties = event.get("properties", {})

        # Extract URL for content_id mapping
        url = None
        if event_type == "e_visited_page":
            url = properties.get("hs_page_url")
        elif event_type == "e_form_submission_v2":
            url = properties.get("hs_page_url") or properties.get("hs_form_page_url")

        # Extract UTM parameters from URL
        utm_data = extract_utm_params(url)

        return {
            "hubspot_event_id": event.get("id"),
            "lead_id": str(object_id),
            "event_type": EVENT_TYPE_MAP.get(event_type, event_type),
            "event_timestamp": event.get("occurredAt"),
            "url": url,
            "properties": properties,
            "page_url": utm_data.get("page_url"),
            "utm_source": utm_data.get("utm_source"),
            "utm_medium": utm_data.get("utm_medium"),
            "utm_campaign": utm_data.get("utm_campaign"),
            "utm_content": utm_data.get("utm_content"),
            "utm_term": utm_data.get("utm_term"),
            "_meta": {
                "original_event_type": event_type,
                "object_type": event.get("objectType"),
            }
        }

    def get_form_details(self, form_id: str) -> Optional[dict]:
        """
        Fetch form details from HubSpot Forms API.

        Args:
            form_id: HubSpot Form GUID

        Returns:
            Dictionary with form details or None if not found
        """
        try:
            url = f"{self.FORMS_API_URL}/{form_id}"
            response = requests.get(url, headers=self.headers)
            response.raise_for_status()
            form_data = response.json()

            return {
                "form_id": form_data.get("id"),
                "name": form_data.get("name"),
                "form_type": form_data.get("formType"),
                "created_at_hubspot": form_data.get("createdAt"),
                "updated_at_hubspot": form_data.get("updatedAt"),
                "archived": form_data.get("archived", False),
                "field_groups": form_data.get("fieldGroups"),
            }

        except requests.exceptions.RequestException as e:
            logger.error(f"Failed to fetch form details for {form_id}: {e}")
            return None

    def get_multiple_form_details(self, form_ids: list[str]) -> list[dict]:
        """
        Fetch details for multiple forms.

        Args:
            form_ids: List of HubSpot Form GUIDs

        Returns:
            List of form detail dictionaries
        """
        results = []
        for i, form_id in enumerate(form_ids):
            details = self.get_form_details(form_id)
            if details:
                results.append(details)

            if (i + 1) % 20 == 0:
                logger.info(f"Fetched {i + 1}/{len(form_ids)} form details")

        logger.info(f"Fetched {len(results)} form details from {len(form_ids)} IDs")
        return results
