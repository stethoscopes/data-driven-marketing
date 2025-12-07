"""
HubSpot Company Data Analyzer

HubSpot Company 데이터를 샘플링하여 각 필드의 값 채움 비율을 분석합니다.

Usage:
    python -m src.engagement_etl.analyze_company_data
"""

import os
import json
import logging
import time
from typing import Optional
from datetime import datetime
from collections import defaultdict

import requests

logging.basicConfig(
    level=logging.INFO,
    format="%(asctime)s - %(levelname)s - %(message)s"
)
logger = logging.getLogger(__name__)


class HubSpotCompanyDataAnalyzer:
    """HubSpot Company 데이터 분석 클라이언트"""

    COMPANIES_URL = "https://api.hubapi.com/crm/v3/objects/companies"
    PROPERTIES_FILE = os.path.join(
        os.path.dirname(os.path.abspath(__file__)),
        "company_properties.json"
    )

    def __init__(self, api_key: str = None):
        """
        HubSpot 데이터 분석기 초기화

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

    def load_property_names(self) -> list[str]:
        """
        저장된 속성 정의에서 속성 이름 목록 로드

        Returns:
            속성 이름 리스트
        """
        if not os.path.exists(self.PROPERTIES_FILE):
            logger.error(f"Properties file not found: {self.PROPERTIES_FILE}")
            logger.info("Run explore_company_properties.py first to generate the file.")
            return []

        with open(self.PROPERTIES_FILE, "r", encoding="utf-8") as f:
            data = json.load(f)

        properties = data.get("all_properties", [])
        return [p.get("name") for p in properties if p.get("name")]

    def fetch_companies(self, properties: list[str], limit: Optional[int] = None) -> list[dict]:
        """
        Company 데이터 조회

        Args:
            properties: 조회할 속성 목록
            limit: 최대 조회 수 (None이면 전체)

        Returns:
            Company 데이터 리스트
        """
        all_companies = []
        after = None
        batch_count = 0

        # API는 한번에 최대 100개의 properties만 요청 가능
        # 속성을 여러 그룹으로 나눠서 요청해야 함
        # 하지만 간단하게 핵심 속성만 요청하자

        # 핵심 속성 우선 선별 (100개 이내)
        core_properties = self._select_core_properties(properties)
        logger.info(f"Fetching companies with {len(core_properties)} core properties")

        while True:
            params = {
                "limit": 100,
                "properties": ",".join(core_properties),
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

                companies = data.get("results", [])
                all_companies.extend(companies)
                batch_count += 1

                logger.info(f"Fetched batch {batch_count}: {len(companies)} companies (total: {len(all_companies)})")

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

                time.sleep(0.2)  # Rate limiting

            except requests.exceptions.RequestException as e:
                logger.error(f"Failed to fetch companies: {e}")
                break

        logger.info(f"Fetched {len(all_companies)} companies in {batch_count} batches")
        return all_companies

    def _select_core_properties(self, all_properties: list[str]) -> list[str]:
        """
        API 제한을 고려하여 핵심 속성 선별 (최대 100개)

        Args:
            all_properties: 전체 속성 목록

        Returns:
            핵심 속성 목록
        """
        # 우선순위 높은 속성들
        priority_properties = [
            # 식별자
            "name", "domain", "hs_object_id",
            # 기본 정보
            "industry", "numberofemployees", "annualrevenue", "company_size",
            "city", "state", "country", "address", "zip", "phone", "website",
            # 라이프사이클
            "lifecyclestage", "hs_lead_status", "type",
            # 소유자
            "hubspot_owner_id", "ownername", "owneremail",
            # 날짜
            "createdate", "hs_lastmodifieddate", "closedate",
            "first_contact_createdate", "first_deal_created_date",
            # 활동
            "notes_last_contacted", "notes_last_updated",
            "hs_last_sales_activity_timestamp", "hs_last_sales_activity_type",
            "num_associated_contacts", "num_associated_deals",
            "hs_analytics_num_page_views", "hs_analytics_num_visits",
            # 딜 정보
            "hs_num_open_deals", "hs_total_deal_value", "recent_deal_amount",
            # 소셜
            "linkedin_company_page", "facebook_company_page",
            # 분석
            "hs_analytics_source", "hs_analytics_latest_source",
            # 기타
            "description", "about_us", "founded_year", "total_revenue",
        ]

        # 우선순위 속성 중 실제 존재하는 것만 선택
        core = [p for p in priority_properties if p in all_properties]

        # 나머지 속성 중 일부 추가 (100개까지)
        remaining = [p for p in all_properties if p not in core]
        remaining_count = min(100 - len(core), len(remaining))
        core.extend(remaining[:remaining_count])

        return core[:100]

    def analyze_field_population(self, companies: list[dict]) -> dict:
        """
        각 필드의 값 채움 비율 분석

        Args:
            companies: Company 데이터 리스트

        Returns:
            분석 결과 딕셔너리
        """
        if not companies:
            return {}

        total = len(companies)
        field_stats = defaultdict(lambda: {"count": 0, "samples": []})

        for company in companies:
            properties = company.get("properties", {})
            for field, value in properties.items():
                if value is not None and value != "":
                    field_stats[field]["count"] += 1
                    # 샘플 값 저장 (최대 3개)
                    if len(field_stats[field]["samples"]) < 3:
                        sample = str(value)[:100]  # 100자로 제한
                        if sample not in field_stats[field]["samples"]:
                            field_stats[field]["samples"].append(sample)

        # 비율 계산 및 정렬
        results = []
        for field, stats in field_stats.items():
            fill_rate = (stats["count"] / total) * 100
            results.append({
                "field": field,
                "filled_count": stats["count"],
                "total_count": total,
                "fill_rate": round(fill_rate, 2),
                "samples": stats["samples"],
            })

        # 채움 비율 기준 내림차순 정렬
        results.sort(key=lambda x: -x["fill_rate"])

        return {
            "total_companies": total,
            "analyzed_at": datetime.now().isoformat(),
            "fields": results,
        }

    def print_analysis(self, analysis: dict, min_fill_rate: float = 10.0):
        """
        분석 결과 출력

        Args:
            analysis: 분석 결과
            min_fill_rate: 출력할 최소 채움 비율 (%)
        """
        print("\n" + "=" * 100)
        print("HubSpot Company Data Analysis")
        print("=" * 100)

        total = analysis.get("total_companies", 0)
        fields = analysis.get("fields", [])

        print(f"\n분석 대상: {total}개 Company")
        print(f"분석된 필드 수: {len(fields)}개")

        # 채움 비율별 그룹화
        high_fill = [f for f in fields if f["fill_rate"] >= 80]
        medium_fill = [f for f in fields if 30 <= f["fill_rate"] < 80]
        low_fill = [f for f in fields if min_fill_rate <= f["fill_rate"] < 30]

        print(f"\n채움 비율 분포:")
        print(f"  - 80% 이상: {len(high_fill)}개 필드")
        print(f"  - 30-80%: {len(medium_fill)}개 필드")
        print(f"  - {min_fill_rate}-30%: {len(low_fill)}개 필드")

        print(f"\n" + "-" * 100)
        print("높은 채움 비율 필드 (80% 이상) - 스키마에 포함 권장")
        print("-" * 100)
        self._print_fields_table(high_fill)

        print(f"\n" + "-" * 100)
        print("중간 채움 비율 필드 (30-80%) - 선택적 포함")
        print("-" * 100)
        self._print_fields_table(medium_fill)

        if low_fill:
            print(f"\n" + "-" * 100)
            print(f"낮은 채움 비율 필드 ({min_fill_rate}-30%) - 참고용")
            print("-" * 100)
            self._print_fields_table(low_fill[:20])  # 상위 20개만

    def _print_fields_table(self, fields: list[dict]):
        """필드 테이블 출력"""
        if not fields:
            print("  (없음)")
            return

        print(f"{'필드명':<45} {'채움률':>8} {'개수':>10}  샘플값")
        print("-" * 100)
        for f in fields:
            samples = ", ".join(f["samples"][:2])[:40]
            print(f"{f['field']:<45} {f['fill_rate']:>7.1f}% {f['filled_count']:>10}  {samples}")

    def export_analysis(self, analysis: dict, filepath: str):
        """
        분석 결과를 JSON 파일로 저장

        Args:
            analysis: 분석 결과
            filepath: 저장 경로
        """
        with open(filepath, "w", encoding="utf-8") as f:
            json.dump(analysis, f, ensure_ascii=False, indent=2)

        logger.info(f"Analysis exported to {filepath}")


def main():
    """메인 실행 함수"""
    analyzer = HubSpotCompanyDataAnalyzer()

    # 속성 목록 로드
    properties = analyzer.load_property_names()
    if not properties:
        return

    logger.info(f"Loaded {len(properties)} property names")

    # Company 데이터 조회 (전체 또는 제한된 수)
    # 전체 데이터를 조회하려면 limit=None으로 설정
    companies = analyzer.fetch_companies(properties, limit=None)

    if not companies:
        logger.error("No companies fetched. Check API key and permissions.")
        return

    # 분석 수행
    analysis = analyzer.analyze_field_population(companies)

    # 결과 출력
    analyzer.print_analysis(analysis, min_fill_rate=5.0)

    # JSON 파일로 저장
    output_dir = os.path.dirname(os.path.abspath(__file__))
    output_file = os.path.join(output_dir, "company_data_analysis.json")
    analyzer.export_analysis(analysis, output_file)

    print(f"\n상세 분석 결과가 {output_file}에 저장되었습니다.")


if __name__ == "__main__":
    main()
