"""
MariaDB Engagement Loader
Handles upserting leads and inserting engagement events.
"""

import os
import json
import logging
from typing import Optional
from datetime import datetime

import mariadb

logger = logging.getLogger(__name__)


class EngagementDBLoader:
    """Loader for MariaDB engagement_events and leads tables"""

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

    def upsert_lead(self, lead_data: dict) -> bool:
        """
        Upsert a lead record.

        Args:
            lead_data: Dictionary with lead information

        Returns:
            True if successful
        """
        cursor = self.conn.cursor()

        sql = """
        INSERT INTO leads (
            lead_id, email, firstname, lastname, company, company_id, job_title,
            jobtitle_seniority, lifecyclestage, hubspot_created_at
        )
        VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
        ON DUPLICATE KEY UPDATE
            email = COALESCE(VALUES(email), email),
            firstname = COALESCE(VALUES(firstname), firstname),
            lastname = COALESCE(VALUES(lastname), lastname),
            company = COALESCE(VALUES(company), company),
            company_id = COALESCE(VALUES(company_id), company_id),
            job_title = COALESCE(VALUES(job_title), job_title),
            jobtitle_seniority = COALESCE(VALUES(jobtitle_seniority), jobtitle_seniority),
            lifecyclestage = COALESCE(VALUES(lifecyclestage), lifecyclestage),
            last_updated = CURRENT_TIMESTAMP
        """

        try:
            params = (
                lead_data.get("lead_id"),
                lead_data.get("email"),
                lead_data.get("firstname"),
                lead_data.get("lastname"),
                lead_data.get("company"),
                lead_data.get("company_id"),
                lead_data.get("job_title"),
                lead_data.get("jobtitle_seniority"),
                lead_data.get("lifecyclestage"),
                lead_data.get("hubspot_created_at"),
            )
            cursor.execute(sql, params)
            return True

        except mariadb.Error as e:
            logger.error(f"Failed to upsert lead {lead_data.get('lead_id')}: {e}")
            return False

        finally:
            cursor.close()

    def upsert_leads_batch(self, leads: list[dict]) -> tuple[int, int]:
        """
        Upsert multiple leads.

        Args:
            leads: List of lead dictionaries

        Returns:
            Tuple of (success_count, error_count)
        """
        success = 0
        errors = 0

        for lead in leads:
            if self.upsert_lead(lead):
                success += 1
            else:
                errors += 1

        try:
            self.conn.commit()
            logger.info(f"Upserted leads: {success} success, {errors} errors")
        except mariadb.Error as e:
            logger.error(f"Failed to commit leads: {e}")
            self.conn.rollback()
            raise

        return success, errors

    def insert_events(self, events: list[dict]) -> tuple[int, int]:
        """
        Insert engagement events (skipping duplicates).

        Args:
            events: List of event dictionaries

        Returns:
            Tuple of (inserted_count, skipped_count)
        """
        if not events:
            logger.info("No events to insert")
            return 0, 0

        cursor = self.conn.cursor()
        inserted = 0
        skipped = 0

        sql = """
        INSERT IGNORE INTO engagement_events
        (lead_id, event_type, event_timestamp, content_id, properties, hubspot_event_id,
         page_url, utm_source, utm_medium, utm_campaign, utm_content, utm_term)
        VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
        """

        try:
            for event in events:
                # Convert properties to JSON string
                properties = event.get("properties", {})
                if isinstance(properties, dict):
                    properties_json = json.dumps(properties, ensure_ascii=False)
                else:
                    properties_json = str(properties)

                # Parse event timestamp
                event_timestamp = event.get("event_timestamp")
                if isinstance(event_timestamp, str):
                    # Parse ISO format
                    event_timestamp = datetime.fromisoformat(
                        event_timestamp.replace("Z", "+00:00")
                    )
                elif event.get("event_timestamp_ms"):
                    # Convert milliseconds to datetime
                    event_timestamp = datetime.fromtimestamp(
                        event.get("event_timestamp_ms") / 1000
                    )

                params = (
                    event.get("lead_id"),
                    event.get("event_type"),
                    event_timestamp,
                    event.get("content_id"),
                    properties_json,
                    event.get("hubspot_event_id"),
                    event.get("page_url"),
                    event.get("utm_source"),
                    event.get("utm_medium"),
                    event.get("utm_campaign"),
                    event.get("utm_content"),
                    event.get("utm_term"),
                )

                cursor.execute(sql, params)

                # Check if inserted or skipped (duplicate)
                if cursor.rowcount == 1:
                    inserted += 1
                else:
                    skipped += 1

            self.conn.commit()
            logger.info(f"Inserted events: {inserted} inserted, {skipped} skipped (duplicates)")
            return inserted, skipped

        except mariadb.Error as e:
            logger.error(f"Failed to insert events: {e}")
            self.conn.rollback()
            raise

        finally:
            cursor.close()

    def get_last_sync_time(self, job_name: str = "engagement_etl") -> Optional[datetime]:
        """
        Get the last successful sync time from etl_logs.

        Args:
            job_name: Name of the ETL job

        Returns:
            Datetime of last successful sync or None
        """
        cursor = self.conn.cursor()
        try:
            cursor.execute(
                """
                SELECT MAX(end_time)
                FROM etl_logs
                WHERE job_name = ? AND status = 'SUCCESS'
                """,
                (job_name,)
            )
            row = cursor.fetchone()
            return row[0] if row and row[0] else None
        finally:
            cursor.close()

    def log_etl_run(
        self,
        job_name: str,
        status: str,
        records_processed: int,
        start_time: datetime,
        end_time: datetime,
        error_message: str = None
    ) -> None:
        """
        Log an ETL run to etl_logs table.

        Args:
            job_name: Name of the ETL job
            status: SUCCESS or FAILED
            records_processed: Number of records processed
            start_time: When ETL started
            end_time: When ETL ended
            error_message: Error message if failed
        """
        cursor = self.conn.cursor()

        sql = """
        INSERT INTO etl_logs (job_name, run_date, status, records_processed, start_time, end_time, error_message)
        VALUES (?, ?, ?, ?, ?, ?, ?)
        """

        try:
            cursor.execute(sql, (
                job_name,
                start_time.date(),
                status,
                records_processed,
                start_time,
                end_time,
                error_message
            ))
            self.conn.commit()
            logger.info(f"ETL log recorded: {job_name} - {status}")

        except mariadb.Error as e:
            logger.error(f"Failed to log ETL run: {e}")
            # Don't raise - logging failure shouldn't stop ETL

        finally:
            cursor.close()

    def get_event_count(self) -> int:
        """Get total count of engagement events."""
        cursor = self.conn.cursor()
        try:
            cursor.execute("SELECT COUNT(*) FROM engagement_events")
            row = cursor.fetchone()
            return row[0] if row else 0
        finally:
            cursor.close()

    def get_lead_count(self) -> int:
        """Get total count of leads."""
        cursor = self.conn.cursor()
        try:
            cursor.execute("SELECT COUNT(*) FROM leads")
            row = cursor.fetchone()
            return row[0] if row else 0
        finally:
            cursor.close()

    def get_existing_campaign_ids(self, campaign_ids: list[int]) -> set[int]:
        """
        Check which campaign IDs already exist in the database.

        Args:
            campaign_ids: List of campaign IDs to check

        Returns:
            Set of campaign IDs that already exist
        """
        if not campaign_ids:
            return set()

        cursor = self.conn.cursor()
        try:
            placeholders = ",".join(["?" for _ in campaign_ids])
            cursor.execute(
                f"SELECT email_campaign_id FROM email_campaigns WHERE email_campaign_id IN ({placeholders})",
                campaign_ids
            )
            return {row[0] for row in cursor.fetchall()}
        finally:
            cursor.close()

    def upsert_email_campaign(self, campaign_data: dict) -> bool:
        """
        Upsert an email campaign record.

        Args:
            campaign_data: Dictionary with campaign information

        Returns:
            True if successful
        """
        cursor = self.conn.cursor()

        sql = """
        INSERT INTO email_campaigns
        (email_campaign_id, content_id, name, subject, campaign_name, email_type, webversion_url, html_body, counters)
        VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?)
        ON DUPLICATE KEY UPDATE
            content_id = COALESCE(VALUES(content_id), content_id),
            name = COALESCE(VALUES(name), name),
            subject = COALESCE(VALUES(subject), subject),
            campaign_name = COALESCE(VALUES(campaign_name), campaign_name),
            email_type = COALESCE(VALUES(email_type), email_type),
            webversion_url = COALESCE(VALUES(webversion_url), webversion_url),
            html_body = COALESCE(VALUES(html_body), html_body),
            counters = COALESCE(VALUES(counters), counters)
        """

        try:
            # Convert counters to JSON string
            counters = campaign_data.get("counters")
            if isinstance(counters, dict):
                counters_json = json.dumps(counters, ensure_ascii=False)
            else:
                counters_json = None

            params = (
                campaign_data.get("email_campaign_id"),
                campaign_data.get("content_id"),
                campaign_data.get("name"),
                campaign_data.get("subject"),
                campaign_data.get("campaign_name"),
                campaign_data.get("email_type"),
                campaign_data.get("webversion_url"),
                campaign_data.get("html_body"),
                counters_json,
            )
            cursor.execute(sql, params)
            return True

        except mariadb.Error as e:
            logger.error(f"Failed to upsert email campaign {campaign_data.get('email_campaign_id')}: {e}")
            return False

        finally:
            cursor.close()

    def upsert_email_campaigns_batch(self, campaigns: list[dict]) -> tuple[int, int]:
        """
        Upsert multiple email campaigns.

        Args:
            campaigns: List of campaign dictionaries

        Returns:
            Tuple of (success_count, error_count)
        """
        success = 0
        errors = 0

        for campaign in campaigns:
            if self.upsert_email_campaign(campaign):
                success += 1
            else:
                errors += 1

        try:
            self.conn.commit()
            logger.info(f"Upserted email campaigns: {success} success, {errors} errors")
        except mariadb.Error as e:
            logger.error(f"Failed to commit email campaigns: {e}")
            self.conn.rollback()
            raise

        return success, errors

    def get_existing_form_ids(self, form_ids: list[str]) -> set[str]:
        """
        Check which form IDs already exist in the database.

        Args:
            form_ids: List of form IDs to check

        Returns:
            Set of form IDs that already exist
        """
        if not form_ids:
            return set()

        cursor = self.conn.cursor()
        try:
            placeholders = ",".join(["?" for _ in form_ids])
            cursor.execute(
                f"SELECT form_id FROM forms WHERE form_id IN ({placeholders})",
                form_ids
            )
            return {row[0] for row in cursor.fetchall()}
        finally:
            cursor.close()

    def upsert_form(self, form_data: dict) -> bool:
        """
        Upsert a form record.

        Args:
            form_data: Dictionary with form information

        Returns:
            True if successful
        """
        cursor = self.conn.cursor()

        sql = """
        INSERT INTO forms
        (form_id, name, form_type, created_at_hubspot, updated_at_hubspot, archived, field_groups)
        VALUES (?, ?, ?, ?, ?, ?, ?)
        ON DUPLICATE KEY UPDATE
            name = COALESCE(VALUES(name), name),
            form_type = COALESCE(VALUES(form_type), form_type),
            created_at_hubspot = COALESCE(VALUES(created_at_hubspot), created_at_hubspot),
            updated_at_hubspot = COALESCE(VALUES(updated_at_hubspot), updated_at_hubspot),
            archived = COALESCE(VALUES(archived), archived),
            field_groups = COALESCE(VALUES(field_groups), field_groups)
        """

        try:
            # Convert field_groups to JSON string
            field_groups = form_data.get("field_groups")
            if isinstance(field_groups, (dict, list)):
                field_groups_json = json.dumps(field_groups, ensure_ascii=False)
            else:
                field_groups_json = None

            # Parse datetime strings
            created_at = form_data.get("created_at_hubspot")
            updated_at = form_data.get("updated_at_hubspot")

            if isinstance(created_at, str):
                created_at = datetime.fromisoformat(created_at.replace("Z", "+00:00"))
            if isinstance(updated_at, str):
                updated_at = datetime.fromisoformat(updated_at.replace("Z", "+00:00"))

            params = (
                form_data.get("form_id"),
                form_data.get("name"),
                form_data.get("form_type"),
                created_at,
                updated_at,
                form_data.get("archived", False),
                field_groups_json,
            )
            cursor.execute(sql, params)
            return True

        except mariadb.Error as e:
            logger.error(f"Failed to upsert form {form_data.get('form_id')}: {e}")
            return False

        finally:
            cursor.close()

    def upsert_forms_batch(self, forms: list[dict]) -> tuple[int, int]:
        """
        Upsert multiple forms.

        Args:
            forms: List of form dictionaries

        Returns:
            Tuple of (success_count, error_count)
        """
        success = 0
        errors = 0

        for form in forms:
            if self.upsert_form(form):
                success += 1
            else:
                errors += 1

        try:
            self.conn.commit()
            logger.info(f"Upserted forms: {success} success, {errors} errors")
        except mariadb.Error as e:
            logger.error(f"Failed to commit forms: {e}")
            self.conn.rollback()
            raise

        return success, errors

    def upsert_deal(self, deal_data: dict) -> bool:
        """
        Upsert a deal record.

        Args:
            deal_data: Dictionary with deal information

        Returns:
            True if successful
        """
        cursor = self.conn.cursor()

        sql = """
        INSERT INTO deals (
            deal_id, deal_name, amount, deal_stage, pipeline_id, close_date,
            is_closed, is_won, hubspot_owner_id, hubspot_created_at, hubspot_updated_at, properties
        )
        VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
        ON DUPLICATE KEY UPDATE
            deal_name = COALESCE(VALUES(deal_name), deal_name),
            amount = COALESCE(VALUES(amount), amount),
            deal_stage = COALESCE(VALUES(deal_stage), deal_stage),
            pipeline_id = COALESCE(VALUES(pipeline_id), pipeline_id),
            close_date = COALESCE(VALUES(close_date), close_date),
            is_closed = VALUES(is_closed),
            is_won = VALUES(is_won),
            hubspot_owner_id = COALESCE(VALUES(hubspot_owner_id), hubspot_owner_id),
            hubspot_updated_at = VALUES(hubspot_updated_at),
            properties = COALESCE(VALUES(properties), properties),
            last_updated = CURRENT_TIMESTAMP
        """

        try:
            # Parse datetime strings
            created_at = deal_data.get("hubspot_created_at")
            updated_at = deal_data.get("hubspot_updated_at")

            if isinstance(created_at, str):
                created_at = datetime.fromisoformat(created_at.replace("Z", "+00:00"))
            if isinstance(updated_at, str):
                updated_at = datetime.fromisoformat(updated_at.replace("Z", "+00:00"))

            # Convert properties to JSON string
            properties = deal_data.get("properties")
            if isinstance(properties, dict):
                properties_json = json.dumps(properties, ensure_ascii=False) if properties else None
            else:
                properties_json = None

            params = (
                deal_data.get("deal_id"),
                deal_data.get("deal_name"),
                deal_data.get("amount"),
                deal_data.get("deal_stage"),
                deal_data.get("pipeline_id"),
                deal_data.get("close_date"),
                deal_data.get("is_closed", False),
                deal_data.get("is_won", False),
                deal_data.get("hubspot_owner_id"),
                created_at,
                updated_at,
                properties_json,
            )
            cursor.execute(sql, params)
            return True

        except mariadb.Error as e:
            logger.error(f"Failed to upsert deal {deal_data.get('deal_id')}: {e}")
            return False

        finally:
            cursor.close()

    def upsert_deal_contacts(self, deal_id: str, lead_ids: list[str]) -> int:
        """
        Insert deal-contact associations.

        Args:
            deal_id: HubSpot Deal ID
            lead_ids: List of HubSpot Contact IDs

        Returns:
            Number of associations inserted
        """
        if not lead_ids:
            return 0

        cursor = self.conn.cursor()
        inserted = 0

        sql = """
        INSERT IGNORE INTO deal_contacts (deal_id, lead_id)
        VALUES (?, ?)
        """

        try:
            for lead_id in lead_ids:
                cursor.execute(sql, (deal_id, lead_id))
                if cursor.rowcount == 1:
                    inserted += 1

            return inserted

        except mariadb.Error as e:
            logger.error(f"Failed to insert deal contacts for {deal_id}: {e}")
            return 0

        finally:
            cursor.close()

    def upsert_deals_batch(self, deals: list[dict]) -> tuple[int, int, int]:
        """
        Upsert multiple deals with their contact associations.

        Args:
            deals: List of deal dictionaries (with contact_ids field)

        Returns:
            Tuple of (deals_success, deals_errors, contacts_inserted)
        """
        success = 0
        errors = 0
        contacts_inserted = 0

        for deal in deals:
            if self.upsert_deal(deal):
                success += 1

                # Insert contact associations
                contact_ids = deal.get("contact_ids", [])
                if contact_ids:
                    contacts_inserted += self.upsert_deal_contacts(
                        deal["deal_id"], contact_ids
                    )
            else:
                errors += 1

        try:
            self.conn.commit()
            logger.info(f"Upserted deals: {success} success, {errors} errors, "
                       f"{contacts_inserted} contact associations")
        except mariadb.Error as e:
            logger.error(f"Failed to commit deals: {e}")
            self.conn.rollback()
            raise

        return success, errors, contacts_inserted

    def get_deal_count(self) -> int:
        """Get total count of deals."""
        cursor = self.conn.cursor()
        try:
            cursor.execute("SELECT COUNT(*) FROM deals")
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
