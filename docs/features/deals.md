# Deals 데이터

HubSpot Deal 정보를 동기화하고 Pipeline/Stage 매핑을 수행합니다.

## 스키마

```sql
CREATE TABLE deals (
    deal_id VARCHAR(50) PRIMARY KEY COMMENT 'HubSpot Deal ID',
    deal_name VARCHAR(500) COMMENT '딜 이름',
    amount DECIMAL(15, 2) COMMENT '딜 금액 (원)',
    deal_stage VARCHAR(100) COMMENT '딜 단계 (매핑된 라벨)',
    pipeline_id VARCHAR(100) COMMENT '파이프라인 ID',
    close_date DATE COMMENT '마감 예정일/실제 마감일',
    is_closed BOOLEAN DEFAULT FALSE COMMENT '마감 여부',
    is_won BOOLEAN DEFAULT FALSE COMMENT '성사 여부 (고객 식별 기준)',
    hubspot_owner_id VARCHAR(50) COMMENT '담당자 HubSpot Owner ID',
    hubspot_created_at DATETIME COMMENT 'HubSpot 생성일시',
    hubspot_updated_at DATETIME COMMENT 'HubSpot 수정일시',
    properties JSON COMMENT '추가 속성 (confirmation_of_sales_secured, product_hr 등)',
    created_at DATETIME DEFAULT CURRENT_TIMESTAMP COMMENT 'DB 생성일시',
    last_updated DATETIME DEFAULT CURRENT_TIMESTAMP ON UPDATE CURRENT_TIMESTAMP COMMENT 'DB 수정일시'
) COMMENT='HubSpot Deal 정보';

CREATE TABLE deal_contacts (
    deal_id VARCHAR(50) COMMENT 'HubSpot Deal ID (FK: deals)',
    contact_id VARCHAR(50) COMMENT 'HubSpot Contact ID (FK: leads.lead_id)',
    created_at DATETIME DEFAULT CURRENT_TIMESTAMP COMMENT 'DB 생성일시',
    PRIMARY KEY (deal_id, contact_id)
) COMMENT='Deal-Contact 연결 (N:M)';
```

## 구현 파일

| 파일 | 설명 |
|------|------|
| `src/engagement_etl/hubspot_deals.py` | HubSpot Deals API 클라이언트 |
| `src/engagement_etl/deal_sync.py` | Deal 동기화 스크립트 |
| `src/engagement_etl/deal_stage_mapper.py` | Stage ID → Label 매핑 (284개) |
| `src/engagement_etl/pipeline_mapper.py` | Pipeline ID → Label 매핑 (27개) |

## 추가 속성 (properties JSON)

| 속성명 | 설명 |
|--------|------|
| `confirmation_of_sales_secured` | 판매가능성 |
| `product_hr` | 제품 |

## 판매가능성 (confirmation_of_sales_secured) 값

| Value | Label |
|-------|-------|
| `confirmed` | 확정 |
| `secured` | 확보 |
| `likely` | 가능성중간 |
| `unlikely` | 가능성낮음 |
| `undecided` | 미정 |

## Pipeline 매핑 예시

| Pipeline ID | Label |
|-------------|-------|
| default | [inHR+] New Sales |
| 117584684 | [SK] 신규마케팅팀 |
| 123680024 | [SK] 공공사업팀 |
| 61325395 | [JOBDA] Concierge Service |
| 64402546 | [JOBDA] Customer Sales Stage |

전체 매핑은 `src/engagement_etl/pipeline_mapper.py` 참조

## 사용법

```bash
# Deal 동기화 (증분)
python -m src.engagement_etl.deal_sync

# 전체 동기화
python -m src.engagement_etl.deal_sync --full-sync

# Dry-run (테스트, 100건)
python -m src.engagement_etl.deal_sync --dry-run
```

## 유틸리티 스크립트

```bash
# Pipeline 정보 조회
python scripts/fetch_pipelines.py

# Property 옵션 조회
python scripts/check_property_options.py confirmation_of_sales_secured

# Stage/Pipeline backfill
python scripts/backfill_deal_stages.py
python scripts/backfill_pipelines.py
```
