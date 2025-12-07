-- 신뢰형성 필드 추가 (leads 테이블)
-- hdot_combined_email_agreement: 에이치닷 통합 마케팅 수신 동의
-- customer_mkt_score: 고객 마케팅 활동 점수 (신뢰지수)

ALTER TABLE leads
ADD COLUMN hdot_email_agreement BOOLEAN DEFAULT NULL COMMENT '에이치닷 통합 마케팅 수신 동의';

ALTER TABLE leads
ADD COLUMN customer_mkt_score DECIMAL(10,2) DEFAULT NULL COMMENT '고객 마케팅 활동 점수 (신뢰지수)';

-- 신뢰레벨은 customer_mkt_score 기반 계산값이므로 별도 컬럼 불필요
-- 0-30 -> P3, 31-70 -> P2, 71-100 -> P1

CREATE INDEX idx_leads_hdot_agreement ON leads(hdot_email_agreement);
CREATE INDEX idx_leads_mkt_score ON leads(customer_mkt_score);
