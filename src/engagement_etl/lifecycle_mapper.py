"""
HubSpot Lifecycle Stage Mapper
Maps HubSpot internal values to display labels.

IMPORTANT: This mapping reflects the CUSTOMIZED HubSpot account configuration.
The internal values (e.g., 'customer') have been remapped to different labels
in the HubSpot portal settings.

To verify current mappings, use HubSpot API:
  GET /crm/v3/properties/contacts/lifecyclestage
"""

from typing import Optional

# HubSpot Lifecycle Stage mapping
# WARNING: These are ACCOUNT-SPECIFIC custom labels, not HubSpot defaults!
# Last verified: 2025-12-02
#
# | Internal Value | HubSpot UI Label              |
# |----------------|-------------------------------|
# | other          | 신규채용LCS_분류 전              |
# | 1643490002     | LEAD                          |
# | 1872024283     | MQL (Marketing Qualified Lead)|
# | customer       | SQL (Sales Qualified Lead)    |
# | 1871746778     | Opportunity                   |
#
LIFECYCLE_STAGE_MAP = {
    # Account-specific mappings (from HubSpot property settings)
    "other": "Unclassified",  # 신규채용LCS_분류 전
    "1643490002": "LEAD",
    "1872024283": "MQL",
    "customer": "SQL",  # NOTE: 'customer' internal value = SQL in this account!
    "1871746778": "Opportunity",
    # Standard values (fallback, may not be used)
    "subscriber": "Subscriber",
    "lead": "LEAD",
    "marketingqualifiedlead": "MQL",
    "salesqualifiedlead": "SQL",
    "opportunity": "Opportunity",
    "evangelist": "Evangelist",
}


def map_lifecycle_stage(hubspot_value: Optional[str]) -> Optional[str]:
    """
    Map HubSpot lifecycle stage ID to human-readable label.

    Args:
        hubspot_value: Raw value from HubSpot API (could be ID or standard value)

    Returns:
        Mapped label or original value if no mapping found
    """
    if not hubspot_value:
        return None

    # Check if it's in our mapping
    mapped = LIFECYCLE_STAGE_MAP.get(hubspot_value.lower())
    if mapped:
        return mapped

    # Return original value if no mapping (for future-proofing)
    return hubspot_value


def get_all_stages() -> list[str]:
    """Get list of all possible lifecycle stage labels."""
    return list(set(LIFECYCLE_STAGE_MAP.values()))


# Test cases
if __name__ == "__main__":
    test_cases = [
        ("1643490002", "LEAD"),
        ("1872024283", "MQL"),
        ("customer", "SQL"),  # Fixed: customer internal value = SQL label
        ("1871746778", "Opportunity"),
        ("other", "Unclassified"),
        (None, None),
        ("", None),
        ("unknown_value", "unknown_value"),
    ]

    print("Testing lifecycle stage mapper...")
    print("-" * 50)

    for value, expected in test_cases:
        result = map_lifecycle_stage(value)
        status = "PASS" if result == expected else "FAIL"
        print(f"{status}: '{value}' -> '{result}' (expected: '{expected}')")
