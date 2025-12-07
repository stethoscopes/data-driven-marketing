-- ============================================================
-- Migration: 007_add_sales_activities.sql
-- Description: HubSpot Sales Activities (Engagements) 테이블 추가
-- Tables: sales_calls, sales_meetings, sales_notes, sales_emails
-- Created: 2024-12-04
-- ============================================================

-- ============================================================
-- 1. sales_calls (통화 기록)
-- ============================================================
CREATE TABLE IF NOT EXISTS sales_calls (
    call_id VARCHAR(50) PRIMARY KEY COMMENT 'HubSpot Engagement ID',
    hubspot_owner_id VARCHAR(50) COMMENT '담당자 Owner ID (FK: hubspot_users)',
    call_timestamp DATETIME NOT NULL COMMENT '통화 발생 시각 (hs_timestamp)',
    call_status VARCHAR(50) COMMENT '통화 상태 (QUEUED, COMPLETED 등)',
    call_title VARCHAR(500) COMMENT '통화 제목',
    call_body TEXT COMMENT '통화 내용 메모',
    contact_ids JSON COMMENT '연결된 Contact ID 목록',
    deal_ids JSON COMMENT '연결된 Deal ID 목록',
    hubspot_created_at DATETIME COMMENT 'HubSpot 생성일시',
    hubspot_updated_at DATETIME COMMENT 'HubSpot 수정일시',
    created_at DATETIME DEFAULT CURRENT_TIMESTAMP COMMENT 'DB 생성일시',
    last_updated DATETIME DEFAULT CURRENT_TIMESTAMP ON UPDATE CURRENT_TIMESTAMP COMMENT 'DB 수정일시',
    INDEX idx_sales_calls_owner (hubspot_owner_id),
    INDEX idx_sales_calls_timestamp (call_timestamp),
    INDEX idx_sales_calls_updated (hubspot_updated_at)
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4 COLLATE=utf8mb4_unicode_ci
COMMENT='HubSpot 영업 통화 기록';

-- ============================================================
-- 2. sales_meetings (미팅 기록)
-- ============================================================
CREATE TABLE IF NOT EXISTS sales_meetings (
    meeting_id VARCHAR(50) PRIMARY KEY COMMENT 'HubSpot Engagement ID',
    hubspot_owner_id VARCHAR(50) COMMENT '담당자 Owner ID (FK: hubspot_users)',
    meeting_timestamp DATETIME NOT NULL COMMENT '미팅 기준 시각 (hs_timestamp)',
    meeting_start_time DATETIME COMMENT '미팅 시작 시각',
    meeting_end_time DATETIME COMMENT '미팅 종료 시각',
    meeting_title VARCHAR(500) COMMENT '미팅 제목',
    meeting_body TEXT COMMENT '미팅 내용/아젠다',
    meeting_location VARCHAR(500) COMMENT '미팅 장소',
    contact_ids JSON COMMENT '연결된 Contact ID 목록',
    deal_ids JSON COMMENT '연결된 Deal ID 목록',
    hubspot_created_at DATETIME COMMENT 'HubSpot 생성일시',
    hubspot_updated_at DATETIME COMMENT 'HubSpot 수정일시',
    created_at DATETIME DEFAULT CURRENT_TIMESTAMP COMMENT 'DB 생성일시',
    last_updated DATETIME DEFAULT CURRENT_TIMESTAMP ON UPDATE CURRENT_TIMESTAMP COMMENT 'DB 수정일시',
    INDEX idx_sales_meetings_owner (hubspot_owner_id),
    INDEX idx_sales_meetings_timestamp (meeting_timestamp),
    INDEX idx_sales_meetings_start (meeting_start_time),
    INDEX idx_sales_meetings_updated (hubspot_updated_at)
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4 COLLATE=utf8mb4_unicode_ci
COMMENT='HubSpot 영업 미팅 기록';

-- ============================================================
-- 3. sales_notes (노트 기록)
-- ============================================================
CREATE TABLE IF NOT EXISTS sales_notes (
    note_id VARCHAR(50) PRIMARY KEY COMMENT 'HubSpot Engagement ID',
    hubspot_owner_id VARCHAR(50) COMMENT '담당자 Owner ID (FK: hubspot_users)',
    note_timestamp DATETIME NOT NULL COMMENT '노트 생성 시각 (hs_timestamp)',
    note_body TEXT COMMENT '노트 내용',
    contact_ids JSON COMMENT '연결된 Contact ID 목록',
    deal_ids JSON COMMENT '연결된 Deal ID 목록',
    hubspot_created_at DATETIME COMMENT 'HubSpot 생성일시',
    hubspot_updated_at DATETIME COMMENT 'HubSpot 수정일시',
    created_at DATETIME DEFAULT CURRENT_TIMESTAMP COMMENT 'DB 생성일시',
    last_updated DATETIME DEFAULT CURRENT_TIMESTAMP ON UPDATE CURRENT_TIMESTAMP COMMENT 'DB 수정일시',
    INDEX idx_sales_notes_owner (hubspot_owner_id),
    INDEX idx_sales_notes_timestamp (note_timestamp),
    INDEX idx_sales_notes_updated (hubspot_updated_at)
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4 COLLATE=utf8mb4_unicode_ci
COMMENT='HubSpot 영업 노트 기록';

-- ============================================================
-- 4. sales_emails (1:1 개인 이메일)
-- 마케팅 이메일은 engagement_events 테이블에 별도 저장
-- ============================================================
CREATE TABLE IF NOT EXISTS sales_emails (
    email_id VARCHAR(50) PRIMARY KEY COMMENT 'HubSpot Engagement ID',
    hubspot_owner_id VARCHAR(50) COMMENT '담당자 Owner ID (FK: hubspot_users)',
    email_timestamp DATETIME NOT NULL COMMENT '이메일 발송/수신 시각 (hs_timestamp)',
    email_direction VARCHAR(30) COMMENT '이메일 방향 (EMAIL, INCOMING_EMAIL, FORWARDED_EMAIL)',
    email_status VARCHAR(30) COMMENT '이메일 상태 (BOUNCED, FAILED, SENT 등)',
    email_subject VARCHAR(500) COMMENT '이메일 제목',
    email_text TEXT COMMENT '이메일 본문 (Plain Text)',
    email_html MEDIUMTEXT COMMENT '이메일 본문 (HTML)',
    from_email VARCHAR(255) COMMENT '발신자 이메일',
    to_email VARCHAR(255) COMMENT '수신자 이메일',
    from_firstname VARCHAR(100) COMMENT '발신자 이름',
    from_lastname VARCHAR(100) COMMENT '발신자 성',
    attachment_ids JSON COMMENT '첨부파일 ID 목록',
    contact_ids JSON COMMENT '연결된 Contact ID 목록',
    deal_ids JSON COMMENT '연결된 Deal ID 목록',
    hubspot_created_at DATETIME COMMENT 'HubSpot 생성일시',
    hubspot_updated_at DATETIME COMMENT 'HubSpot 수정일시',
    created_at DATETIME DEFAULT CURRENT_TIMESTAMP COMMENT 'DB 생성일시',
    last_updated DATETIME DEFAULT CURRENT_TIMESTAMP ON UPDATE CURRENT_TIMESTAMP COMMENT 'DB 수정일시',
    INDEX idx_sales_emails_owner (hubspot_owner_id),
    INDEX idx_sales_emails_timestamp (email_timestamp),
    INDEX idx_sales_emails_direction (email_direction),
    INDEX idx_sales_emails_from (from_email),
    INDEX idx_sales_emails_to (to_email),
    INDEX idx_sales_emails_updated (hubspot_updated_at)
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4 COLLATE=utf8mb4_unicode_ci
COMMENT='HubSpot 영업 이메일 기록 (1:1 개인 이메일)';
