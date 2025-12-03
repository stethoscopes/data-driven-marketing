"""
URL to Content ID Mapper
Maps page URLs to content_id using the contents table.
"""

import logging
from typing import Optional
from urllib.parse import urlparse

import mariadb

logger = logging.getLogger(__name__)


class URLMapper:
    """Maps URLs to content_id from the contents table with caching"""

    def __init__(self, connection: mariadb.Connection):
        """
        Initialize the URL mapper.

        Args:
            connection: MariaDB connection
        """
        self.conn = connection
        self._cache = {}
        self._stats = {
            "cache_hits": 0,
            "cache_misses": 0,
            "db_found": 0,
            "db_not_found": 0,
        }

    def get_content_id(self, url: str) -> Optional[str]:
        """
        Get content_id for a URL.

        Args:
            url: Full URL to look up

        Returns:
            content_id if found, None otherwise
        """
        if not url:
            return None

        # Normalize URL for better matching
        normalized_url = self._normalize_url(url)

        # Check cache first
        if normalized_url in self._cache:
            self._stats["cache_hits"] += 1
            return self._cache[normalized_url]

        self._stats["cache_misses"] += 1

        # Try exact match first
        content_id = self._lookup_exact(url)

        # If not found, try normalized URL
        if not content_id and normalized_url != url:
            content_id = self._lookup_exact(normalized_url)

        # If still not found, try partial match (without query params)
        if not content_id:
            content_id = self._lookup_partial(normalized_url)

        # Cache the result (even if None)
        self._cache[normalized_url] = content_id

        if content_id:
            self._stats["db_found"] += 1
        else:
            self._stats["db_not_found"] += 1
            logger.debug(f"No content_id found for URL: {url}")

        return content_id

    def _normalize_url(self, url: str) -> str:
        """
        Normalize URL for consistent matching.

        Args:
            url: Original URL

        Returns:
            Normalized URL
        """
        try:
            parsed = urlparse(url)

            # Remove trailing slash
            path = parsed.path.rstrip("/")
            if not path:
                path = "/"

            # Reconstruct without query params and fragment
            normalized = f"{parsed.scheme}://{parsed.netloc}{path}"
            return normalized

        except Exception:
            return url

    def _lookup_exact(self, url: str) -> Optional[str]:
        """
        Look up content_id by exact URL match.

        Args:
            url: URL to look up

        Returns:
            content_id if found
        """
        cursor = self.conn.cursor()
        try:
            cursor.execute(
                "SELECT content_id FROM contents WHERE url = ?",
                (url,)
            )
            row = cursor.fetchone()
            return row[0] if row else None
        finally:
            cursor.close()

    def _lookup_partial(self, url: str) -> Optional[str]:
        """
        Look up content_id by partial URL match (LIKE query).

        Args:
            url: URL to look up

        Returns:
            content_id if found
        """
        cursor = self.conn.cursor()
        try:
            # Try matching without query string
            parsed = urlparse(url)
            pattern = f"%{parsed.path}%"

            cursor.execute(
                "SELECT content_id FROM contents WHERE url LIKE ? LIMIT 1",
                (pattern,)
            )
            row = cursor.fetchone()
            return row[0] if row else None
        finally:
            cursor.close()

    def preload_cache(self) -> int:
        """
        Preload all URL mappings into cache.
        Useful for batch processing.

        Returns:
            Number of entries loaded
        """
        cursor = self.conn.cursor()
        try:
            cursor.execute("SELECT url, content_id FROM contents")
            rows = cursor.fetchall()

            for url, content_id in rows:
                if url:
                    self._cache[url] = content_id
                    normalized = self._normalize_url(url)
                    if normalized != url:
                        self._cache[normalized] = content_id

            logger.info(f"Preloaded {len(rows)} URL mappings into cache")
            return len(rows)

        finally:
            cursor.close()

    def get_stats(self) -> dict:
        """
        Get cache statistics.

        Returns:
            Dictionary with cache statistics
        """
        return {
            **self._stats,
            "cache_size": len(self._cache),
        }

    def clear_cache(self) -> None:
        """Clear the URL cache."""
        self._cache.clear()
        self._stats = {
            "cache_hits": 0,
            "cache_misses": 0,
            "db_found": 0,
            "db_not_found": 0,
        }
