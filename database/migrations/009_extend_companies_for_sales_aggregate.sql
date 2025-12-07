-- ============================================================
-- Migration: 009_extend_companies_for_sales_aggregate.sql
-- Description: Sales Aggregate 매핑을 위한 Companies 테이블 확장
-- Created: 2025-12-07
-- ============================================================

-- ============================================================
-- 1. 제품 관련 필드 추가
-- ============================================================
ALTER TABLE companies
ADD COLUMN IF NOT EXISTS company_products VARCHAR(500) COMMENT '보유제품 (inHR+, ATS, 역검 등)';

ALTER TABLE companies
ADD COLUMN IF NOT EXISTS hdot_customer_product VARCHAR(100) COMMENT '[HDOT] 제품 (역량검사, 채용솔루션 등)';

-- ============================================================
-- 2. 고객 분류 필드 추가
-- ============================================================
ALTER TABLE companies
ADD COLUMN IF NOT EXISTS segment VARCHAR(50) COMMENT '업종/구분 (r_ 필드에서)';

ALTER TABLE companies
ADD COLUMN IF NOT EXISTS hdot_customer_type VARCHAR(50) COMMENT '[HDOT] 고객 분류 (신규사업, 고가사업)';

ALTER TABLE companies
ADD COLUMN IF NOT EXISTS hdot_recruitment_customer_type VARCHAR(50) COMMENT '[HDOT] 채용 고객 분류 (New, Customer, Churn)';

ALTER TABLE companies
ADD COLUMN IF NOT EXISTS hdot_evaluation_customer_type VARCHAR(50) COMMENT '[HDOT] 성과 고객 분류 (New, Customer, Churn)';

-- ============================================================
-- 3. 계약 관련 필드 추가
-- ============================================================
ALTER TABLE companies
ADD COLUMN IF NOT EXISTS startdate_competency_test DATE COMMENT '[HDOT] 계약 시작일_역량검사';

ALTER TABLE companies
ADD COLUMN IF NOT EXISTS startdate_ats DATE COMMENT '[HDOT] 계약 시작일_ATS';

ALTER TABLE companies
ADD COLUMN IF NOT EXISTS since_competency_test DATE COMMENT '[HDOT] 계약 유지 기간_역량검사';

ALTER TABLE companies
ADD COLUMN IF NOT EXISTS since_ats DATE COMMENT '[HDOT] 계약 유지 기간_ATS';

-- ============================================================
-- 4. 사용량 관련 필드 추가
-- ============================================================
ALTER TABLE companies
ADD COLUMN IF NOT EXISTS total_usage_competency_test INT COMMENT '[HDOT] 누적 사용량_역량검사';

ALTER TABLE companies
ADD COLUMN IF NOT EXISTS total_usage_ats INT COMMENT '[HDOT] 누적 사용량_ATS';

ALTER TABLE companies
ADD COLUMN IF NOT EXISTS usage_rate_competency_test DECIMAL(5,4) COMMENT '[HDOT] 사용률_역량검사';

ALTER TABLE companies
ADD COLUMN IF NOT EXISTS usage_rate_ats DECIMAL(5,4) COMMENT '[HDOT] 사용률_ATS';

-- ============================================================
-- 5. 인덱스 추가
-- ============================================================
CREATE INDEX IF NOT EXISTS idx_companies_segment ON companies(segment);
CREATE INDEX IF NOT EXISTS idx_companies_hdot_customer_type ON companies(hdot_customer_type);
CREATE INDEX IF NOT EXISTS idx_companies_company_products ON companies(company_products(100));

-- ============================================================
-- Verify changes
-- ============================================================
SELECT 'Migration 009 completed - Companies table extended' AS status;
DESCRIBE companies;
