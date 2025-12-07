#!/usr/bin/env python3
"""
Sales Aggregate 엑셀 출력 스크립트

MariaDB 데이터를 기반으로 Sales Aggregate 형식의 엑셀 파일을 출력합니다.

Usage:
    python -m src.engagement_etl.export_sales_aggregate [--output OUTPUT_PATH]
"""

import os
import sys
import argparse
import logging
from datetime import datetime
from pathlib import Path
from decimal import Decimal

project_root = Path(__file__).parent.parent.parent
sys.path.insert(0, str(project_root))

from dotenv import load_dotenv
import mariadb
from openpyxl import Workbook
from openpyxl.styles import Font, Alignment, Border, Side, PatternFill
from openpyxl.utils import get_column_letter

logging.basicConfig(
    level=logging.INFO,
    format="%(asctime)s - %(name)s - %(levelname)s - %(message)s",
)
logger = logging.getLogger(__name__)

# MariaDB 설정
MARIADB_CONFIG = {
    'host': os.getenv('MARIADB_HOST', '127.0.0.1'),
    'port': int(os.getenv('MARIADB_PORT', 3306)),
    'user': os.getenv('MARIADB_USER', 'root'),
    'password': os.getenv('MARIADB_PASSWORD', 'rootpassword'),
    'database': os.getenv('MARIADB_DATABASE', 'engagement_dw')
}


def get_connection():
    """MariaDB 연결"""
    load_dotenv()
    return mariadb.connect(**MARIADB_CONFIG)


def calculate_trust_level(score: float) -> str:
    """
    신뢰레벨 계산
    0-30 -> P3, 31-70 -> P2, 71-100 -> P1
    """
    if score is None:
        return ""
    if score <= 30:
        return "P3"
    elif score <= 70:
        return "P2"
    else:
        return "P1"


def calculate_simulation(amount: float, probability: str) -> float:
    """
    시뮬레이션 계산: 매출 × 가능성%

    probability 값:
    - 'very_high' / 'high' -> 80%
    - 'likely' -> 50%
    - 'low' / 'very_low' -> 20%
    """
    if amount is None:
        return 0.0

    prob_map = {
        'very_high': 0.9,
        'high': 0.8,
        'likely': 0.5,
        'low': 0.3,
        'very_low': 0.1,
    }
    prob = prob_map.get(probability, 0.5) if probability else 0.5
    return float(amount) * prob


def format_deal_stage_flag(stage: str, target_stages: list) -> str:
    """Deal Stage에 해당하면 'O' 반환"""
    if stage and stage.lower() in [s.lower() for s in target_stages]:
        return "O"
    return ""


def format_customer_response(rating: str) -> str:
    """고객반응 한글 변환"""
    mapping = {
        'sang': '상',
        'jung': '중',
        'ha': '하',
    }
    return mapping.get(rating, rating or "")


def fetch_companies_with_trust(conn) -> list[dict]:
    """기업 정보 + 신뢰형성 데이터 조회"""
    cursor = conn.cursor(dictionary=True)

    query = """
    SELECT
        c.company_id,
        c.name as company_name,
        c.company_size,
        c.segment,
        c.company_products,
        c.hubspot_owner_id,
        u.firstname as owner_firstname,
        u.lastname as owner_lastname,
        MAX(CASE WHEN l.hdot_email_agreement = 1 THEN 1 ELSE 0 END) as hdot_any,
        MAX(l.customer_mkt_score) as trust_score_max
    FROM companies c
    LEFT JOIN leads l ON c.company_id = l.company_id
    LEFT JOIN hubspot_users u ON c.hubspot_owner_id = u.owner_id
    GROUP BY c.company_id, c.name, c.company_size, c.segment,
             c.company_products, c.hubspot_owner_id, u.firstname, u.lastname
    ORDER BY c.name
    """

    cursor.execute(query)
    results = cursor.fetchall()
    cursor.close()

    return results


def fetch_events_ordered(conn) -> list[dict]:
    """마케팅 이벤트 목록 조회 (시간순)"""
    cursor = conn.cursor(dictionary=True)

    query = """
    SELECT event_id, event_name, start_datetime
    FROM marketing_events
    ORDER BY start_datetime ASC
    """

    cursor.execute(query)
    results = cursor.fetchall()
    cursor.close()

    return results


