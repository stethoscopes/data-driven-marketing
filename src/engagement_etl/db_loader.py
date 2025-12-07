"""
MariaDB Engagement Loader
Handles upserting leads and inserting engagement events.
"""

import os
import json
import logging
from typing import Optional
from datetime import datetime, date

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
            jobtitle_seniority, lifecyclestage, hubspot_created_at,
            hdot_email_agreement, customer_mkt_score
        )
        VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
        ON DUPLICATE KEY UPDATE
            email = COALESCE(VALUES(email), email),
            firstname = COALESCE(VALUES(firstname), firstname),
            lastname = COALESCE(VALUES(lastname), lastname),
            company = COALESCE(VALUES(company), company),
            company_id = COALESCE(VALUES(company_id), company_id),
            job_title = COALESCE(VALUES(job_title), job_title),
            jobtitle_seniority = COALESCE(VALUES(jobtitle_seniority), jobtitle_seniority),
            lifecyclestage = COALESCE(VALUES(lifecyclestage), lifecyclestage),
            hdot_email_agreement = COALESCE(VALUES(hdot_email_agreement), hdot_email_agreement),
            customer_mkt_score = COALESCE(VALUES(customer_mkt_score), customer_mkt_score),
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
                lead_data.get("hdot_email_agreement"),
                lead_data.get("customer_mkt_score"),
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
            is_closed, is_won, hubspot_owner_id, hubspot_created_at, hubspot_updated_at, properties,
            confirmation_of_sales_secured, deal_status_custom, deal_stage_probability,
            considered_product, customer_response_status, decision_maker_approval_status,
            contract_amount_list_price, discount_applied, expected_implementation_date,
            forecast_amount, forecast_probability, follow_up_status, follow_up_summary, is_stalled,
            customer_response_rating, interested_features
        )
        VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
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
            confirmation_of_sales_secured = COALESCE(VALUES(confirmation_of_sales_secured), confirmation_of_sales_secured),
            deal_status_custom = COALESCE(VALUES(deal_status_custom), deal_status_custom),
            deal_stage_probability = COALESCE(VALUES(deal_stage_probability), deal_stage_probability),
            considered_product = COALESCE(VALUES(considered_product), considered_product),
            customer_response_status = COALESCE(VALUES(customer_response_status), customer_response_status),
            decision_maker_approval_status = COALESCE(VALUES(decision_maker_approval_status), decision_maker_approval_status),
            contract_amount_list_price = COALESCE(VALUES(contract_amount_list_price), contract_amount_list_price),
            discount_applied = COALESCE(VALUES(discount_applied), discount_applied),
            expected_implementation_date = COALESCE(VALUES(expected_implementation_date), expected_implementation_date),
            forecast_amount = COALESCE(VALUES(forecast_amount), forecast_amount),
            forecast_probability = COALESCE(VALUES(forecast_probability), forecast_probability),
            follow_up_status = COALESCE(VALUES(follow_up_status), follow_up_status),
            follow_up_summary = COALESCE(VALUES(follow_up_summary), follow_up_summary),
            is_stalled = COALESCE(VALUES(is_stalled), is_stalled),
            customer_response_rating = COALESCE(VALUES(customer_response_rating), customer_response_rating),
            interested_features = COALESCE(VALUES(interested_features), interested_features),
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
                # Sales Aggregate 매핑용 추가 필드
                deal_data.get("confirmation_of_sales_secured"),
                deal_data.get("deal_status_custom"),
                deal_data.get("deal_stage_probability"),
                deal_data.get("considered_product"),
                deal_data.get("customer_response_status"),
                deal_data.get("decision_maker_approval_status"),
                deal_data.get("contract_amount_list_price"),
                deal_data.get("discount_applied"),
                deal_data.get("expected_implementation_date"),
                deal_data.get("forecast_amount"),
                deal_data.get("forecast_probability"),
                deal_data.get("follow_up_status"),
                deal_data.get("follow_up_summary"),
                deal_data.get("is_stalled"),
                # 영업팀 주관 평가 필드
                deal_data.get("customer_response_rating"),
                deal_data.get("interested_features"),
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

    # ========== Companies ==========

    def upsert_company(self, company_data: dict) -> bool:
        """
        Upsert a company record.

        Args:
            company_data: Dictionary with company information

        Returns:
            True if successful
        """
        cursor = self.conn.cursor()

        sql = """
        INSERT INTO companies (
            company_id, name, domain, website, lifecyclestage, hubspot_owner_id,
            company_size, num_associated_contacts, num_associated_deals,
            numberofemployees, business_registration_number, address, city, country,
            industry, annualrevenue, description, company_type,
            hs_analytics_source, hs_analytics_latest_source,
            hubspot_created_at, hubspot_updated_at,
            first_contact_createdate, first_deal_created_date,
            company_products, segment, hdot_customer_product, hdot_customer_type,
            hdot_recruitment_customer_type, hdot_evaluation_customer_type,
            startdate_competency_test, startdate_ats, since_competency_test, since_ats,
            total_usage_competency_test, total_usage_ats,
            usage_rate_competency_test, usage_rate_ats
        )
        VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
        ON DUPLICATE KEY UPDATE
            name = COALESCE(VALUES(name), name),
            domain = COALESCE(VALUES(domain), domain),
            website = COALESCE(VALUES(website), website),
            lifecyclestage = COALESCE(VALUES(lifecyclestage), lifecyclestage),
            hubspot_owner_id = COALESCE(VALUES(hubspot_owner_id), hubspot_owner_id),
            company_size = COALESCE(VALUES(company_size), company_size),
            num_associated_contacts = COALESCE(VALUES(num_associated_contacts), num_associated_contacts),
            num_associated_deals = COALESCE(VALUES(num_associated_deals), num_associated_deals),
            numberofemployees = COALESCE(VALUES(numberofemployees), numberofemployees),
            business_registration_number = COALESCE(VALUES(business_registration_number), business_registration_number),
            address = COALESCE(VALUES(address), address),
            city = COALESCE(VALUES(city), city),
            country = COALESCE(VALUES(country), country),
            industry = COALESCE(VALUES(industry), industry),
            annualrevenue = COALESCE(VALUES(annualrevenue), annualrevenue),
            description = COALESCE(VALUES(description), description),
            company_type = COALESCE(VALUES(company_type), company_type),
            hs_analytics_source = COALESCE(VALUES(hs_analytics_source), hs_analytics_source),
            hs_analytics_latest_source = COALESCE(VALUES(hs_analytics_latest_source), hs_analytics_latest_source),
            hubspot_updated_at = VALUES(hubspot_updated_at),
            first_contact_createdate = COALESCE(VALUES(first_contact_createdate), first_contact_createdate),
            first_deal_created_date = COALESCE(VALUES(first_deal_created_date), first_deal_created_date),
            company_products = COALESCE(VALUES(company_products), company_products),
            segment = COALESCE(VALUES(segment), segment),
            hdot_customer_product = COALESCE(VALUES(hdot_customer_product), hdot_customer_product),
            hdot_customer_type = COALESCE(VALUES(hdot_customer_type), hdot_customer_type),
            hdot_recruitment_customer_type = COALESCE(VALUES(hdot_recruitment_customer_type), hdot_recruitment_customer_type),
            hdot_evaluation_customer_type = COALESCE(VALUES(hdot_evaluation_customer_type), hdot_evaluation_customer_type),
            startdate_competency_test = COALESCE(VALUES(startdate_competency_test), startdate_competency_test),
            startdate_ats = COALESCE(VALUES(startdate_ats), startdate_ats),
            since_competency_test = COALESCE(VALUES(since_competency_test), since_competency_test),
            since_ats = COALESCE(VALUES(since_ats), since_ats),
            total_usage_competency_test = COALESCE(VALUES(total_usage_competency_test), total_usage_competency_test),
            total_usage_ats = COALESCE(VALUES(total_usage_ats), total_usage_ats),
            usage_rate_competency_test = COALESCE(VALUES(usage_rate_competency_test), usage_rate_competency_test),
            usage_rate_ats = COALESCE(VALUES(usage_rate_ats), usage_rate_ats),
            last_updated = CURRENT_TIMESTAMP
        """

        try:
            # Parse datetime values
            hubspot_created_at = company_data.get("hubspot_created_at")
            hubspot_updated_at = company_data.get("hubspot_updated_at")
            first_contact_createdate = company_data.get("first_contact_createdate")
            first_deal_created_date = company_data.get("first_deal_created_date")

            # Handle datetime objects with timezone
            def strip_tz(dt):
                if dt and hasattr(dt, 'replace'):
                    return dt.replace(tzinfo=None)
                return dt

            params = (
                company_data.get("company_id"),
                company_data.get("name"),
                company_data.get("domain"),
                company_data.get("website"),
                company_data.get("lifecyclestage"),
                company_data.get("hubspot_owner_id"),
                company_data.get("company_size"),
                company_data.get("num_associated_contacts"),
                company_data.get("num_associated_deals"),
                company_data.get("numberofemployees"),
                company_data.get("business_registration_number"),
                company_data.get("address"),
                company_data.get("city"),
                company_data.get("country"),
                company_data.get("industry"),
                company_data.get("annualrevenue"),
                company_data.get("description"),
                company_data.get("company_type"),
                company_data.get("hs_analytics_source"),
                company_data.get("hs_analytics_latest_source"),
                strip_tz(hubspot_created_at),
                strip_tz(hubspot_updated_at),
                strip_tz(first_contact_createdate),
                strip_tz(first_deal_created_date),
                # Sales Aggregate 매핑용 추가 필드
                company_data.get("company_products"),
                company_data.get("segment"),
                company_data.get("hdot_customer_product"),
                company_data.get("hdot_customer_type"),
                company_data.get("hdot_recruitment_customer_type"),
                company_data.get("hdot_evaluation_customer_type"),
                company_data.get("startdate_competency_test"),
                company_data.get("startdate_ats"),
                company_data.get("since_competency_test"),
                company_data.get("since_ats"),
                company_data.get("total_usage_competency_test"),
                company_data.get("total_usage_ats"),
                company_data.get("usage_rate_competency_test"),
                company_data.get("usage_rate_ats"),
            )
            cursor.execute(sql, params)
            return True

        except mariadb.Error as e:
            logger.error(f"Failed to upsert company {company_data.get('company_id')}: {e}")
            return False

        finally:
            cursor.close()

    def upsert_companies_batch(self, companies: list[dict]) -> tuple[int, int]:
        """
        Upsert multiple companies.

        Args:
            companies: List of company dictionaries

        Returns:
            Tuple of (success_count, error_count)
        """
        success = 0
        errors = 0

        for company in companies:
            if self.upsert_company(company):
                success += 1
            else:
                errors += 1

        try:
            self.conn.commit()
            logger.info(f"Upserted companies: {success} success, {errors} errors")
        except mariadb.Error as e:
            logger.error(f"Failed to commit companies: {e}")
            self.conn.rollback()
            raise

        return success, errors

    def get_company_count(self) -> int:
        """Get total count of companies."""
        cursor = self.conn.cursor()
        try:
            cursor.execute("SELECT COUNT(*) FROM companies")
            row = cursor.fetchone()
            return row[0] if row else 0
        finally:
            cursor.close()

    # ========== HubSpot Users (Owners) ==========

    def get_existing_hubspot_user_ids(self, owner_ids: list[str]) -> set[str]:
        """
        Check which owner IDs already exist in the database.

        Args:
            owner_ids: List of owner IDs to check

        Returns:
            Set of owner IDs that already exist
        """
        if not owner_ids:
            return set()

        cursor = self.conn.cursor()
        try:
            placeholders = ",".join(["?" for _ in owner_ids])
            cursor.execute(
                f"SELECT owner_id FROM hubspot_users WHERE owner_id IN ({placeholders})",
                owner_ids
            )
            return {row[0] for row in cursor.fetchall()}
        finally:
            cursor.close()

    def get_owner_ids_from_deals(self) -> set[str]:
        """
        Get unique owner IDs referenced in deals table.

        Returns:
            Set of owner IDs from deals
        """
        cursor = self.conn.cursor()
        try:
            cursor.execute("""
                SELECT DISTINCT hubspot_owner_id
                FROM deals
                WHERE hubspot_owner_id IS NOT NULL
                  AND hubspot_owner_id != ''
            """)
            return {row[0] for row in cursor.fetchall()}
        finally:
            cursor.close()

    def upsert_hubspot_user(self, user_data: dict) -> bool:
        """
        Upsert a HubSpot user record.

        Args:
            user_data: Dictionary with user information

        Returns:
            True if successful
        """
        cursor = self.conn.cursor()

        sql = """
        INSERT INTO hubspot_users
        (owner_id, email, firstname, lastname, user_id, teams, archived,
         hubspot_created_at, hubspot_updated_at)
        VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?)
        ON DUPLICATE KEY UPDATE
            email = COALESCE(VALUES(email), email),
            firstname = COALESCE(VALUES(firstname), firstname),
            lastname = COALESCE(VALUES(lastname), lastname),
            user_id = COALESCE(VALUES(user_id), user_id),
            teams = COALESCE(VALUES(teams), teams),
            archived = VALUES(archived),
            hubspot_updated_at = VALUES(hubspot_updated_at)
        """

        try:
            import json

            teams = user_data.get("teams")
            teams_json = json.dumps(teams) if teams else None

            created_at = user_data.get("hubspot_created_at")
            updated_at = user_data.get("hubspot_updated_at")

            if created_at and isinstance(created_at, str):
                created_at = datetime.fromisoformat(created_at.replace("Z", "+00:00"))
            if updated_at and isinstance(updated_at, str):
                updated_at = datetime.fromisoformat(updated_at.replace("Z", "+00:00"))

            params = (
                user_data.get("owner_id"),
                user_data.get("email"),
                user_data.get("firstname"),
                user_data.get("lastname"),
                user_data.get("user_id"),
                teams_json,
                user_data.get("archived", False),
                created_at,
                updated_at,
            )
            cursor.execute(sql, params)
            return True

        except mariadb.Error as e:
            logger.error(f"Failed to upsert hubspot_user {user_data.get('owner_id')}: {e}")
            return False

        finally:
            cursor.close()

    def upsert_hubspot_users_batch(self, users: list[dict]) -> tuple[int, int]:
        """
        Upsert multiple HubSpot users.

        Args:
            users: List of user dictionaries

        Returns:
            Tuple of (success_count, error_count)
        """
        success = 0
        errors = 0

        for user in users:
            if self.upsert_hubspot_user(user):
                success += 1
            else:
                errors += 1

        try:
            self.conn.commit()
            logger.info(f"Upserted hubspot_users: {success} success, {errors} errors")
        except mariadb.Error as e:
            logger.error(f"Failed to commit hubspot_users: {e}")
            self.conn.rollback()
            raise

        return success, errors

    def get_hubspot_user_count(self) -> int:
        """Get total count of HubSpot users."""
        cursor = self.conn.cursor()
        try:
            cursor.execute("SELECT COUNT(*) FROM hubspot_users")
            row = cursor.fetchone()
            return row[0] if row else 0
        finally:
            cursor.close()

    # ========== Sales Activities (Engagements) ==========

    def upsert_sales_call(self, call_data: dict) -> bool:
        """
        Upsert a sales call record.

        Args:
            call_data: Dictionary with call information

        Returns:
            True if successful
        """
        cursor = self.conn.cursor()

        sql = """
        INSERT INTO sales_calls
        (call_id, hubspot_owner_id, call_timestamp, call_status, call_title, call_body,
         contact_ids, deal_ids, hubspot_created_at, hubspot_updated_at)
        VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
        ON DUPLICATE KEY UPDATE
            hubspot_owner_id = COALESCE(VALUES(hubspot_owner_id), hubspot_owner_id),
            call_timestamp = COALESCE(VALUES(call_timestamp), call_timestamp),
            call_status = COALESCE(VALUES(call_status), call_status),
            call_title = COALESCE(VALUES(call_title), call_title),
            call_body = COALESCE(VALUES(call_body), call_body),
            contact_ids = COALESCE(VALUES(contact_ids), contact_ids),
            deal_ids = COALESCE(VALUES(deal_ids), deal_ids),
            hubspot_updated_at = VALUES(hubspot_updated_at)
        """

        try:
            contact_ids = call_data.get("contact_ids")
            deal_ids = call_data.get("deal_ids")

            params = (
                call_data.get("call_id"),
                call_data.get("hubspot_owner_id"),
                call_data.get("call_timestamp"),
                call_data.get("call_status"),
                call_data.get("call_title"),
                call_data.get("call_body"),
                json.dumps(contact_ids) if contact_ids else None,
                json.dumps(deal_ids) if deal_ids else None,
                call_data.get("hubspot_created_at"),
                call_data.get("hubspot_updated_at"),
            )
            cursor.execute(sql, params)
            return True

        except mariadb.Error as e:
            logger.error(f"Failed to upsert sales_call {call_data.get('call_id')}: {e}")
            return False

        finally:
            cursor.close()

    def upsert_sales_calls_batch(
        self,
        calls: list[dict],
        error_logger=None
    ) -> tuple[int, int]:
        """
        Upsert multiple sales calls.

        Args:
            calls: List of call dictionaries
            error_logger: Optional ETLErrorLogger for logging failed records

        Returns:
            Tuple of (success_count, error_count)
        """
        success = 0
        errors = 0

        for call in calls:
            try:
                if self.upsert_sales_call(call):
                    success += 1
                else:
                    errors += 1
                    if error_logger:
                        error_logger.log_error("sales_calls", call, "Upsert returned False")
            except Exception as e:
                errors += 1
                if error_logger:
                    error_logger.log_error("sales_calls", call, str(e))

        try:
            self.conn.commit()
            logger.info(f"Upserted sales_calls: {success} success, {errors} errors")
        except mariadb.Error as e:
            logger.error(f"Failed to commit sales_calls: {e}")
            self.conn.rollback()
            raise

        return success, errors

    def upsert_sales_meeting(self, meeting_data: dict) -> bool:
        """
        Upsert a sales meeting record.

        Args:
            meeting_data: Dictionary with meeting information

        Returns:
            True if successful
        """
        cursor = self.conn.cursor()

        sql = """
        INSERT INTO sales_meetings
        (meeting_id, hubspot_owner_id, meeting_timestamp, meeting_start_time, meeting_end_time,
         meeting_title, meeting_body, meeting_location, contact_ids, deal_ids,
         hubspot_created_at, hubspot_updated_at)
        VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
        ON DUPLICATE KEY UPDATE
            hubspot_owner_id = COALESCE(VALUES(hubspot_owner_id), hubspot_owner_id),
            meeting_timestamp = COALESCE(VALUES(meeting_timestamp), meeting_timestamp),
            meeting_start_time = COALESCE(VALUES(meeting_start_time), meeting_start_time),
            meeting_end_time = COALESCE(VALUES(meeting_end_time), meeting_end_time),
            meeting_title = COALESCE(VALUES(meeting_title), meeting_title),
            meeting_body = COALESCE(VALUES(meeting_body), meeting_body),
            meeting_location = COALESCE(VALUES(meeting_location), meeting_location),
            contact_ids = COALESCE(VALUES(contact_ids), contact_ids),
            deal_ids = COALESCE(VALUES(deal_ids), deal_ids),
            hubspot_updated_at = VALUES(hubspot_updated_at)
        """

        try:
            contact_ids = meeting_data.get("contact_ids")
            deal_ids = meeting_data.get("deal_ids")

            params = (
                meeting_data.get("meeting_id"),
                meeting_data.get("hubspot_owner_id"),
                meeting_data.get("meeting_timestamp"),
                meeting_data.get("meeting_start_time"),
                meeting_data.get("meeting_end_time"),
                meeting_data.get("meeting_title"),
                meeting_data.get("meeting_body"),
                meeting_data.get("meeting_location"),
                json.dumps(contact_ids) if contact_ids else None,
                json.dumps(deal_ids) if deal_ids else None,
                meeting_data.get("hubspot_created_at"),
                meeting_data.get("hubspot_updated_at"),
            )
            cursor.execute(sql, params)
            return True

        except mariadb.Error as e:
            logger.error(f"Failed to upsert sales_meeting {meeting_data.get('meeting_id')}: {e}")
            return False

        finally:
            cursor.close()

    def upsert_sales_meetings_batch(
        self,
        meetings: list[dict],
        error_logger=None
    ) -> tuple[int, int]:
        """
        Upsert multiple sales meetings.

        Args:
            meetings: List of meeting dictionaries
            error_logger: Optional ETLErrorLogger for logging failed records

        Returns:
            Tuple of (success_count, error_count)
        """
        success = 0
        errors = 0

        for meeting in meetings:
            try:
                if self.upsert_sales_meeting(meeting):
                    success += 1
                else:
                    errors += 1
                    if error_logger:
                        error_logger.log_error("sales_meetings", meeting, "Upsert returned False")
            except Exception as e:
                errors += 1
                if error_logger:
                    error_logger.log_error("sales_meetings", meeting, str(e))

        try:
            self.conn.commit()
            logger.info(f"Upserted sales_meetings: {success} success, {errors} errors")
        except mariadb.Error as e:
            logger.error(f"Failed to commit sales_meetings: {e}")
            self.conn.rollback()
            raise

        return success, errors

    def upsert_sales_note(self, note_data: dict) -> bool:
        """
        Upsert a sales note record.

        Args:
            note_data: Dictionary with note information

        Returns:
            True if successful
        """
        cursor = self.conn.cursor()

        sql = """
        INSERT INTO sales_notes
        (note_id, hubspot_owner_id, note_timestamp, note_body,
         contact_ids, deal_ids, hubspot_created_at, hubspot_updated_at)
        VALUES (?, ?, ?, ?, ?, ?, ?, ?)
        ON DUPLICATE KEY UPDATE
            hubspot_owner_id = COALESCE(VALUES(hubspot_owner_id), hubspot_owner_id),
            note_timestamp = COALESCE(VALUES(note_timestamp), note_timestamp),
            note_body = COALESCE(VALUES(note_body), note_body),
            contact_ids = COALESCE(VALUES(contact_ids), contact_ids),
            deal_ids = COALESCE(VALUES(deal_ids), deal_ids),
            hubspot_updated_at = VALUES(hubspot_updated_at)
        """

        try:
            contact_ids = note_data.get("contact_ids")
            deal_ids = note_data.get("deal_ids")

            params = (
                note_data.get("note_id"),
                note_data.get("hubspot_owner_id"),
                note_data.get("note_timestamp"),
                note_data.get("note_body"),
                json.dumps(contact_ids) if contact_ids else None,
                json.dumps(deal_ids) if deal_ids else None,
                note_data.get("hubspot_created_at"),
                note_data.get("hubspot_updated_at"),
            )
            cursor.execute(sql, params)
            return True

        except mariadb.Error as e:
            logger.error(f"Failed to upsert sales_note {note_data.get('note_id')}: {e}")
            return False

        finally:
            cursor.close()

    def upsert_sales_notes_batch(
        self,
        notes: list[dict],
        error_logger=None
    ) -> tuple[int, int]:
        """
        Upsert multiple sales notes.

        Args:
            notes: List of note dictionaries
            error_logger: Optional ETLErrorLogger for logging failed records

        Returns:
            Tuple of (success_count, error_count)
        """
        success = 0
        errors = 0

        for note in notes:
            try:
                if self.upsert_sales_note(note):
                    success += 1
                else:
                    errors += 1
                    if error_logger:
                        error_logger.log_error("sales_notes", note, "Upsert returned False")
            except Exception as e:
                errors += 1
                if error_logger:
                    error_logger.log_error("sales_notes", note, str(e))

        try:
            self.conn.commit()
            logger.info(f"Upserted sales_notes: {success} success, {errors} errors")
        except mariadb.Error as e:
            logger.error(f"Failed to commit sales_notes: {e}")
            self.conn.rollback()
            raise

        return success, errors

    def upsert_sales_email(self, email_data: dict) -> bool:
        """
        Upsert a sales email record.

        Args:
            email_data: Dictionary with email information

        Returns:
            True if successful
        """
        cursor = self.conn.cursor()

        sql = """
        INSERT INTO sales_emails
        (email_id, hubspot_owner_id, email_timestamp, email_direction, email_status,
         email_subject, email_text, email_html, from_email, to_email,
         from_firstname, from_lastname, attachment_ids, contact_ids, deal_ids,
         hubspot_created_at, hubspot_updated_at)
        VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
        ON DUPLICATE KEY UPDATE
            hubspot_owner_id = COALESCE(VALUES(hubspot_owner_id), hubspot_owner_id),
            email_timestamp = COALESCE(VALUES(email_timestamp), email_timestamp),
            email_direction = COALESCE(VALUES(email_direction), email_direction),
            email_status = COALESCE(VALUES(email_status), email_status),
            email_subject = COALESCE(VALUES(email_subject), email_subject),
            email_text = COALESCE(VALUES(email_text), email_text),
            email_html = COALESCE(VALUES(email_html), email_html),
            from_email = COALESCE(VALUES(from_email), from_email),
            to_email = COALESCE(VALUES(to_email), to_email),
            from_firstname = COALESCE(VALUES(from_firstname), from_firstname),
            from_lastname = COALESCE(VALUES(from_lastname), from_lastname),
            attachment_ids = COALESCE(VALUES(attachment_ids), attachment_ids),
            contact_ids = COALESCE(VALUES(contact_ids), contact_ids),
            deal_ids = COALESCE(VALUES(deal_ids), deal_ids),
            hubspot_updated_at = VALUES(hubspot_updated_at)
        """

        try:
            contact_ids = email_data.get("contact_ids")
            deal_ids = email_data.get("deal_ids")
            attachment_ids = email_data.get("attachment_ids")

            params = (
                email_data.get("email_id"),
                email_data.get("hubspot_owner_id"),
                email_data.get("email_timestamp"),
                email_data.get("email_direction"),
                email_data.get("email_status"),
                email_data.get("email_subject"),
                email_data.get("email_text"),
                email_data.get("email_html"),
                email_data.get("from_email"),
                email_data.get("to_email"),
                email_data.get("from_firstname"),
                email_data.get("from_lastname"),
                json.dumps(attachment_ids) if attachment_ids else None,
                json.dumps(contact_ids) if contact_ids else None,
                json.dumps(deal_ids) if deal_ids else None,
                email_data.get("hubspot_created_at"),
                email_data.get("hubspot_updated_at"),
            )
            cursor.execute(sql, params)
            return True

        except mariadb.Error as e:
            logger.error(f"Failed to upsert sales_email {email_data.get('email_id')}: {e}")
            return False

        finally:
            cursor.close()

    def upsert_sales_emails_batch(
        self,
        emails: list[dict],
        error_logger=None
    ) -> tuple[int, int]:
        """
        Upsert multiple sales emails.

        Args:
            emails: List of email dictionaries
            error_logger: Optional ETLErrorLogger for logging failed records

        Returns:
            Tuple of (success_count, error_count)
        """
        success = 0
        errors = 0

        for email in emails:
            try:
                if self.upsert_sales_email(email):
                    success += 1
                else:
                    errors += 1
                    if error_logger:
                        error_logger.log_error("sales_emails", email, "Upsert returned False")
            except Exception as e:
                errors += 1
                if error_logger:
                    error_logger.log_error("sales_emails", email, str(e))

        try:
            self.conn.commit()
            logger.info(f"Upserted sales_emails: {success} success, {errors} errors")
        except mariadb.Error as e:
            logger.error(f"Failed to commit sales_emails: {e}")
            self.conn.rollback()
            raise

        return success, errors

    def get_sales_activity_counts(self) -> dict:
        """Get counts for all sales activity tables."""
        cursor = self.conn.cursor()
        try:
            counts = {}
            for table in ["sales_calls", "sales_meetings", "sales_notes", "sales_emails"]:
                cursor.execute(f"SELECT COUNT(*) FROM {table}")
                row = cursor.fetchone()
                counts[table] = row[0] if row else 0
            return counts
        finally:
            cursor.close()

    # ========== Marketing Events ==========

    def upsert_marketing_event(self, event_data: dict) -> bool:
        """
        Upsert a marketing event record.

        Args:
            event_data: Dictionary with event information

        Returns:
            True if successful
        """
        cursor = self.conn.cursor()

        sql = """
        INSERT INTO marketing_events (
            event_id, event_name, event_type, event_target, event_district, event_location,
            start_datetime, end_datetime, event_organizer, event_description, event_url,
            landing_page_url, event_status, event_cancelled, event_completed,
            mbm_type, mbm_topic, mbm_title, mbm_progress_status, product,
            registrants, attendees, no_shows, cancellations,
            hubspot_created_at, hubspot_updated_at
        )
        VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
        ON DUPLICATE KEY UPDATE
            event_name = COALESCE(VALUES(event_name), event_name),
            event_type = COALESCE(VALUES(event_type), event_type),
            event_target = COALESCE(VALUES(event_target), event_target),
            event_district = COALESCE(VALUES(event_district), event_district),
            event_location = COALESCE(VALUES(event_location), event_location),
            start_datetime = COALESCE(VALUES(start_datetime), start_datetime),
            end_datetime = COALESCE(VALUES(end_datetime), end_datetime),
            event_organizer = COALESCE(VALUES(event_organizer), event_organizer),
            event_description = COALESCE(VALUES(event_description), event_description),
            event_url = COALESCE(VALUES(event_url), event_url),
            landing_page_url = COALESCE(VALUES(landing_page_url), landing_page_url),
            event_status = COALESCE(VALUES(event_status), event_status),
            event_cancelled = VALUES(event_cancelled),
            event_completed = VALUES(event_completed),
            mbm_type = COALESCE(VALUES(mbm_type), mbm_type),
            mbm_topic = COALESCE(VALUES(mbm_topic), mbm_topic),
            mbm_title = COALESCE(VALUES(mbm_title), mbm_title),
            mbm_progress_status = COALESCE(VALUES(mbm_progress_status), mbm_progress_status),
            product = COALESCE(VALUES(product), product),
            registrants = VALUES(registrants),
            attendees = VALUES(attendees),
            no_shows = VALUES(no_shows),
            cancellations = VALUES(cancellations),
            hubspot_updated_at = VALUES(hubspot_updated_at),
            synced_at = CURRENT_TIMESTAMP
        """

        try:
            # Handle datetime objects with timezone
            def strip_tz(dt):
                if dt and hasattr(dt, 'replace'):
                    return dt.replace(tzinfo=None)
                return dt

            params = (
                event_data.get("event_id"),
                event_data.get("event_name"),
                event_data.get("event_type"),
                event_data.get("event_target"),
                event_data.get("event_district"),
                event_data.get("event_location"),
                strip_tz(event_data.get("start_datetime")),
                strip_tz(event_data.get("end_datetime")),
                event_data.get("event_organizer"),
                event_data.get("event_description"),
                event_data.get("event_url"),
                event_data.get("landing_page_url"),
                event_data.get("event_status"),
                event_data.get("event_cancelled", False),
                event_data.get("event_completed", False),
                event_data.get("mbm_type"),
                event_data.get("mbm_topic"),
                event_data.get("mbm_title"),
                event_data.get("mbm_progress_status"),
                event_data.get("product"),
                event_data.get("registrants", 0),
                event_data.get("attendees", 0),
                event_data.get("no_shows", 0),
                event_data.get("cancellations", 0),
                strip_tz(event_data.get("hubspot_created_at")),
                strip_tz(event_data.get("hubspot_updated_at")),
            )
            cursor.execute(sql, params)
            return True

        except mariadb.Error as e:
            logger.error(f"Failed to upsert marketing_event {event_data.get('event_id')}: {e}")
            return False

        finally:
            cursor.close()

    def upsert_marketing_events_batch(self, events: list[dict]) -> tuple[int, int]:
        """
        Upsert multiple marketing events.

        Args:
            events: List of event dictionaries

        Returns:
            Tuple of (success_count, error_count)
        """
        success = 0
        errors = 0

        for event in events:
            if self.upsert_marketing_event(event):
                success += 1
            else:
                errors += 1

        try:
            self.conn.commit()
            logger.info(f"Upserted marketing_events: {success} success, {errors} errors")
        except mariadb.Error as e:
            logger.error(f"Failed to commit marketing_events: {e}")
            self.conn.rollback()
            raise

        return success, errors

    def upsert_event_attendance(self, attendance_data: dict) -> bool:
        """
        Upsert an event attendance record.

        Args:
            attendance_data: Dictionary with attendance information
                - participation_id: HubSpot Participation API ID (optional)
                - lead_id: Contact ID
                - event_id: Marketing Event ID
                - event_name: Event name
                - attendance_status: REGISTERED, ATTENDED, NO_SHOW, CANCELLED
                - event_date: Event date
                - attended_at: Attendance datetime
                - attendance_duration_seconds: Duration in seconds
                - attendance_percentage: Attendance percentage
                - source: Data source

        Returns:
            True if successful
        """
        cursor = self.conn.cursor()

        sql = """
        INSERT INTO event_attendance (
            participation_id, lead_id, event_id, event_name, attendance_status,
            event_date, attended_at, attendance_duration_seconds, attendance_percentage, source
        )
        VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
        ON DUPLICATE KEY UPDATE
            event_name = COALESCE(VALUES(event_name), event_name),
            attendance_status = COALESCE(VALUES(attendance_status), attendance_status),
            attended_at = COALESCE(VALUES(attended_at), attended_at),
            attendance_duration_seconds = COALESCE(VALUES(attendance_duration_seconds), attendance_duration_seconds),
            attendance_percentage = COALESCE(VALUES(attendance_percentage), attendance_percentage),
            source = COALESCE(VALUES(source), source),
            synced_at = CURRENT_TIMESTAMP
        """

        try:
            # Parse event_date
            event_date = attendance_data.get("event_date")
            if isinstance(event_date, str) and event_date:
                try:
                    if "T" in event_date:
                        event_date = datetime.fromisoformat(event_date.replace("Z", "+00:00")).date()
                    else:
                        event_date = datetime.strptime(event_date[:10], "%Y-%m-%d").date()
                except (ValueError, TypeError):
                    event_date = None
            elif hasattr(event_date, 'date'):
                # datetime object - extract date
                event_date = event_date if isinstance(event_date, date) else event_date.date()

            # Parse attended_at
            attended_at = attendance_data.get("attended_at")
            if isinstance(attended_at, str) and attended_at:
                try:
                    attended_at = datetime.fromisoformat(attended_at.replace("Z", "+00:00"))
                except (ValueError, TypeError):
                    attended_at = None

            params = (
                attendance_data.get("participation_id"),
                attendance_data.get("lead_id"),
                attendance_data.get("event_id"),
                attendance_data.get("event_name"),
                attendance_data.get("attendance_status", "ATTENDED"),
                event_date,
                attended_at,
                attendance_data.get("attendance_duration_seconds"),
                attendance_data.get("attendance_percentage"),
                attendance_data.get("source", "hubspot_participation_api"),
            )
            cursor.execute(sql, params)
            return True

        except mariadb.Error as e:
            logger.error(f"Failed to upsert event_attendance: {e}")
            return False

        finally:
            cursor.close()

    def upsert_event_attendance_batch(self, attendances: list[dict]) -> tuple[int, int]:
        """
        Upsert multiple event attendance records.

        Args:
            attendances: List of attendance dictionaries

        Returns:
            Tuple of (success_count, error_count)
        """
        success = 0
        errors = 0

        for attendance in attendances:
            if self.upsert_event_attendance(attendance):
                success += 1
            else:
                errors += 1

        try:
            self.conn.commit()
            logger.info(f"Upserted event_attendance: {success} success, {errors} errors")
        except mariadb.Error as e:
            logger.error(f"Failed to commit event_attendance: {e}")
            self.conn.rollback()
            raise

        return success, errors

    def get_marketing_event_count(self) -> int:
        """Get total count of marketing events."""
        cursor = self.conn.cursor()
        try:
            cursor.execute("SELECT COUNT(*) FROM marketing_events")
            row = cursor.fetchone()
            return row[0] if row else 0
        finally:
            cursor.close()

    def get_event_attendance_count(self) -> int:
        """Get total count of event attendance records."""
        cursor = self.conn.cursor()
        try:
            cursor.execute("SELECT COUNT(*) FROM event_attendance")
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
