-- ============================================================
-- Migration: 012_extend_event_attendance.sql
-- Description: Event Attendance 테이블 확장 (Participation API 지원)
-- Created: 2025-12-07
-- ============================================================

-- ============================================================
-- 1. participation_id 컬럼 추가 (HubSpot Participation API ID)
-- ============================================================
ALTER TABLE event_attendance
ADD COLUMN IF NOT EXISTS participation_id VARCHAR(50) COMMENT 'HubSpot Participation ID';

-- ============================================================
-- 2. 참석 상세 정보 컬럼 추가
-- ============================================================
ALTER TABLE event_attendance
ADD COLUMN IF NOT EXISTS attendance_duration_seconds INT COMMENT '참석 시간 (초)';

ALTER TABLE event_attendance
ADD COLUMN IF NOT EXISTS attendance_percentage DECIMAL(5,2) COMMENT '참석률 (%)';

-- ============================================================
-- 3. source ENUM 확장 (기존 값 유지 + 새 값 추가)
-- ============================================================
-- ENUM 확장은 ALTER로 가능
ALTER TABLE event_attendance
MODIFY COLUMN source ENUM('hubspot_event', 'hubspot_contact', 'sheet', 'hubspot_participation_api')
    DEFAULT 'hubspot_event' COMMENT '데이터 소스';

-- ============================================================
-- 4. participation_id 인덱스 추가
-- ============================================================
CREATE INDEX IF NOT EXISTS idx_participation_id ON event_attendance(participation_id);

-- ============================================================
-- 5. UNIQUE KEY 수정 (participation_id 기반으로 중복 방지)
-- lead_id + event_id + attendance_status 조합으로 변경
-- (같은 이벤트에 REGISTERED, ATTENDED 등 여러 상태 레코드 허용)
-- ============================================================
-- 기존 UNIQUE KEY 삭제
ALTER TABLE event_attendance
DROP INDEX IF EXISTS uk_lead_event;

-- 새 UNIQUE KEY 추가 (participation_id가 있으면 그걸로, 없으면 기존 방식)
ALTER TABLE event_attendance
ADD UNIQUE KEY uk_participation (participation_id);

ALTER TABLE event_attendance
ADD UNIQUE KEY uk_lead_event_status (lead_id, event_id, attendance_status);

-- ============================================================
-- Verify
-- ============================================================
SELECT 'Migration 012 completed - Event Attendance table extended' AS status;
DESCRIBE event_attendance;