def fetch_company_event_attendance(conn) -> dict:
    """
    기업별 이벤트 참석 현황 조회
    Returns: {company_id: {event_id: True/False}}
    """
    cursor = conn.cursor(dictionary=True)

    query = """
    SELECT
        c.company_id,
        ea.event_id,
        MAX(CASE WHEN ea.attendance_status = 'ATTENDED' THEN 1 ELSE 0 END) as attended
    FROM companies c
    JOIN leads l ON c.company_id = l.company_id
    JOIN event_attendance ea ON l.lead_id = ea.lead_id
    GROUP BY c.company_id, ea.event_id
    """

    cursor.execute(query)
    results = cursor.fetchall()
    cursor.close()

    # 딕셔너리로 변환
    attendance = {}
    for row in results:
        company_id = row['company_id']
        event_id = row['event_id']
        if company_id not in attendance:
            attendance[company_id] = {}
        attendance[company_id][event_id] = row['attended'] == 1

    return attendance


def fetch_company_deals(conn) -> dict:
    """
    기업별 Deal 정보 조회
    Returns: {company_id: [deal1, deal2, ...]}
    """
    cursor = conn.cursor(dictionary=True)

    # Company -> Lead -> Deal 연결 (deal_contacts 테이블 사용)
    query = """
    SELECT DISTINCT
        c.company_id,
        d.deal_id,
        d.deal_name,
        d.amount,
        d.deal_stage,
        d.close_date,
        d.customer_response_rating,
        d.interested_features,
        d.confirmation_of_sales_secured,
        d.expected_implementation_date,
        d.is_won
    FROM companies c
    JOIN leads l ON c.company_id = l.company_id
    JOIN deal_contacts dc ON l.lead_id = dc.lead_id
    JOIN deals d ON dc.deal_id = d.deal_id
    ORDER BY c.company_id, d.close_date DESC
    """

    cursor.execute(query)
    results = cursor.fetchall()
    cursor.close()

    # 기업별로 그룹화
    company_deals = {}
    for row in results:
        company_id = row['company_id']
        if company_id not in company_deals:
            company_deals[company_id] = []
        company_deals[company_id].append(row)

    return company_deals


def format_deals_concat(deals: list[dict]) -> dict:
    """
    여러 Deal을 하나의 행으로 concat
    각 필드는 줄바꿈으로 구분
    """
    if not deals:
        return {
            'close_date': '',
            'amount': '',
            'customer_response': '',
            'interested_features': '',
            'confirmation': '',
            'expected_date': '',
            'stage_test': '',
            'stage_quote': '',
            'stage_approval': '',
            'stage_contract': '',
            'simulation': '',
        }

    result = {
        'close_date': [],
        'amount': [],
        'customer_response': [],
        'interested_features': [],
        'confirmation': [],
        'expected_date': [],
        'stage_test': [],
        'stage_quote': [],
        'stage_approval': [],
        'stage_contract': [],
        'simulation': [],
    }

    for i, deal in enumerate(deals, 1):
        prefix = f"[{i}] " if len(deals) > 1 else ""

        # 재계약일자 (close_date)
        close_date = deal.get('close_date')
        result['close_date'].append(
            f"{prefix}{close_date.strftime('%Y-%m-%d') if close_date else '-'}"
        )

        # 계약금액
        amount = deal.get('amount')
        amount_str = f"{int(amount):,}원" if amount else "-"
        result['amount'].append(f"{prefix}{amount_str}")

        # 고객반응
        rating = deal.get('customer_response_rating')
        result['customer_response'].append(
            f"{prefix}{format_customer_response(rating)}"
        )

        # 고객반응상세 (interested_features)
        features = deal.get('interested_features') or '-'
        result['interested_features'].append(f"{prefix}{features}")

        # 가능성
        confirmation = deal.get('confirmation_of_sales_secured') or '-'
        result['confirmation'].append(f"{prefix}{confirmation}")

        # 목표일자
        exp_date = deal.get('expected_implementation_date')
        result['expected_date'].append(
            f"{prefix}{exp_date.strftime('%Y-%m-%d') if exp_date else '-'}"
        )

        # Deal Stage 플래그
        stage = deal.get('deal_stage') or ''

        # 테스트: 'a' (Approach 단계)
        result['stage_test'].append(
            f"{prefix}{format_deal_stage_flag(stage, ['a'])}"
        )

        # 견적서: 'I1', 'I2' (Interest 단계)
        result['stage_quote'].append(
            f"{prefix}{format_deal_stage_flag(stage, ['I1', 'I2'])}"
        )

        # 품의: 'D1', 'D2', 'D3' (Decision 단계)
        result['stage_approval'].append(
            f"{prefix}{format_deal_stage_flag(stage, ['D1', 'D2', 'D3'])}"
        )

        # 계약: 'M', 'AA' (계약 완료 단계)
        result['stage_contract'].append(
            f"{prefix}{format_deal_stage_flag(stage, ['M', 'AA'])}"
        )

        # 시뮬레이션
        sim = calculate_simulation(
            deal.get('amount'),
            deal.get('confirmation_of_sales_secured')
        )
        sim_str = f"{int(sim):,}원" if sim else "-"
        result['simulation'].append(f"{prefix}{sim_str}")

    # 리스트를 줄바꿈으로 연결
    return {k: "\n".join(v) for k, v in result.items()}


