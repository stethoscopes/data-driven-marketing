"""
HubSpot CMS API Client for Blog Posts
Fetches blog posts from HubSpot CMS API with pagination support.
"""

import os
import re
import logging
from typing import Optional
from urllib.parse import urlencode
from datetime import datetime

import requests
from bs4 import BeautifulSoup
from markdownify import markdownify as md

from .config import ContentGroupIds

logger = logging.getLogger(__name__)


def strip_html(html_content: str) -> str:
    """
    Strip HTML tags and extract clean text while preserving paragraph breaks.

    Args:
        html_content: HTML string

    Returns:
        Clean text with preserved line breaks
    """
    if not html_content:
        return ""

    soup = BeautifulSoup(html_content, "lxml")

    # Remove script and style elements
    for element in soup(["script", "style"]):
        element.decompose()

    # Insert newlines before block elements to preserve paragraph structure
    for tag in soup.find_all(["p", "div", "br", "h1", "h2", "h3", "h4", "h5", "h6", "li", "tr"]):
        tag.insert_before("\n")

    # Get text
    text = soup.get_text()

    # Normalize: multiple spaces to single space (but keep newlines)
    text = re.sub(r'[^\S\n]+', ' ', text)
    # Normalize: multiple newlines to double newline (paragraph break)
    text = re.sub(r'\n\s*\n+', '\n\n', text)
    # Clean up leading/trailing whitespace per line
    lines = [line.strip() for line in text.split('\n')]
    text = '\n'.join(lines)
    # Remove leading/trailing whitespace
    text = text.strip()

    return text


def html_to_markdown(html_content: str) -> str:
    """
    Convert HTML to Markdown format.

    Args:
        html_content: HTML string

    Returns:
        Markdown formatted text
    """
    if not html_content:
        return ""

    # Convert HTML to Markdown
    markdown_text = md(
        html_content,
        heading_style="ATX",  # Use # style headings
        bullets="-",  # Use - for bullet points
        strip=["script", "style"],  # Remove script and style tags
    )

    # Clean up excessive whitespace
    markdown_text = re.sub(r'\n{3,}', '\n\n', markdown_text)
    markdown_text = markdown_text.strip()

    return markdown_text


