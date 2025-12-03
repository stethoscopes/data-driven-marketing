-- HubSpot 리드 참여 로그 데이터 웨어하우스 스키마
-- MariaDB 10.2+ (JSON 타입 지원)

USE engagement_dw;

-- ============================================================
-- 리드 마스터 테이블
-- HubSpot Contact 정보 저장
-- ============================================================
CREATE TABLE IF NOT EXISTS leads (
    lead_id VARCHAR(50) PRIMARY KEY COMMENT 'HubSpot Contact ID',
    email VARCHAR(255) UNIQUE NOT NULL COMMENT '이메일 주소',
    firstname VARCHAR(100) COMMENT '이름',
    lastname VARCHAR(100) COMMENT '성',
    company VARCHAR(255) COMMENT '회사명',
    company_id VARCHAR(50) COMMENT 'HubSpot Company ID',
    job_title VARCHAR(100) COMMENT '직책',
    company_size VARCHAR(50) COMMENT '회사 규모',
    industry VARCHAR(100) COMMENT '산업군',
    hubspot_created_at DATETIME COMMENT 'HubSpot Contact 생성일',
    created_at DATETIME DEFAULT CURRENT_TIMESTAMP COMMENT 'DW 최초 적재일',
    last_updated DATETIME DEFAULT CURRENT_TIMESTAMP ON UPDATE CURRENT_TIMESTAMP COMMENT 'DW 마지막 갱신일',
    jobtitle_seniority VARCHAR(50) COMMENT '직급 레벨 (C-Level, VP, Director, Manager, Staff)',
    lifecyclestage VARCHAR(50) COMMENT '라이프사이클 단계 (LEAD, MQL, SQL, Opportunity)',
    INDEX idx_email (email),
    INDEX idx_company (company),
    INDEX idx_industry (industry),
    INDEX idx_leads_seniority (jobtitle_seniority),
    INDEX idx_leads_lifecycle (lifecyclestage)
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4 COLLATE=utf8mb4_unicode_ci;

-- ============================================================
-- 콘텐츠 메타데이터 테이블
-- 웹사이트 콘텐츠(블로그, 페이지 등) 정보 저장
-- ============================================================
CREATE TABLE IF NOT EXISTS contents (
    content_id VARCHAR(100) PRIMARY KEY COMMENT '콘텐츠 고유 ID (URL path 기반)',
    title VARCHAR(500) COMMENT '콘텐츠 제목',
    category VARCHAR(100) COMMENT '카테고리',
    content_type VARCHAR(50) COMMENT '콘텐츠 유형 (blog, page, landing)',
    url TEXT COMMENT '전체 URL',
    publish_date DATE COMMENT '발행일',
    author VARCHAR(100) COMMENT '작성자',
    created_at DATETIME DEFAULT CURRENT_TIMESTAMP,
    last_updated DATETIME DEFAULT CURRENT_TIMESTAMP ON UPDATE CURRENT_TIMESTAMP,
    INDEX idx_category (category),
    INDEX idx_content_type (content_type),
    INDEX idx_publish_date (publish_date)
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4 COLLATE=utf8mb4_unicode_ci;

-- ============================================================
-- 참여 이벤트 로그 테이블
-- 모든 상호작용 이벤트 저장
-- ============================================================
CREATE TABLE IF NOT EXISTS engagement_events (
    event_id BIGINT AUTO_INCREMENT PRIMARY KEY,
    lead_id VARCHAR(50) NOT NULL COMMENT 'HubSpot Contact ID',
    event_type VARCHAR(50) NOT NULL COMMENT 'page_view, form_submit, email_click, email_open',
    event_timestamp DATETIME NOT NULL COMMENT '이벤트 발생 시각',
    content_id VARCHAR(100) COMMENT '관련 콘텐츠 ID',
    properties JSON COMMENT '이벤트별 추가 속성',
    hubspot_event_id VARCHAR(100) COMMENT 'HubSpot 원본 이벤트 ID',
    page_url VARCHAR(2000) COMMENT 'Full page URL',
    utm_source VARCHAR(100) COMMENT 'UTM source (e.g., google, facebook)',
    utm_medium VARCHAR(100) COMMENT 'UTM medium (e.g., cpc, email, social)',
    utm_campaign VARCHAR(255) COMMENT 'UTM campaign name',
    utm_content VARCHAR(255) COMMENT 'UTM content (ad variation)',
    utm_term VARCHAR(255) COMMENT 'UTM term (paid search keywords)',
    created_at DATETIME DEFAULT CURRENT_TIMESTAMP COMMENT 'DW 적재 시각',
    INDEX idx_lead_id (lead_id),
    INDEX idx_event_type (event_type),
    INDEX idx_event_timestamp (event_timestamp),
    INDEX idx_lead_time (lead_id, event_timestamp),
    INDEX idx_content_time (content_id, event_timestamp),
    INDEX idx_event_date (event_timestamp),
    INDEX idx_utm_source (utm_source),
    INDEX idx_utm_medium (utm_medium),
    INDEX idx_utm_campaign (utm_campaign),
    FOREIGN KEY (lead_id) REFERENCES leads(lead_id) ON DELETE CASCADE,
    FOREIGN KEY (content_id) REFERENCES contents(content_id) ON DELETE SET NULL
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4 COLLATE=utf8mb4_unicode_ci;

-- ============================================================
-- 이메일 캠페인 테이블
-- HubSpot 이메일 캠페인 상세 정보 저장
-- ============================================================
CREATE TABLE IF NOT EXISTS email_campaigns (
    email_campaign_id BIGINT PRIMARY KEY COMMENT 'HubSpot Email Campaign ID',
    content_id BIGINT COMMENT 'HubSpot Marketing Email Content ID',
    name VARCHAR(500) COMMENT '캠페인 이름',
    subject VARCHAR(500) COMMENT '이메일 제목',
    campaign_name VARCHAR(500) COMMENT '마케팅 캠페인 이름',
    email_type VARCHAR(50) COMMENT '이메일 유형 (BATCH_EMAIL, AUTOMATED_EMAIL 등)',
    webversion_url VARCHAR(1000) COMMENT '웹 버전 URL',
    html_body MEDIUMTEXT COMMENT '이메일 본문 HTML',
    counters JSON COMMENT '발송/오픈/클릭 통계',
    created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP COMMENT 'DW 최초 적재일',
    updated_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP ON UPDATE CURRENT_TIMESTAMP COMMENT 'DW 마지막 갱신일',
    INDEX idx_content_id (content_id),
    INDEX idx_campaign_name (campaign_name(100))
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4 COLLATE=utf8mb4_unicode_ci;

-- ============================================================
-- ETL 실행 로그 테이블
-- ETL 작업 이력 관리
-- ============================================================
CREATE TABLE IF NOT EXISTS etl_logs (
    log_id BIGINT AUTO_INCREMENT PRIMARY KEY,
    job_name VARCHAR(100) NOT NULL COMMENT 'ETL 작업 이름 (content_sync, engagement_etl)',
    run_date DATE NOT NULL COMMENT 'ETL 대상 날짜',
    start_time DATETIME NOT NULL COMMENT '시작 시각',
    end_time DATETIME COMMENT '종료 시각',
    status ENUM('RUNNING', 'SUCCESS', 'FAILED') DEFAULT 'RUNNING',
    records_processed INT DEFAULT 0 COMMENT '처리된 레코드 수',
    error_message TEXT COMMENT '오류 메시지',
    created_at DATETIME DEFAULT CURRENT_TIMESTAMP,
    INDEX idx_job_name (job_name),
    INDEX idx_run_date (run_date),
    INDEX idx_status (status),
    INDEX idx_job_date (job_name, run_date)
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4 COLLATE=utf8mb4_unicode_ci;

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

-- ============================================================
-- 초기 데이터 확인
-- ============================================================
SELECT 'Schema created successfully' AS status;
SHOW TABLES;
