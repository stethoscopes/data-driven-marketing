-- ============================================================
-- Migration: 010_extend_deals_for_sales_aggregate.sql
-- Description: Sales Aggregate 매핑을 위한 Deals 테이블 확장
-- Created: 2025-12-07
-- ============================================================

-- ============================================================
-- 1. 판매 가능성/상태 필드 추가
-- ============================================================
ALTER TABLE deals
ADD COLUMN IF NOT EXISTS confirmation_of_sales_secured VARCHAR(50) COMMENT '판매가능성 (확정, 확보, 가능성중간, 가능성낮음, 미정)';

ALTER TABLE deals
ADD COLUMN IF NOT EXISTS deal_status_custom VARCHAR(50) COMMENT 'Deal Status (AA, M, D1-3, I1-2, a)';

ALTER TABLE deals
ADD COLUMN IF NOT EXISTS deal_stage_probability DECIMAL(5,2) COMMENT 'Deal probability (0-100)';

-- ============================================================
-- 2. 제품 관련 필드 추가
-- ============================================================
ALTER TABLE deals
ADD COLUMN IF NOT EXISTS considered_product VARCHAR(100) COMMENT '도입고려제품 (inHR+, ATS, 역량검사, 매칭)';

-- ============================================================
-- 3. 고객 회신/승인 상태 필드 추가
-- ============================================================
ALTER TABLE deals
ADD COLUMN IF NOT EXISTS customer_response_status VARCHAR(50) COMMENT '고객회신상태 (대기, 검토중, 승인, 거절)';

ALTER TABLE deals
ADD COLUMN IF NOT EXISTS decision_maker_approval_status VARCHAR(50) COMMENT '결정권자승인상태';

-- ============================================================
-- 4. 금액/할인 관련 필드 추가
-- ============================================================
ALTER TABLE deals
ADD COLUMN IF NOT EXISTS contract_amount_list_price DECIMAL(15,2) COMMENT '계약금액_정가';

ALTER TABLE deals
ADD COLUMN IF NOT EXISTS discount_applied BOOLEAN DEFAULT FALSE COMMENT '할인적용여부';

-- ============================================================
-- 5. 날짜/예측 필드 추가
-- ============================================================
ALTER TABLE deals
ADD COLUMN IF NOT EXISTS expected_implementation_date DATE COMMENT '도입예정시기';

ALTER TABLE deals
ADD COLUMN IF NOT EXISTS forecast_amount DECIMAL(15,2) COMMENT '예측 금액';

ALTER TABLE deals
ADD COLUMN IF NOT EXISTS forecast_probability DECIMAL(5,2) COMMENT '예측 확률';

-- ============================================================
-- 6. 팔로업/상태 필드 추가
-- ============================================================
ALTER TABLE deals
ADD COLUMN IF NOT EXISTS follow_up_status BOOLEAN DEFAULT FALSE COMMENT '팔로업 여부';

ALTER TABLE deals
ADD COLUMN IF NOT EXISTS follow_up_summary TEXT COMMENT '팔로업 상태 요약';

ALTER TABLE deals
ADD COLUMN IF NOT EXISTS is_stalled BOOLEAN DEFAULT FALSE COMMENT '정체 여부';

-- ============================================================
-- 7. 인덱스 추가
-- ============================================================
CREATE INDEX IF NOT EXISTS idx_deals_confirmation ON deals(confirmation_of_sales_secured);
CREATE INDEX IF NOT EXISTS idx_deals_status_custom ON deals(deal_status_custom);
CREATE INDEX IF NOT EXISTS idx_deals_considered_product ON deals(considered_product);

-- ============================================================
-- Verify changes
-- ============================================================
SELECT 'Migration 010 completed - Deals table extended' AS status;
DESCRIBE deals;
