"""
HubSpot Company Properties Explorer

HubSpot Company Object에서 사용 가능한 모든 속성 정의를 조회합니다.

Usage:
    python -m src.engagement_etl.explore_company_properties
"""

import os
import json
import logging
from typing import Optional
from datetime import datetime

import requests

logging.basicConfig(
    level=logging.INFO,
    format="%(asctime)s - %(levelname)s - %(message)s"
)
logger = logging.getLogger(__name__)


class HubSpotCompanyPropertiesExplorer:
    """HubSpot Company 속성 탐색 클라이언트"""

    PROPERTIES_URL = "https://api.hubapi.com/crm/v3/properties/companies"

    def __init__(self, api_key: str = None):
        """
        HubSpot 속성 탐색기 초기화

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

    def fetch_all_properties(self) -> list[dict]:
        """
        모든 Company 속성 정의 조회

        Returns:
            속성 정의 리스트
        """
        logger.info("Fetching all Company properties from HubSpot...")

        try:
            response = requests.get(
                self.PROPERTIES_URL,
                headers=self.headers,
                timeout=30
            )
            response.raise_for_status()
            data = response.json()

            properties = data.get("results", [])
            logger.info(f"Fetched {len(properties)} Company properties")
            return properties

        except requests.exceptions.RequestException as e:
            logger.error(f"Failed to fetch properties: {e}")
            return []

    def categorize_properties(self, properties: list[dict]) -> dict:
        """
        속성을 그룹별로 분류

        Args:
            properties: 속성 정의 리스트

        Returns:
            그룹별로 분류된 속성 딕셔너리
        """
        categorized = {}

        for prop in properties:
            group = prop.get("groupName", "ungrouped")
            if group not in categorized:
                categorized[group] = []

            categorized[group].append({
                "name": prop.get("name"),
                "label": prop.get("label"),
                "type": prop.get("type"),
                "fieldType": prop.get("fieldType"),
                "description": prop.get("description", ""),
                "hubspotDefined": prop.get("hubspotDefined", False),
                "hasUniqueValue": prop.get("hasUniqueValue", False),
                "calculated": prop.get("calculated", False),
            })

        return categorized

    def print_summary(self, properties: list[dict]):
        """
        속성 요약 출력

        Args:
            properties: 속성 정의 리스트
        """
        print("\n" + "=" * 80)
        print("HubSpot Company Properties Summary")
        print("=" * 80)

        # 기본 통계
        total = len(properties)
        hubspot_defined = sum(1 for p in properties if p.get("hubspotDefined"))
        custom = total - hubspot_defined

        print(f"\n총 속성 수: {total}")
        print(f"  - HubSpot 정의: {hubspot_defined}")
        print(f"  - 커스텀 속성: {custom}")

        # 타입별 통계
        types = {}
        for p in properties:
            t = p.get("type", "unknown")
            types[t] = types.get(t, 0) + 1

        print(f"\n속성 타입별 분포:")
        for t, count in sorted(types.items(), key=lambda x: -x[1]):
            print(f"  - {t}: {count}")

        # 그룹별 분류
        categorized = self.categorize_properties(properties)

        print(f"\n그룹별 속성:")
        for group, props in sorted(categorized.items()):
            print(f"\n[{group}] ({len(props)}개)")
            for prop in sorted(props, key=lambda x: x["name"]):
                hs_mark = "(HS)" if prop["hubspotDefined"] else "(Custom)"
                print(f"  - {prop['name']}: {prop['label']} [{prop['type']}] {hs_mark}")

    def export_to_json(self, properties: list[dict], filepath: str):
        """
        속성 정의를 JSON 파일로 저장

        Args:
            properties: 속성 정의 리스트
            filepath: 저장 경로
        """
        categorized = self.categorize_properties(properties)
        export_data = {
            "exported_at": datetime.now().isoformat(),
            "total_count": len(properties),
            "hubspot_defined_count": sum(1 for p in properties if p.get("hubspotDefined")),
            "custom_count": sum(1 for p in properties if not p.get("hubspotDefined")),
            "properties_by_group": categorized,
            "all_properties": properties,
        }

        with open(filepath, "w", encoding="utf-8") as f:
            json.dump(export_data, f, ensure_ascii=False, indent=2)

        logger.info(f"Properties exported to {filepath}")


def main():
    """메인 실행 함수"""
    explorer = HubSpotCompanyPropertiesExplorer()

    # 속성 조회
    properties = explorer.fetch_all_properties()

    if not properties:
        logger.error("No properties fetched. Check API key and permissions.")
        return

    # 요약 출력
    explorer.print_summary(properties)

    # JSON 파일로 저장
    output_dir = os.path.dirname(os.path.abspath(__file__))
    output_file = os.path.join(output_dir, "company_properties.json")
    explorer.export_to_json(properties, output_file)

    print(f"\n상세 속성 정보가 {output_file}에 저장되었습니다.")


if __name__ == "__main__":
    main()
