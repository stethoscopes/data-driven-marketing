-- Migration: Add topic, tags, funnel_stage to contents table
-- For LLM-based content classification

-- Add new columns to contents table
ALTER TABLE contents
    ADD COLUMN topic VARCHAR(50) COMMENT 'HR 카테고리 (채용, 성과관리, 육성, 조직문화, 평가보상, 인사운영, 기타)' AFTER author,
    ADD COLUMN tags JSON COMMENT '키워드 태그 목록 (최대 3개)' AFTER topic,
    ADD COLUMN funnel_stage ENUM('TOFU', 'MOFU', 'BOFU') COMMENT '마케팅 퍼널 단계' AFTER tags;

-- Add indexes for query optimization
CREATE INDEX idx_topic ON contents(topic);
CREATE INDEX idx_funnel_stage ON contents(funnel_stage);

-- Verification
SELECT 'Migration completed successfully' AS status;
DESCRIBE contents;