def export_to_excel(output_path: str = None) -> str:
    """
    Sales Aggregate 엑셀 파일 출력

    Args:
        output_path: 출력 파일 경로 (None이면 자동 생성)

    Returns:
        생성된 파일 경로
    """
    if output_path is None:
        timestamp = datetime.now().strftime('%Y%m%d_%H%M%S')
        output_path = f"sales_aggregate_{timestamp}.xlsx"

    logger.info(f"Starting export to {output_path}")

    conn = get_connection()

    try:
        # 데이터 조회
        logger.info("Fetching companies with trust data...")
        companies = fetch_companies_with_trust(conn)
        logger.info(f"Found {len(companies)} companies")

        logger.info("Fetching marketing events...")
        events = fetch_events_ordered(conn)
        logger.info(f"Found {len(events)} events")

        logger.info("Fetching event attendance...")
        attendance = fetch_company_event_attendance(conn)

        logger.info("Fetching deals...")
        company_deals = fetch_company_deals(conn)

        # 엑셀 생성
        wb = Workbook()
        ws = wb.active
        ws.title = "Sales Aggregate"

        # 스타일 정의
        header_font = Font(bold=True)
        header_fill = PatternFill(start_color="CCCCCC", end_color="CCCCCC", fill_type="solid")
        thin_border = Border(
            left=Side(style='thin'),
            right=Side(style='thin'),
            top=Side(style='thin'),
            bottom=Side(style='thin')
        )
        wrap_alignment = Alignment(wrap_text=True, vertical='top')

        # 헤더 구성
        headers = [
            # 기업정보 (8개)
            "Company ID", "기업명", "기업규모", "구분", "제품사용", "담당자", "재계약일자", "계약금액",
            # 신뢰형성 (3개)
            "에이치닷", "신뢰레벨", "신뢰지수",
        ]

        # 이벤트 컬럼 추가
        event_start_col = len(headers) + 1
        for event in events:
            event_name = event['event_name'] or f"Event_{event['event_id']}"
            # 이벤트명이 너무 길면 축약
            if len(event_name) > 30:
                event_name = event_name[:27] + "..."
            headers.append(event_name)

        # Deal 정보 (10개)
        deal_headers = [
            "고객반응", "고객반응상세", "가능성", "목표일자", "매출",
            "테스트", "견적서", "품의", "계약", "시뮬레이션"
        ]
        headers.extend(deal_headers)

        # 헤더 작성
        for col, header in enumerate(headers, 1):
            cell = ws.cell(row=1, column=col, value=header)
            cell.font = header_font
            cell.fill = header_fill
            cell.border = thin_border
            cell.alignment = Alignment(horizontal='center', vertical='center')

        # 데이터 작성
        for row_idx, company in enumerate(companies, 2):
            company_id = company['company_id']

            # 기업정보
            ws.cell(row=row_idx, column=1, value=company_id)  # Company ID
            ws.cell(row=row_idx, column=2, value=company['company_name'])
            ws.cell(row=row_idx, column=3, value=company['company_size'])
            ws.cell(row=row_idx, column=4, value=company['segment'])
            ws.cell(row=row_idx, column=5, value=company['company_products'])

            # 담당자 (firstname + lastname)
            owner_name = ""
            if company['owner_firstname'] or company['owner_lastname']:
                owner_name = f"{company['owner_lastname'] or ''}{company['owner_firstname'] or ''}".strip()
            ws.cell(row=row_idx, column=6, value=owner_name)

            # Deal 정보 가져오기
            deals = company_deals.get(company_id, [])
            deal_data = format_deals_concat(deals)

            # 재계약일자, 계약금액 (Deal에서)
            ws.cell(row=row_idx, column=7, value=deal_data['close_date'])
            ws.cell(row=row_idx, column=8, value=deal_data['amount'])

            # 신뢰형성
            hdot = "O" if company['hdot_any'] else ""
            ws.cell(row=row_idx, column=9, value=hdot)

            trust_score = company['trust_score_max']
            trust_score_float = float(trust_score) if trust_score else None
            ws.cell(row=row_idx, column=10, value=calculate_trust_level(trust_score_float))
            ws.cell(row=row_idx, column=11, value=trust_score_float if trust_score_float else "")

            # 이벤트 참석 현황
            company_attendance = attendance.get(company_id, {})
            for i, event in enumerate(events):
                event_id = event['event_id']
                attended = company_attendance.get(event_id, False)
                col = event_start_col + i
                ws.cell(row=row_idx, column=col, value="O" if attended else "")

            # Deal 정보
            deal_start_col = event_start_col + len(events)
            ws.cell(row=row_idx, column=deal_start_col, value=deal_data['customer_response'])
            ws.cell(row=row_idx, column=deal_start_col + 1, value=deal_data['interested_features'])
            ws.cell(row=row_idx, column=deal_start_col + 2, value=deal_data['confirmation'])
            ws.cell(row=row_idx, column=deal_start_col + 3, value=deal_data['expected_date'])
            ws.cell(row=row_idx, column=deal_start_col + 4, value=deal_data['amount'])
            ws.cell(row=row_idx, column=deal_start_col + 5, value=deal_data['stage_test'])
            ws.cell(row=row_idx, column=deal_start_col + 6, value=deal_data['stage_quote'])
            ws.cell(row=row_idx, column=deal_start_col + 7, value=deal_data['stage_approval'])
            ws.cell(row=row_idx, column=deal_start_col + 8, value=deal_data['stage_contract'])
            ws.cell(row=row_idx, column=deal_start_col + 9, value=deal_data['simulation'])

            # 테두리 및 정렬 적용
            for col in range(1, len(headers) + 1):
                cell = ws.cell(row=row_idx, column=col)
                cell.border = thin_border
                cell.alignment = wrap_alignment

        # 컬럼 너비 조정
        for col in range(1, len(headers) + 1):
            column_letter = get_column_letter(col)
            # 기본 너비 설정
            if col <= 8:  # 기업정보
                ws.column_dimensions[column_letter].width = 15
            elif col <= 11:  # 신뢰형성
                ws.column_dimensions[column_letter].width = 10
            elif col < event_start_col + len(events):  # 이벤트
                ws.column_dimensions[column_letter].width = 12
            else:  # Deal 정보
                ws.column_dimensions[column_letter].width = 15

        # Company ID 컬럼
        ws.column_dimensions['A'].width = 15
        # 기업명 컬럼 넓게
        ws.column_dimensions['B'].width = 25
        # 고객반응상세 컬럼 넓게
        if events:
            deal_col_letter = get_column_letter(event_start_col + len(events) + 1)
            ws.column_dimensions[deal_col_letter].width = 30

        # 행 높이 조정 (여러 Deal이 있는 경우)
        for row_idx in range(2, len(companies) + 2):
            ws.row_dimensions[row_idx].height = 30

        # 저장
        wb.save(output_path)
        logger.info(f"Export completed: {output_path}")

        return output_path

    finally:
        conn.close()


def main():
    parser = argparse.ArgumentParser(
        description="Export Sales Aggregate data to Excel"
    )
    parser.add_argument(
        "--output", "-o",
        type=str,
        default=None,
        help="Output file path (default: sales_aggregate_YYYYMMDD_HHMMSS.xlsx)"
    )

    args = parser.parse_args()

    try:
        output_path = export_to_excel(args.output)
        print(f"Successfully exported to: {output_path}")
    except Exception as e:
        logger.error(f"Export failed: {e}", exc_info=True)
        sys.exit(1)


if __name__ == "__main__":
    main()
