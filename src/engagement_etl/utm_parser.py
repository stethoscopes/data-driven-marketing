"""
UTM Parameter Parser

Extracts UTM campaign tracking parameters from URLs.
"""

from urllib.parse import urlparse, parse_qs
from typing import Optional


def extract_utm_params(url: Optional[str]) -> dict:
    """
    Extract UTM parameters from a URL.

    Args:
        url: Full URL string (e.g., https://example.com/page?utm_source=google&utm_medium=cpc)

    Returns:
        Dictionary with page_url and UTM parameters:
        - page_url: Original URL
        - utm_source: Traffic source (google, facebook, newsletter, etc.)
        - utm_medium: Marketing medium (cpc, email, social, organic, etc.)
        - utm_campaign: Campaign name
        - utm_content: Content/ad variation identifier
        - utm_term: Paid search keywords
    """
    if not url:
        return {
            "page_url": None,
            "utm_source": None,
            "utm_medium": None,
            "utm_campaign": None,
            "utm_content": None,
            "utm_term": None,
        }

    try:
        parsed = urlparse(url)
        params = parse_qs(parsed.query)

        return {
            "page_url": url,
            "utm_source": params.get("utm_source", [None])[0],
            "utm_medium": params.get("utm_medium", [None])[0],
            "utm_campaign": params.get("utm_campaign", [None])[0],
            "utm_content": params.get("utm_content", [None])[0],
            "utm_term": params.get("utm_term", [None])[0],
        }
    except Exception:
        # Return URL only if parsing fails
        return {
            "page_url": url,
            "utm_source": None,
            "utm_medium": None,
            "utm_campaign": None,
            "utm_content": None,
            "utm_term": None,
        }


if __name__ == "__main__":
    # Test cases
    test_urls = [
        "https://example.com/blog/post?utm_source=google&utm_medium=cpc&utm_campaign=hr_campaign",
        "https://example.com/page",
        "https://example.com/landing?utm_source=facebook&utm_medium=social&utm_campaign=brand_awareness&utm_content=video_ad",
        None,
        "",
    ]

    print("UTM Parser Test Results:")
    print("=" * 60)
    for url in test_urls:
        result = extract_utm_params(url)
        print(f"\nURL: {url}")
        for key, value in result.items():
            if value:
                print(f"  {key}: {value}")
