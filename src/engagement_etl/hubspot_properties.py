"""
HubSpot Properties API Client
Fetches all properties for Company, Deal, and Contact objects.
Used to identify custom fields available for data mapping.
"""

import os
import json
import logging
from typing import Optional
from datetime import datetime

import requests
from dotenv import load_dotenv

load_dotenv()

logger = logging.getLogger(__name__)

# Configure logging
logging.basicConfig(
    level=logging.INFO,
    format='%(asctime)s - %(name)s - %(levelname)s - %(message)s'
)


class HubSpotPropertiesClient:
    """Client for HubSpot CRM Properties API"""

    BASE_URL = "https://api.hubapi.com/crm/v3/properties"

    def __init__(self, api_key: str = None):
        self.api_key = api_key or os.getenv("HUBSPOT_API_KEY")
        if not self.api_key:
            raise ValueError("HubSpot API key is required. Set HUBSPOT_API_KEY environment variable.")

        self.headers = {
            "Authorization": f"Bearer {self.api_key}",
            "Content-Type": "application/json"
        }

    def get_properties(self, object_type: str) -> list[dict]:
        """
        Fetch all properties for a given object type.

        Args:
            object_type: One of 'companies', 'deals', 'contacts'

        Returns:
            List of property definitions
        """
        url = f"{self.BASE_URL}/{object_type}"

        try:
            logger.info(f"Fetching properties for {object_type}...")
            response = requests.get(url, headers=self.headers)
            response.raise_for_status()
            data = response.json()

            properties = data.get("results", [])
            logger.info(f"Found {len(properties)} properties for {object_type}")
            return properties

        except requests.exceptions.RequestException as e:
            logger.error(f"API request failed: {e}")
            raise

    def search_properties(
        self,
        object_type: str,
        keywords: list[str],
        include_hidden: bool = False
    ) -> list[dict]:
        """
        Search properties by keywords in name, label, or description.

        Args:
            object_type: One of 'companies', 'deals', 'contacts'
            keywords: List of keywords to search for
            include_hidden: Include hidden properties

        Returns:
            Filtered list of property definitions
        """
        all_properties = self.get_properties(object_type)

        matched = []
        for prop in all_properties:
            if not include_hidden and prop.get("hidden", False):
                continue

            # Search in name, label, and description
            name = prop.get("name", "").lower()
            label = prop.get("label", "").lower()
            description = prop.get("description", "").lower()
            group_name = prop.get("groupName", "").lower()

            search_text = f"{name} {label} {description} {group_name}"

            for keyword in keywords:
                if keyword.lower() in search_text:
                    matched.append(prop)
                    break

        return matched

    def get_property_summary(self, object_type: str) -> dict:
        """
        Get a summary of properties organized by group.

        Args:
            object_type: One of 'companies', 'deals', 'contacts'

        Returns:
            Dictionary with groups as keys and property lists as values
        """
        properties = self.get_properties(object_type)

        # Organize by group
        groups = {}
        for prop in properties:
            group = prop.get("groupName", "ungrouped")
            if group not in groups:
                groups[group] = []
            groups[group].append({
                "name": prop.get("name"),
                "label": prop.get("label"),
                "type": prop.get("type"),
                "fieldType": prop.get("fieldType"),
                "description": prop.get("description", "")[:100],
                "options": [opt.get("label") for opt in prop.get("options", [])][:5]
            })

        return groups


