"""
MariaDB Content Loader
Handles upserting blog posts to the contents table.
"""

import os
import logging
from typing import Optional
from datetime import date

import mariadb

logger = logging.getLogger(__name__)


class ContentDBLoader:
    """Loader for MariaDB contents table"""

    def __init__(self, connection: Optional[mariadb.Connection] = None):
        """
        Initialize the DB loader.

        Args:
            connection: MariaDB connection. If not provided, creates one from env vars.
        """
        if connection:
            self.conn = connection
        else:
            self.conn = self._create_connection()

    def _create_connection(self) -> mariadb.Connection:
        """Create MariaDB connection from environment variables."""
        try:
            conn = mariadb.connect(
                host=os.getenv("DB_HOST", "localhost"),
                port=int(os.getenv("DB_PORT", 3306)),
                user=os.getenv("DB_USER", "etl_user"),
                password=os.getenv("DB_PASSWORD", ""),
                database=os.getenv("DB_NAME", "engagement_dw")
            )
            conn.autocommit = False
            return conn
        except mariadb.Error as e:
            logger.error(f"Failed to connect to MariaDB: {e}")
            raise

    def upsert_contents(self, posts: list[dict]) -> tuple[int, int]:
        """
        Upsert blog posts to contents table.

        Args:
            posts: List of transformed blog post dictionaries

        Returns:
            Tuple of (inserted_count, updated_count)
        """
        if not posts:
            logger.info("No posts to upsert")
            return 0, 0

        cursor = self.conn.cursor()
        inserted = 0
        updated = 0

        sql = """
        INSERT INTO contents (content_id, title, category, content_type, url, meta_description, post_body, markdown_body, publish_date, topic, tags, funnel_stage)
        VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
        ON DUPLICATE KEY UPDATE
            title = VALUES(title),
            category = VALUES(category),
            content_type = VALUES(content_type),
            url = VALUES(url),
            meta_description = VALUES(meta_description),
            post_body = VALUES(post_body),
            markdown_body = VALUES(markdown_body),
            publish_date = VALUES(publish_date),
            topic = COALESCE(VALUES(topic), topic),
            tags = COALESCE(VALUES(tags), tags),
            funnel_stage = COALESCE(VALUES(funnel_stage), funnel_stage),
            last_updated = CURRENT_TIMESTAMP
        """

        try:
            for post in posts:
                # Convert date to string if needed
                publish_date = post.get("publish_date")
                if isinstance(publish_date, date):
                    publish_date = publish_date.isoformat()

                params = (
                    post.get("content_id"),
                    post.get("title"),
                    post.get("category"),
                    post.get("content_type", "blog"),
                    post.get("url"),
                    post.get("meta_description"),
                    post.get("post_body"),
                    post.get("markdown_body"),
                    publish_date,
                    post.get("topic"),
                    post.get("tags"),
                    post.get("funnel_stage"),
                )

                cursor.execute(sql, params)

                # Check if inserted or updated
                if cursor.rowcount == 1:
                    inserted += 1
                elif cursor.rowcount == 2:
                    # ON DUPLICATE KEY UPDATE returns 2 if row was updated
                    updated += 1

            self.conn.commit()
            logger.info(f"Upserted contents: {inserted} inserted, {updated} updated")
            return inserted, updated

        except mariadb.Error as e:
            logger.error(f"Failed to upsert contents: {e}")
            self.conn.rollback()
            raise

        finally:
            cursor.close()

    def update_content_metadata(self, content_id: str, topic: str, tags: str) -> bool:
        """
        Update LLM-generated metadata for a content item.
        Note: funnel_stage is derived from HubSpot campaigns, not updated here.

        Args:
            content_id: Content ID to update
            topic: HR category
            tags: JSON string of keywords

        Returns:
            True if updated successfully
        """
        cursor = self.conn.cursor()
        try:
            cursor.execute(
                """
                UPDATE contents
                SET topic = ?, tags = ?, last_updated = CURRENT_TIMESTAMP
                WHERE content_id = ?
                """,
                (topic, tags, content_id)
            )
            self.conn.commit()
            return cursor.rowcount > 0
        except mariadb.Error as e:
            logger.error(f"Failed to update content metadata for {content_id}: {e}")
            self.conn.rollback()
            return False
        finally:
            cursor.close()

    def update_content_metadata_batch(self, metadata_list: list[dict]) -> tuple[int, int]:
        """
        Batch update LLM-generated metadata for multiple contents.
        Note: funnel_stage is derived from HubSpot campaigns, not updated here.

        Args:
            metadata_list: List of dicts with content_id, topic, tags (keywords)

        Returns:
            Tuple of (success_count, error_count)
        """
        if not metadata_list:
            return 0, 0

        cursor = self.conn.cursor()
        success = 0
        errors = 0

        sql = """
        UPDATE contents
        SET topic = COALESCE(?, topic),
            tags = COALESCE(?, tags),
            last_updated = CURRENT_TIMESTAMP
        WHERE content_id = ?
        """

        try:
            for item in metadata_list:
                try:
                    # Support both 'tags' and 'keywords' keys from LLM processor
                    tags = item.get("tags") or item.get("keywords")
                    cursor.execute(sql, (
                        item.get("topic"),
                        tags,
                        item.get("content_id"),
                    ))
                    if cursor.rowcount > 0:
                        success += 1
                except mariadb.Error as e:
                    logger.warning(f"Failed to update {item.get('content_id')}: {e}")
                    errors += 1

            self.conn.commit()
            logger.info(f"Batch metadata update: {success} success, {errors} errors")
            return success, errors

        except mariadb.Error as e:
            logger.error(f"Batch update failed: {e}")
            self.conn.rollback()
            raise
        finally:
            cursor.close()

    def get_contents_without_metadata(self, limit: int = None) -> list[dict]:
        """
        Get contents that don't have LLM-generated metadata yet.
        Only checks topic field (funnel_stage is derived from HubSpot campaigns).

        Args:
            limit: Maximum number of records to return

        Returns:
            List of content dictionaries
        """
        cursor = self.conn.cursor()
        try:
            sql = """
            SELECT content_id, title, category, url, meta_description, post_body
            FROM contents
            WHERE topic IS NULL
            """
            if limit:
                sql += f" LIMIT {limit}"

            cursor.execute(sql)
            columns = [desc[0] for desc in cursor.description]
            return [dict(zip(columns, row)) for row in cursor.fetchall()]
        finally:
            cursor.close()

    def get_content_id_by_url(self, url: str) -> Optional[str]:
        """
        Look up content_id by URL.
        Used by Engagement ETL to map page_view URLs to content_ids.

        Args:
            url: Full URL of the content

        Returns:
            content_id if found, None otherwise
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

    def get_content_count(self) -> int:
        """Get total count of contents in the table."""
        cursor = self.conn.cursor()
        try:
            cursor.execute("SELECT COUNT(*) FROM contents")
            row = cursor.fetchone()
            return row[0] if row else 0
        finally:
            cursor.close()

    def close(self):
        """Close the database connection."""
        if self.conn:
            self.conn.close()
            logger.info("Database connection closed")

    def __enter__(self):
        return self

    def __exit__(self, exc_type, exc_val, exc_tb):
        self.close()
