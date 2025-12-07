"""
HubSpot Deals API Client

HubSpot CRM에서 Deal 데이터를 조회하고 변환합니다.
"""

import os
import logging
import time
from typing import Optional
from datetime import datetime

import requests

from src.engagement_etl.deal_stage_mapper import map_deal_stage
from src.engagement_etl.pipeline_mapper import map_pipeline

logger = logging.getLogger(__name__)


class HubSpotDealsClient:
    """HubSpot Deals API 클라이언트"""

    DEALS_URL = "https://api.hubapi.com/crm/v3/objects/deals"
    SEARCH_URL = "https://api.hubapi.com/crm/v3/objects/deals/search"

    # 조회할 Deal 속성 목록
    DEAL_PROPERTIES = [
        "dealname",
        "amount",
        "dealstage",
        "pipeline",
        "closedate",
        "hs_is_closed",
        "hs_is_closed_won",
        "hubspot_owner_id",
        "createdate",
        "hs_lastmodifieddate",
        # Sales Aggregate 매핑용 추가 속성 (2025-12-07)
        "confirmation_of_sales_secured",  # 판매가능성 (확정/확보/가능성중간/가능성낮음/미정)
        "deal_status",  # Deal Status (AA, M, D1-3, I1-2)
        "hs_deal_stage_probability",  # Deal probability (0-100)
        "considered_product",  # 도입고려제품 (inHR+, ATS, 역량검사, 매칭)
        "customer_response_status_for_quote",  # 고객회신상태
        "decision_maker_approval_status",  # 결정권자승인상태
        "contract_amount_at_list_price",  # 계약금액_정가
        "discount_application_status",  # 할인적용여부
        "expected_implementation_date",  # 도입예정시기
        "hs_forecast_amount",  # 예측 금액
        "hs_forecast_probability",  # 예측 확률
        "follow_up_status",  # 팔로업 여부
        "follow_up_1",  # 팔로업 상태 요약
        "hs_is_stalled",  # 정체 여부
        "product_hr",  # 제품 (레거시)
        # 영업팀 주관 평가 필드 (2025-12-07)
        "customer_response_rating",  # 고객반응 (상/중/하)
        "interested_features",  # 관심기능 (자유 입력)
    ]

    def __init__(self, api_key: str = None):
        """
        HubSpot Deals 클라이언트 초기화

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

    def fetch_all_deals(self, updated_after: Optional[datetime] = None, limit: Optional[int] = None) -> list[dict]:
        """
        모든 Deal 조회 (증분 동기화 지원)

        Args:
            updated_after: 이 시간 이후 수정된 Deal만 조회
            limit: 최대 조회 건수 (None이면 전체 조회)

        Returns:
            변환된 Deal 딕셔너리 리스트
        """
        all_deals = []
        after = None
        batch_count = 0

        logger.info(f"Fetching deals from HubSpot" +
                   (f" (updated after {updated_after})" if updated_after else " (full sync)"))

        while True:
            params = {
                "limit": 100,
                "properties": ",".join(self.DEAL_PROPERTIES),
                "associations": "contacts",
            }
            if after:
                params["after"] = after

            try:
                response = requests.get(self.DEALS_URL, headers=self.headers, params=params)
                response.raise_for_status()
                data = response.json()

                results = data.get("results", [])

                for deal in results:
                    # 증분 필터링 (API에서 필터링이 안 되는 경우 클라이언트에서 처리)
                    if updated_after:
                        modified_str = deal.get("properties", {}).get("hs_lastmodifieddate")
                        if modified_str:
                            try:
                                modified = datetime.fromisoformat(modified_str.replace("Z", "+00:00"))
                                if modified.replace(tzinfo=None) < updated_after:
                                    continue
                            except (ValueError, TypeError):
                                pass

                    transformed = self._transform_deal(deal)
                    all_deals.append(transformed)

                batch_count += 1
                if batch_count % 10 == 0:
                    logger.info(f"Fetched {len(all_deals)} deals so far...")

                # 페이지네이션
                paging = data.get("paging", {})
                after = paging.get("next", {}).get("after")

                if not after:
                    break

                # Limit 도달 시 종료
                if limit and len(all_deals) >= limit:
                    all_deals = all_deals[:limit]
                    break

                time.sleep(0.05)  # Rate limiting

            except requests.exceptions.RequestException as e:
                logger.error(f"Failed to fetch deals: {e}")
                raise

        logger.info(f"Total deals fetched: {len(all_deals)}")
        return all_deals

    def _transform_deal(self, deal: dict) -> dict:
        """
        HubSpot Deal을 DB 스키마에 맞게 변환

        Args:
            deal: HubSpot API 응답의 Deal 객체

        Returns:
            DB 저장용 딕셔너리
        """
        props = deal.get("properties", {})

        # Contact associations 추출
        associations = deal.get("associations", {})
        contact_results = associations.get("contacts", {}).get("results", [])
        contact_ids = [assoc["id"] for assoc in contact_results]

        # Stage 매핑
        stage_id = props.get("dealstage")
        stage_label = map_deal_stage(stage_id)

        # Pipeline 매핑
        pipeline_id = props.get("pipeline")
        pipeline_label = map_pipeline(pipeline_id)

        # 금액 파싱
        amount = None
        if props.get("amount"):
            try:
                amount = float(props.get("amount"))
            except (ValueError, TypeError):
                pass

        # close_date 파싱
        close_date = None
        if props.get("closedate"):
            try:
                close_date = props.get("closedate")[:10]  # YYYY-MM-DD만 추출
            except (TypeError, IndexError):
                pass

        # 추가 속성 파싱
        def parse_float(value):
            if value is None or value == "":
                return None
            try:
                return float(value)
            except (ValueError, TypeError):
                return None

        def parse_bool(value):
            if value is None:
                return None
            if isinstance(value, bool):
                return value
            return str(value).lower() in ("true", "yes", "1")

        # 추가 속성을 JSON으로 저장 (레거시용)
        extra_props = {
            "product_hr": props.get("product_hr"),
        }
        # None 값 제거
        extra_props = {k: v for k, v in extra_props.items() if v is not None}

        return {
            "deal_id": deal["id"],
            "deal_name": props.get("dealname"),
            "amount": amount,
            "deal_stage": stage_label,
            "pipeline_id": pipeline_label,
            "close_date": close_date,
            "is_closed": props.get("hs_is_closed") == "true",
            "is_won": props.get("hs_is_closed_won") == "true",
            "hubspot_owner_id": props.get("hubspot_owner_id"),
            "hubspot_created_at": props.get("createdate"),
            "hubspot_updated_at": props.get("hs_lastmodifieddate"),
            "contact_ids": contact_ids,
            "properties": extra_props if extra_props else None,
            # Sales Aggregate 매핑용 추가 필드
            "confirmation_of_sales_secured": props.get("confirmation_of_sales_secured"),
            "deal_status_custom": props.get("deal_status"),
            "deal_stage_probability": parse_float(props.get("hs_deal_stage_probability")),
            "considered_product": props.get("considered_product"),
            "customer_response_status": props.get("customer_response_status_for_quote"),
            "decision_maker_approval_status": props.get("decision_maker_approval_status"),
            "contract_amount_list_price": parse_float(props.get("contract_amount_at_list_price")),
            "discount_applied": parse_bool(props.get("discount_application_status")),
            "expected_implementation_date": props.get("expected_implementation_date")[:10] if props.get("expected_implementation_date") else None,
            "forecast_amount": parse_float(props.get("hs_forecast_amount")),
            "forecast_probability": parse_float(props.get("hs_forecast_probability")),
            "follow_up_status": parse_bool(props.get("follow_up_status")),
            "follow_up_summary": props.get("follow_up_1"),
            "is_stalled": parse_bool(props.get("hs_is_stalled")),
            # 영업팀 주관 평가 필드
            "customer_response_rating": props.get("customer_response_rating"),
            "interested_features": props.get("interested_features"),
        }

    def fetch_deal_by_id(self, deal_id: str) -> Optional[dict]:
        """
        특정 Deal 조회

        Args:
            deal_id: HubSpot Deal ID

        Returns:
            변환된 Deal 딕셔너리 또는 None
        """
        try:
            params = {
                "properties": ",".join(self.DEAL_PROPERTIES),
                "associations": "contacts",
            }
            response = requests.get(
                f"{self.DEALS_URL}/{deal_id}",
                headers=self.headers,
                params=params
            )
            response.raise_for_status()
            deal = response.json()
            return self._transform_deal(deal)

        except requests.exceptions.RequestException as e:
            logger.error(f"Failed to fetch deal {deal_id}: {e}")
            return None
