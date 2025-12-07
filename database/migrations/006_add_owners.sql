-- Migration: Add hubspot_users table for HubSpot owners (sales reps, marketers, etc.)
-- Date: 2025-12-03

CREATE TABLE IF NOT EXISTS hubspot_users (
    owner_id VARCHAR(50) PRIMARY KEY COMMENT 'HubSpot Owner ID',
    email VARCHAR(255) COMMENT '이메일',
    firstname VARCHAR(100) COMMENT '이름',
    lastname VARCHAR(100) COMMENT '성',
    user_id VARCHAR(50) COMMENT 'HubSpot User ID',
    teams JSON COMMENT '소속 팀 목록',
    archived BOOLEAN DEFAULT FALSE COMMENT '비활성화 여부',
    hubspot_created_at DATETIME COMMENT 'HubSpot 생성일시',
    hubspot_updated_at DATETIME COMMENT 'HubSpot 수정일시',
    created_at DATETIME DEFAULT CURRENT_TIMESTAMP COMMENT 'DB 생성일시',
    last_updated DATETIME DEFAULT CURRENT_TIMESTAMP ON UPDATE CURRENT_TIMESTAMP COMMENT 'DB 수정일시',
    INDEX idx_hubspot_users_email (email),
    INDEX idx_hubspot_users_archived (archived)
) COMMENT='HubSpot 사용자 (Owner) 정보';

-- Add foreign key comment (실제 FK는 성능상 생략)
-- deals.hubspot_owner_id -> hubspot_users.owner_id
