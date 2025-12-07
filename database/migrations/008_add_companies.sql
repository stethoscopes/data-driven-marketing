-- ============================================================
-- Migration: 008_add_companies.sql
-- Description: HubSpot Company Object 테이블 추가
-- Created: 2024-12-07
-- ============================================================

-- ============================================================
-- companies 테이블
-- HubSpot CRM Company 정보 저장
-- ============================================================
CREATE TABLE IF NOT EXISTS companies (
    -- Primary Key
    company_id VARCHAR(50) PRIMARY KEY COMMENT 'HubSpot Company ID (hs_object_id)',

    -- 기본 정보 (필수 - 80% 이상 채움률)
    name VARCHAR(500) COMMENT '회사명',
    domain VARCHAR(255) COMMENT '회사 도메인 (고유 식별자)',
    website VARCHAR(1000) COMMENT '웹사이트 URL',
    lifecyclestage VARCHAR(100) COMMENT '라이프사이클 단계',
    hubspot_owner_id VARCHAR(50) COMMENT '담당자 HubSpot Owner ID',
    company_size VARCHAR(50) COMMENT '규모구분 (T0-T5 등, 커스텀 필드)',

    -- 연결 정보
    num_associated_contacts INT DEFAULT 0 COMMENT '연결된 Contact 수',
    num_associated_deals INT DEFAULT 0 COMMENT '연결된 Deal 수',

    -- 선택 정보 (30-80% 채움률)
    numberofemployees INT COMMENT '직원 수',
    business_registration_number VARCHAR(50) COMMENT '사업자등록번호 (companynumber2023)',
    address VARCHAR(500) COMMENT '주소',
    city VARCHAR(100) COMMENT '도시',
    country VARCHAR(100) COMMENT '국가',
    industry VARCHAR(100) COMMENT '산업군',
    annualrevenue DECIMAL(18, 2) COMMENT '연매출',

    -- 분석 정보 (참고용)
    description TEXT COMMENT '회사 설명',
    company_type VARCHAR(100) COMMENT '회사 타입 (stock-companies, limited-companies 등)',
    hs_analytics_source VARCHAR(100) COMMENT '최초 유입 소스',
    hs_analytics_latest_source VARCHAR(100) COMMENT '최근 유입 소스',

    -- HubSpot 타임스탬프
    hubspot_created_at DATETIME COMMENT 'HubSpot 생성일시',
    hubspot_updated_at DATETIME COMMENT 'HubSpot 수정일시',
    first_contact_createdate DATETIME COMMENT '첫 Contact 생성일',
    first_deal_created_date DATETIME COMMENT '첫 Deal 생성일',

    -- DW 타임스탬프
    created_at DATETIME DEFAULT CURRENT_TIMESTAMP COMMENT 'DB 생성일시',
    last_updated DATETIME DEFAULT CURRENT_TIMESTAMP ON UPDATE CURRENT_TIMESTAMP COMMENT 'DB 수정일시',

    -- 인덱스
    INDEX idx_companies_domain (domain),
    INDEX idx_companies_name (name(100)),
    INDEX idx_companies_lifecycle (lifecyclestage),
    INDEX idx_companies_owner (hubspot_owner_id),
    INDEX idx_companies_industry (industry),
    INDEX idx_companies_size (company_size),
    INDEX idx_companies_hubspot_updated (hubspot_updated_at),
    INDEX idx_companies_last_updated (last_updated)
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4 COLLATE=utf8mb4_unicode_ci
COMMENT='HubSpot Company 정보';


-- ============================================================
-- leads 테이블에 company_id FK 참조 추가 (있으면 스킵)
-- leads.company_id -> companies.company_id 논리적 관계
-- 실제 FK 제약은 성능상 생략 (orphan 허용)
-- ============================================================

-- company_id 컬럼이 이미 있으므로 인덱스만 추가
CREATE INDEX IF NOT EXISTS idx_leads_company_id ON leads(company_id);
