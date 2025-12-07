-- ============================================================
-- Migration: 011_add_marketing_events.sql
-- Description: HubSpot Marketing Events 테이블 생성
-- Created: 2025-12-07
-- ============================================================

-- ============================================================
-- 1. Marketing Events 테이블
-- ============================================================
CREATE TABLE IF NOT EXISTS marketing_events (
    event_id VARCHAR(50) PRIMARY KEY COMMENT 'HubSpot objectId',
    event_name VARCHAR(500) NOT NULL COMMENT '이벤트명',
    event_type VARCHAR(100) COMMENT '이벤트 유형 (H.Frontiers Day, H.Insight Day 등)',
    event_target VARCHAR(50) COMMENT '대상 (고가, 공공, 신규 등)',
    event_district VARCHAR(100) COMMENT '지역 (서울, 경기·인천 등)',
    event_location VARCHAR(255) COMMENT '장소',

    -- 일정
    start_datetime DATETIME COMMENT '시작 일시',
    end_datetime DATETIME COMMENT '종료 일시',

    -- 주최/관리
    event_organizer VARCHAR(100) COMMENT '주최자',
    event_description TEXT COMMENT '이벤트 설명',
    event_url VARCHAR(500) COMMENT '이벤트 URL',
    landing_page_url VARCHAR(500) COMMENT '랜딩페이지 URL',

    -- 상태
    event_status VARCHAR(50) COMMENT '상태 (PAST, UPCOMING 등)',
    event_cancelled BOOLEAN DEFAULT FALSE COMMENT '취소 여부',
    event_completed BOOLEAN DEFAULT FALSE COMMENT '완료 여부',

    -- MBM 관련 (커스텀 속성)
    mbm_type VARCHAR(100) COMMENT 'MBM 유형',
    mbm_topic VARCHAR(255) COMMENT 'MBM 주제',
    mbm_title VARCHAR(255) COMMENT 'MBM 제목',
    mbm_progress_status VARCHAR(50) COMMENT 'MBM 진행 상태',

    -- 제품
    product VARCHAR(100) COMMENT '관련 제품 (H.채용, H.성과 등)',

    -- 참석 통계
    registrants INT DEFAULT 0 COMMENT '등록자 수',
    attendees INT DEFAULT 0 COMMENT '참석자 수',
    no_shows INT DEFAULT 0 COMMENT '불참자 수',
    cancellations INT DEFAULT 0 COMMENT '취소자 수',

    -- 타임스탬프
    hubspot_created_at DATETIME COMMENT 'HubSpot 생성일',
    hubspot_updated_at DATETIME COMMENT 'HubSpot 수정일',
    synced_at DATETIME DEFAULT CURRENT_TIMESTAMP COMMENT '동기화 시간',

    -- 인덱스
    INDEX idx_event_type (event_type),
    INDEX idx_event_target (event_target),
    INDEX idx_start_datetime (start_datetime),
    INDEX idx_event_status (event_status)
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4 COLLATE=utf8mb4_unicode_ci
COMMENT='HubSpot Marketing Events';

-- ============================================================
-- 2. Event Attendance 테이블 (Contact-Event 관계)
-- ============================================================
CREATE TABLE IF NOT EXISTS event_attendance (
    id BIGINT AUTO_INCREMENT PRIMARY KEY,
    lead_id VARCHAR(50) NOT NULL COMMENT 'Contact ID',
    event_id VARCHAR(50) COMMENT 'Marketing Event ID',
    event_name VARCHAR(500) COMMENT '이벤트명 (event_id 없을 때 매칭용)',

    -- 참석 상태
    attendance_status ENUM('REGISTERED', 'ATTENDED', 'NO_SHOW', 'CANCELLED')
        DEFAULT 'REGISTERED' COMMENT '참석 상태',

    -- 날짜
    event_date DATE COMMENT '이벤트 날짜',
    registered_at DATETIME COMMENT '등록 일시',
    attended_at DATETIME COMMENT '참석 일시',

    -- 메타
    source ENUM('hubspot_event', 'hubspot_contact', 'sheet')
        DEFAULT 'hubspot_event' COMMENT '데이터 소스',
    synced_at DATETIME DEFAULT CURRENT_TIMESTAMP COMMENT '동기화 시간',

    -- 인덱스
    INDEX idx_lead_id (lead_id),
    INDEX idx_event_id (event_id),
    INDEX idx_event_date (event_date),
    INDEX idx_attendance_status (attendance_status),

    -- 중복 방지
    UNIQUE KEY uk_lead_event (lead_id, event_id, event_date)
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4 COLLATE=utf8mb4_unicode_ci
COMMENT='이벤트 참석 기록';

-- ============================================================
-- 3. Contacts 테이블에 이벤트 관련 컬럼 추가
-- ============================================================
ALTER TABLE leads
ADD COLUMN IF NOT EXISTS latest_attended_event VARCHAR(255) COMMENT '최근 참석 이벤트',
ADD COLUMN IF NOT EXISTS latest_event_date DATE COMMENT '최근 이벤트 날짜';

-- ============================================================
-- Verify
-- ============================================================
SELECT 'Migration 011 completed - Marketing Events tables created' AS status;
