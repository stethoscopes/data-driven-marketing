-- Migration: Add Deal/Pipeline tables
-- Purpose: Track HubSpot deals for content ROI analysis
-- Date: 2025-12-02

USE engagement_dw;

-- ============================================================
-- Deals 테이블
-- HubSpot CRM Deal 정보 저장
-- ============================================================
CREATE TABLE IF NOT EXISTS deals (
    deal_id VARCHAR(50) PRIMARY KEY COMMENT 'HubSpot Deal ID',
    deal_name VARCHAR(500) COMMENT '거래명',
    amount DECIMAL(15, 2) COMMENT '거래 금액',
    deal_stage VARCHAR(100) COMMENT '파이프라인 단계',
    pipeline_id VARCHAR(50) COMMENT 'HubSpot Pipeline ID',
    close_date DATE COMMENT '예상/실제 마감일',
    is_closed BOOLEAN DEFAULT FALSE COMMENT '마감 여부',
    is_won BOOLEAN DEFAULT FALSE COMMENT '성사 여부',
    hubspot_owner_id VARCHAR(50) COMMENT '담당자 HubSpot ID',
    hubspot_created_at DATETIME COMMENT 'HubSpot 생성일',
    hubspot_updated_at DATETIME COMMENT 'HubSpot 마지막 수정일',
    properties JSON COMMENT '추가 속성 (확장용)',
    created_at DATETIME DEFAULT CURRENT_TIMESTAMP,
    last_updated DATETIME DEFAULT CURRENT_TIMESTAMP ON UPDATE CURRENT_TIMESTAMP,
    INDEX idx_deal_stage (deal_stage),
    INDEX idx_close_date (close_date),
    INDEX idx_is_won (is_won),
    INDEX idx_pipeline (pipeline_id),
    INDEX idx_hubspot_updated (hubspot_updated_at)
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4 COLLATE=utf8mb4_unicode_ci;

-- ============================================================
-- Deal-Contact 연결 테이블 (N:M)
-- FK 제약 없음: leads 테이블에 없는 contact도 저장 가능
-- ============================================================
CREATE TABLE IF NOT EXISTS deal_contacts (
    id BIGINT AUTO_INCREMENT PRIMARY KEY,
    deal_id VARCHAR(50) NOT NULL COMMENT 'HubSpot Deal ID',
    lead_id VARCHAR(50) NOT NULL COMMENT 'HubSpot Contact ID (orphan 허용)',
    association_type VARCHAR(50) DEFAULT 'contact' COMMENT 'HubSpot association type',
    created_at DATETIME DEFAULT CURRENT_TIMESTAMP,
    UNIQUE KEY uq_deal_lead (deal_id, lead_id),
    INDEX idx_lead_id (lead_id),
    INDEX idx_deal_id (deal_id)
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4 COLLATE=utf8mb4_unicode_ci;

-- Verify changes
SHOW TABLES LIKE 'deal%';
SELECT 'Migration 005_add_deals completed successfully' AS status;