class HubSpotCMSClient:
    """Client for HubSpot CMS API (Blog Posts, Landing Pages, Site Pages)"""

    BLOG_POSTS_URL = "https://api.hubapi.com/cms/v3/blogs/posts"
    LANDING_PAGES_URL = "https://api.hubapi.com/cms/v3/pages/landing-pages"
    SITE_PAGES_URL = "https://api.hubapi.com/cms/v3/pages/site-pages"

    def __init__(self, api_key: str = None):
        """
        Initialize the HubSpot CMS client.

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

    def fetch_blog_posts(
        self,
        updated_after: Optional[str] = None,
        content_group_ids: Optional[str] = None,
        archived: bool = False,
        state: Optional[str] = None
    ) -> list[dict]:
        """
        Fetch blog posts from HubSpot CMS API with pagination.

        Args:
            updated_after: ISO format datetime string to filter posts updated after this date
            content_group_ids: Comma-separated content group IDs to filter
            archived: Whether to include archived posts
            state: Filter by state (PUBLISHED, DRAFT, etc.)

        Returns:
            List of blog post dictionaries
        """
        params = {
            "archived": str(archived).lower()
        }

        if updated_after:
            params["updatedAfter"] = updated_after

        if content_group_ids:
            params["contentGroupId__in"] = content_group_ids

        if state:
            params["state"] = state

        all_posts = []
        url = f"{self.BLOG_POSTS_URL}?{urlencode(params)}"

        while url:
            try:
                logger.info(f"Fetching: {url}")
                response = requests.get(url, headers=self.headers)
                response.raise_for_status()
                data = response.json()

                results = data.get("results", [])
                for post in results:
                    all_posts.append(self._transform_post(post))

                # Handle pagination
                paging = data.get("paging", {})
                next_page = paging.get("next", {})
                url = next_page.get("link")

            except requests.exceptions.RequestException as e:
                logger.error(f"API request failed: {e}")
                raise

        logger.info(f"Fetched {len(all_posts)} blog posts")
        return all_posts

    def fetch_all_published_posts(self, updated_after: Optional[str] = None) -> list[dict]:
        """
        Fetch all published blog posts (no content group filter).

        Args:
            updated_after: Optional ISO datetime string for incremental sync

        Returns:
            List of transformed blog post dictionaries
        """
        return self.fetch_blog_posts(
            updated_after=updated_after,
            content_group_ids=None,  # 모든 콘텐츠 조회
            archived=False
        )

    def _transform_post(self, post: dict) -> dict:
        """
        Transform HubSpot blog post to contents table schema.

        Args:
            post: Raw HubSpot blog post data

        Returns:
            Transformed post dictionary matching MariaDB contents table schema
        """
        content_group_id = post.get("contentGroupId")
        group_name = ContentGroupIds.get_group_name(content_group_id)

        # Parse publish date
        publish_date = None
        publish_date_str = post.get("publishDate")
        if publish_date_str:
            try:
                publish_date = datetime.fromisoformat(
                    publish_date_str.replace("Z", "+00:00")
                ).date()
            except (ValueError, TypeError):
                logger.warning(f"Failed to parse publishDate: {publish_date_str}")

        return {
            "content_id": str(post.get("id")),
            "title": post.get("name") or post.get("htmlTitle"),
            "category": group_name,
            "content_type": "blog",
            "url": post.get("url"),
            "meta_description": post.get("metaDescription") or "",
            "post_body": strip_html(post.get("postBody") or ""),
            "markdown_body": html_to_markdown(post.get("postBody") or ""),
            "publish_date": publish_date,
            "campaign_id": post.get("campaign"),  # HubSpot campaign UUID
            # Additional fields for reference (not stored in contents table)
            "_meta": {
                "content_group_id": content_group_id,
                "current_state": post.get("currentState"),
                "updated": post.get("updated"),
                "created": post.get("created"),
            }
        }

    def fetch_landing_pages(self, updated_after: Optional[str] = None) -> list[dict]:
        """
        Fetch landing pages from HubSpot CMS API.

        Args:
            updated_after: ISO format datetime string for incremental sync

        Returns:
            List of transformed landing page dictionaries
        """
        return self._fetch_pages(
            base_url=self.LANDING_PAGES_URL,
            content_type="landing_page",
            updated_after=updated_after
        )

    def fetch_site_pages(self, updated_after: Optional[str] = None) -> list[dict]:
        """
        Fetch site pages from HubSpot CMS API.

        Args:
            updated_after: ISO format datetime string for incremental sync

        Returns:
            List of transformed site page dictionaries
        """
        return self._fetch_pages(
            base_url=self.SITE_PAGES_URL,
            content_type="site_page",
            updated_after=updated_after
        )

    def _fetch_pages(
        self,
        base_url: str,
        content_type: str,
        updated_after: Optional[str] = None
    ) -> list[dict]:
        """
        Generic method to fetch pages from HubSpot CMS API.

        Args:
            base_url: API endpoint URL
            content_type: Type of content (landing_page, site_page)
            updated_after: ISO format datetime string for incremental sync

        Returns:
            List of transformed page dictionaries
        """
        params = {"archived": "false"}

        if updated_after:
            params["updatedAfter"] = updated_after

        all_pages = []
        url = f"{base_url}?{urlencode(params)}"

        while url:
            try:
                logger.info(f"Fetching: {url}")
                response = requests.get(url, headers=self.headers)
                response.raise_for_status()
                data = response.json()

                results = data.get("results", [])
                for page in results:
                    all_pages.append(self._transform_page(page, content_type))

                # Handle pagination
                paging = data.get("paging", {})
                next_page = paging.get("next", {})
                url = next_page.get("link")

            except requests.exceptions.RequestException as e:
                logger.error(f"API request failed: {e}")
                raise

        logger.info(f"Fetched {len(all_pages)} {content_type} pages")
        return all_pages

    def _transform_page(self, page: dict, content_type: str) -> dict:
        """
        Transform HubSpot page to contents table schema.

        Args:
            page: Raw HubSpot page data
            content_type: Type of content (landing_page, site_page)

        Returns:
            Transformed page dictionary matching MariaDB contents table schema
        """
        # Parse publish date
        publish_date = None
        publish_date_str = page.get("publishDate")
        if publish_date_str:
            try:
                publish_date = datetime.fromisoformat(
                    publish_date_str.replace("Z", "+00:00")
                ).date()
            except (ValueError, TypeError):
                logger.warning(f"Failed to parse publishDate: {publish_date_str}")

        # Get HTML content from page
        html_content = page.get("layoutSections", {})
        # Try to extract body content from widgets if available
        body_html = ""
        if isinstance(html_content, dict):
            for section_key, section in html_content.items():
                if isinstance(section, dict):
                    rows = section.get("rows", [])
                    for row in rows:
                        columns = row.get("columns", [])
                        for col in columns:
                            widgets = col.get("widgets", [])
                            for widget in widgets:
                                body = widget.get("body", {})
                                if isinstance(body, dict):
                                    body_html += body.get("html", "")

        return {
            "content_id": str(page.get("id")),
            "title": page.get("name") or page.get("htmlTitle"),
            "category": content_type,
            "content_type": content_type,
            "url": page.get("url"),
            "meta_description": page.get("metaDescription") or "",
            "post_body": strip_html(body_html) if body_html else "",
            "markdown_body": html_to_markdown(body_html) if body_html else "",
            "publish_date": publish_date,
            "campaign_id": page.get("campaign"),
            "_meta": {
                "current_state": page.get("currentState"),
                "updated": page.get("updated"),
                "created": page.get("created"),
                "domain": page.get("domain"),
                "slug": page.get("slug"),
            }
        }

    def fetch_all_content(self, updated_after: Optional[str] = None) -> list[dict]:
        """
        Fetch all content types (blog posts, landing pages, site pages).

        Args:
            updated_after: Optional ISO datetime string for incremental sync

        Returns:
            List of all transformed content dictionaries
        """
        all_content = []

        # Fetch blog posts
        logger.info("Fetching blog posts...")
        blog_posts = self.fetch_all_published_posts(updated_after=updated_after)
        all_content.extend(blog_posts)

        # Fetch landing pages
        logger.info("Fetching landing pages...")
        landing_pages = self.fetch_landing_pages(updated_after=updated_after)
        all_content.extend(landing_pages)

        # Fetch site pages
        logger.info("Fetching site pages...")
        site_pages = self.fetch_site_pages(updated_after=updated_after)
        all_content.extend(site_pages)

        logger.info(f"Fetched total {len(all_content)} content items "
                   f"(blog: {len(blog_posts)}, landing: {len(landing_pages)}, site: {len(site_pages)})")

        return all_content
