"""
HubSpot Companies API Client

HubSpot CRM에서 Company 데이터를 조회하고 변환합니다.
"""

import os
import logging
import time
from typing import Optional
from datetime import datetime
from decimal import Decimal

import requests

logger = logging.getLogger(__name__)


class HubSpotCompaniesClient:
    """HubSpot Companies API 클라이언트"""

    COMPANIES_URL = "https://api.hubapi.com/crm/v3/objects/companies"
    SEARCH_URL = "https://api.hubapi.com/crm/v3/objects/companies/search"

    # 조회할 Company 속성 목록 (분석 결과 기반)
    COMPANY_PROPERTIES = [
        # 기본 정보 (필수)
        "hs_object_id",
        "name",
        "domain",
        "website",
        "lifecyclestage",
        "hubspot_owner_id",
        "company_size",
        # 연결 정보
        "num_associated_contacts",
        "num_associated_deals",
        # 선택 정보
        "numberofemployees",
        "companynumber2023",  # 사업자등록번호
        "address",
        "city",
        "country",
        "industry",
        "annualrevenue",
        # 분석 정보
        "description",
        "company_type",
        "hs_analytics_source",
        "hs_analytics_latest_source",
        # 타임스탬프
        "createdate",
        "hs_lastmodifieddate",
        "first_contact_createdate",
        "first_deal_created_date",
        # Sales Aggregate 매핑용 추가 필드 (2025-12-07)
        "company_products",  # 보유제품
        "r_",  # 업종 (segment)
        "hdot_customer_product",  # [HDOT] 제품
        "hdot_customer_type",  # [HDOT] 고객 분류
        "hdot_recruitment_customer_type",  # [HDOT] 채용 고객 분류
        "hdot_evaluation_customer_type",  # [HDOT] 성과 고객 분류
        "startdate_competency_test",  # [HDOT] 계약 시작일_역량검사
        "startdate_ats",  # [HDOT] 계약 시작일_ATS
        "since_competency_test",  # [HDOT] 계약 유지 기간_역량검사
        "since_ats",  # [HDOT] 계약 유지 기간_ATS
        "total_usage_competency_test",  # [HDOT] 누적 사용량_역량검사
        "total_usage_ats",  # [HDOT] 누적 사용량_ATS
        "usage_ratex100_competency_test",  # [HDOT] 사용률_역량검사
        "usage_ratex100_ats",  # [HDOT] 사용률_ATS
    ]

    def __init__(self, api_key: str = None):
        """
        HubSpot Companies 클라이언트 초기화

        Args:
            api_key: HubSpot Private App 토큰. 없으면 환경변수에서 읽음.
        """
        self.api_key = api_key or os.getenv("HUBSPOT_API_KEY")
        if not self.api_key:
            raise ValueError("HubSpot API key is required. Set HUBSPOT_API_KEY environment variable.")

        self.headers = {
            "Authorization": f"Bearer {self.api_key}",
            "Content-Type": "application/json"
        }

    def fetch_all_companies(
        self,
        updated_after: Optional[datetime] = None,
        limit: Optional[int] = None
    ) -> list[dict]:
        """
        모든 Company 조회 (증분 동기화 지원)

        Args:
            updated_after: 이 시간 이후 수정된 Company만 조회
            limit: 최대 조회 건수 (None이면 전체 조회)

        Returns:
            변환된 Company 딕셔너리 리스트
        """
        all_companies = []
        after = None
        batch_count = 0

        logger.info(
            f"Fetching companies from HubSpot" +
            (f" (updated after {updated_after})" if updated_after else " (full sync)")
        )

        while True:
            params = {
                "limit": 100,
                "properties": ",".join(self.COMPANY_PROPERTIES),
            }
            if after:
                params["after"] = after

            try:
                response = requests.get(
                    self.COMPANIES_URL,
                    headers=self.headers,
                    params=params,
                    timeout=60
                )
                response.raise_for_status()
                data = response.json()

                results = data.get("results", [])
                batch_count += 1

                for company in results:
                    # 증분 필터링
                    if updated_after:
                        modified_str = company.get("properties", {}).get("hs_lastmodifieddate")
                        if modified_str:
                            try:
                                modified = datetime.fromisoformat(modified_str.replace("Z", "+00:00"))
                                if modified.replace(tzinfo=None) <= updated_after:
                                    continue
                            except (ValueError, TypeError):
                                pass

                    transformed = self._transform_company(company)
                    if transformed:
                        all_companies.append(transformed)

                logger.info(f"Fetched batch {batch_count}: {len(results)} companies (total: {len(all_companies)})")

                # Limit 체크
                if limit and len(all_companies) >= limit:
                    all_companies = all_companies[:limit]
                    break

                # Pagination
                paging = data.get("paging", {})
                next_link = paging.get("next", {})
                after = next_link.get("after")

                if not after:
                    break

                time.sleep(0.1)  # Rate limiting

            except requests.exceptions.RequestException as e:
                logger.error(f"Failed to fetch companies: {e}")
                break

        logger.info(f"Fetched {len(all_companies)} companies in {batch_count} batches")
        return all_companies

    def fetch_company_by_id(self, company_id: str) -> Optional[dict]:
        """
        특정 Company 조회

        Args:
            company_id: HubSpot Company ID

        Returns:
            변환된 Company 딕셔너리 또는 None
        """
        try:
            params = {
                "properties": ",".join(self.COMPANY_PROPERTIES),
            }
            response = requests.get(
                f"{self.COMPANIES_URL}/{company_id}",
                headers=self.headers,
                params=params,
                timeout=30
            )
            response.raise_for_status()
            company = response.json()
            return self._transform_company(company)

        except requests.exceptions.RequestException as e:
            logger.error(f"Failed to fetch company {company_id}: {e}")
            return None

    def _transform_company(self, company: dict) -> Optional[dict]:
        """
        HubSpot Company를 내부 스키마로 변환

        Args:
            company: HubSpot API 응답 데이터

        Returns:
            변환된 Company 딕셔너리
        """
        props = company.get("properties", {})
        company_id = company.get("id") or props.get("hs_object_id")

        if not company_id:
            return None

        # 숫자 필드 변환
        def parse_int(value):
            if value is None or value == "":
                return None
            try:
                return int(float(value))
            except (ValueError, TypeError):
                return None

        def parse_decimal(value):
            if value is None or value == "":
                return None
            try:
                return Decimal(str(value))
            except (ValueError, TypeError):
                return None

        def parse_datetime(value):
            if value is None or value == "":
                return None
            try:
                return datetime.fromisoformat(value.replace("Z", "+00:00"))
            except (ValueError, TypeError):
                return None

        def parse_date(value):
            if value is None or value == "":
                return None
            try:
                # Handle both datetime and date strings
                if "T" in str(value):
                    return datetime.fromisoformat(value.replace("Z", "+00:00")).date()
                return datetime.strptime(str(value)[:10], "%Y-%m-%d").date()
            except (ValueError, TypeError):
                return None

        return {
            "company_id": str(company_id),
            "name": props.get("name"),
            "domain": props.get("domain"),
            "website": props.get("website"),
            "lifecyclestage": props.get("lifecyclestage"),
            "hubspot_owner_id": props.get("hubspot_owner_id"),
            "company_size": props.get("company_size"),
            "num_associated_contacts": parse_int(props.get("num_associated_contacts")),
            "num_associated_deals": parse_int(props.get("num_associated_deals")),
            "numberofemployees": parse_int(props.get("numberofemployees")),
            "business_registration_number": props.get("companynumber2023"),
            "address": props.get("address"),
            "city": props.get("city"),
            "country": props.get("country"),
            "industry": props.get("industry"),
            "annualrevenue": parse_decimal(props.get("annualrevenue")),
            "description": props.get("description"),
            "company_type": props.get("company_type"),
            "hs_analytics_source": props.get("hs_analytics_source"),
            "hs_analytics_latest_source": props.get("hs_analytics_latest_source"),
            "hubspot_created_at": parse_datetime(props.get("createdate")),
            "hubspot_updated_at": parse_datetime(props.get("hs_lastmodifieddate")),
            "first_contact_createdate": parse_datetime(props.get("first_contact_createdate")),
            "first_deal_created_date": parse_datetime(props.get("first_deal_created_date")),
            # Sales Aggregate 매핑용 추가 필드
            "company_products": props.get("company_products"),
            "segment": props.get("r_"),  # 업종
            "hdot_customer_product": props.get("hdot_customer_product"),
            "hdot_customer_type": props.get("hdot_customer_type"),
            "hdot_recruitment_customer_type": props.get("hdot_recruitment_customer_type"),
            "hdot_evaluation_customer_type": props.get("hdot_evaluation_customer_type"),
            "startdate_competency_test": parse_date(props.get("startdate_competency_test")),
            "startdate_ats": parse_date(props.get("startdate_ats")),
            "since_competency_test": parse_date(props.get("since_competency_test")),
            "since_ats": parse_date(props.get("since_ats")),
            "total_usage_competency_test": parse_int(props.get("total_usage_competency_test")),
            "total_usage_ats": parse_int(props.get("total_usage_ats")),
            "usage_rate_competency_test": parse_decimal(props.get("usage_ratex100_competency_test")),
            "usage_rate_ats": parse_decimal(props.get("usage_ratex100_ats")),
        }


# CLI 테스트용
if __name__ == "__main__":
    import json

    logging.basicConfig(level=logging.INFO)

    client = HubSpotCompaniesClient()
    companies = client.fetch_all_companies(limit=10)

    print(f"\nFetched {len(companies)} companies:")
    for c in companies[:3]:
        print(json.dumps(c, default=str, ensure_ascii=False, indent=2))