def analyze_properties_for_sales_aggregate():
    """
    Analyze HubSpot properties to find fields matching sales_aggregate sheet.

    Returns findings for:
    - Company: 구분, 제품사용
    - Deal: probability, custom stages
    - Contact: 에이치닷 관련 필드
    """
    client = HubSpotPropertiesClient()

    results = {
        "timestamp": datetime.now().isoformat(),
        "companies": {},
        "deals": {},
        "contacts": {}
    }

    # Keywords to search for sales_aggregate fields
    company_keywords = [
        "segment", "구분", "type", "category", "분류",
        "product", "제품", "service", "서비스",
        "industry", "산업", "업종"
    ]

    deal_keywords = [
        "probability", "확률", "가능성",
        "stage", "단계", "status", "상태",
        "product", "제품", "line"
    ]

    contact_keywords = [
        "에이치닷", "hdot", "h.dot",
        "trust", "신뢰", "score", "점수",
        "engagement", "참여"
    ]

    # Search Company properties
    print("\n" + "=" * 60)
    print("COMPANY PROPERTIES ANALYSIS")
    print("=" * 60)

    company_matches = client.search_properties("companies", company_keywords)
    results["companies"]["matches"] = []

    for prop in company_matches:
        info = {
            "name": prop.get("name"),
            "label": prop.get("label"),
            "type": prop.get("type"),
            "description": prop.get("description", ""),
            "options": [opt.get("label") for opt in prop.get("options", [])]
        }
        results["companies"]["matches"].append(info)
        print(f"\n[{prop.get('name')}]")
        print(f"  Label: {prop.get('label')}")
        print(f"  Type: {prop.get('type')}")
        if info["options"]:
            print(f"  Options: {', '.join(info['options'][:10])}")

    # Get all custom properties for Company
    all_company_props = client.get_properties("companies")
    custom_company = [p for p in all_company_props if not p.get("hubspotDefined", True)]
    results["companies"]["custom_count"] = len(custom_company)
    results["companies"]["custom_properties"] = [
        {"name": p.get("name"), "label": p.get("label"), "type": p.get("type")}
        for p in custom_company
    ]

    print(f"\n[커스텀 필드 총 {len(custom_company)}개]")
    for prop in custom_company[:20]:
        print(f"  - {prop.get('name')}: {prop.get('label')}")

    # Search Deal properties
    print("\n" + "=" * 60)
    print("DEAL PROPERTIES ANALYSIS")
    print("=" * 60)

    deal_matches = client.search_properties("deals", deal_keywords)
    results["deals"]["matches"] = []

    for prop in deal_matches:
        info = {
            "name": prop.get("name"),
            "label": prop.get("label"),
            "type": prop.get("type"),
            "description": prop.get("description", ""),
            "options": [opt.get("label") for opt in prop.get("options", [])]
        }
        results["deals"]["matches"].append(info)
        print(f"\n[{prop.get('name')}]")
        print(f"  Label: {prop.get('label')}")
        print(f"  Type: {prop.get('type')}")
        if info["options"]:
            print(f"  Options: {', '.join(info['options'][:10])}")

    # Get all custom properties for Deal
    all_deal_props = client.get_properties("deals")
    custom_deal = [p for p in all_deal_props if not p.get("hubspotDefined", True)]
    results["deals"]["custom_count"] = len(custom_deal)
    results["deals"]["custom_properties"] = [
        {"name": p.get("name"), "label": p.get("label"), "type": p.get("type")}
        for p in custom_deal
    ]

    print(f"\n[커스텀 필드 총 {len(custom_deal)}개]")
    for prop in custom_deal[:20]:
        print(f"  - {prop.get('name')}: {prop.get('label')}")

    # Search Contact properties
    print("\n" + "=" * 60)
    print("CONTACT PROPERTIES ANALYSIS")
    print("=" * 60)

    contact_matches = client.search_properties("contacts", contact_keywords)
    results["contacts"]["matches"] = []

    for prop in contact_matches:
        info = {
            "name": prop.get("name"),
            "label": prop.get("label"),
            "type": prop.get("type"),
            "description": prop.get("description", ""),
            "options": [opt.get("label") for opt in prop.get("options", [])]
        }
        results["contacts"]["matches"].append(info)
        print(f"\n[{prop.get('name')}]")
        print(f"  Label: {prop.get('label')}")
        print(f"  Type: {prop.get('type')}")
        if info["options"]:
            print(f"  Options: {', '.join(info['options'][:10])}")

    # Get all custom properties for Contact
    all_contact_props = client.get_properties("contacts")
    custom_contact = [p for p in all_contact_props if not p.get("hubspotDefined", True)]
    results["contacts"]["custom_count"] = len(custom_contact)
    results["contacts"]["custom_properties"] = [
        {"name": p.get("name"), "label": p.get("label"), "type": p.get("type")}
        for p in custom_contact
    ]

    print(f"\n[커스텀 필드 총 {len(custom_contact)}개]")
    for prop in custom_contact[:20]:
        print(f"  - {prop.get('name')}: {prop.get('label')}")

    # Summary
    print("\n" + "=" * 60)
    print("SUMMARY")
    print("=" * 60)
    print(f"Company: {len(company_matches)} matches, {len(custom_company)} custom fields")
    print(f"Deal: {len(deal_matches)} matches, {len(custom_deal)} custom fields")
    print(f"Contact: {len(contact_matches)} matches, {len(custom_contact)} custom fields")

    return results


def export_all_properties_to_json(output_dir: str = "docs/analyses"):
    """
    Export all properties to JSON files for documentation.
    """
    client = HubSpotPropertiesClient()

    os.makedirs(output_dir, exist_ok=True)

    for object_type in ["companies", "deals", "contacts"]:
        properties = client.get_properties(object_type)

        output_path = os.path.join(output_dir, f"hubspot_{object_type}_properties.json")
        with open(output_path, "w", encoding="utf-8") as f:
            json.dump(properties, f, ensure_ascii=False, indent=2)

        print(f"Exported {len(properties)} {object_type} properties to {output_path}")


if __name__ == "__main__":
    # Run analysis
    results = analyze_properties_for_sales_aggregate()

    # Export to JSON
    print("\n\nExporting all properties to JSON...")
    export_all_properties_to_json()

    # Save analysis results
    with open("docs/analyses/hubspot_properties_analysis.json", "w", encoding="utf-8") as f:
        json.dump(results, f, ensure_ascii=False, indent=2)
    print("\nAnalysis results saved to docs/analyses/hubspot_properties_analysis.json")
