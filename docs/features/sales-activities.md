# Sales Activities (Engagements)

HubSpot 영업 활동 (Call, Meeting, Note, Email) 데이터를 동기화합니다.

## 스키마

### sales_calls (통화 기록)

```sql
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
    last_updated DATETIME DEFAULT CURRENT_TIMESTAMP ON UPDATE CURRENT_TIMESTAMP COMMENT 'DB 수정일시'
) COMMENT='HubSpot 영업 통화 기록';
```

### sales_meetings (미팅 기록)

```sql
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
    last_updated DATETIME DEFAULT CURRENT_TIMESTAMP ON UPDATE CURRENT_TIMESTAMP COMMENT 'DB 수정일시'
) COMMENT='HubSpot 영업 미팅 기록';
```

### sales_notes (노트 기록)

```sql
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
    last_updated DATETIME DEFAULT CURRENT_TIMESTAMP ON UPDATE CURRENT_TIMESTAMP COMMENT 'DB 수정일시'
) COMMENT='HubSpot 영업 노트 기록';
```

### sales_emails (1:1 개인 이메일)

```sql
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
    last_updated DATETIME DEFAULT CURRENT_TIMESTAMP ON UPDATE CURRENT_TIMESTAMP COMMENT 'DB 수정일시'
) COMMENT='HubSpot 영업 이메일 기록 (1:1 개인 이메일)';
```

## 관계

- `sales_*.hubspot_owner_id` → `hubspot_users.owner_id` (활동 담당자)
- `sales_*.contact_ids` → `leads.lead_id` (JSON 배열로 연결)
- `sales_*.deal_ids` → `deals.deal_id` (JSON 배열로 연결)

## 구현 파일

| 파일 | 설명 |
|------|------|
| `src/engagement_etl/hubspot_engagements.py` | HubSpot Engagements API 클라이언트 |
| `src/engagement_etl/sales_activities_sync.py` | 동기화 메인 스크립트 |
| `src/engagement_etl/backfill_sales_activities.py` | 전체 데이터 backfill |
| `src/engagement_etl/db_loader.py` | DB 저장 메서드 (upsert_sales_*) |

## 사용법

### 전체 동기화

```bash
# 4가지 유형 모두 동기화
python -m src.engagement_etl.sales_activities_sync

# Dry-run (테스트)
python -m src.engagement_etl.sales_activities_sync --dry-run

# 특정 유형만 동기화
python -m src.engagement_etl.sales_activities_sync --types calls,meetings
```

### 증분 동기화

```bash
# 마지막 동기화 이후 데이터만
python -m src.engagement_etl.sales_activities_sync --incremental
```

### Backfill (전체 히스토리)

```bash
# 전체 데이터 backfill
python -m src.engagement_etl.backfill_sales_activities

# Dry-run
python -m src.engagement_etl.backfill_sales_activities --dry-run

# 특정 유형만
python -m src.engagement_etl.backfill_sales_activities --types emails
```

## 분석 쿼리 예시

### 담당자별 활동량

```sql
SELECT
    u.firstname,
    u.lastname,
    DATE_FORMAT(c.call_timestamp, '%Y-%m') as month,
    COUNT(*) as call_count
FROM sales_calls c
JOIN hubspot_users u ON c.hubspot_owner_id = u.owner_id
WHERE c.call_timestamp >= DATE_SUB(CURDATE(), INTERVAL 6 MONTH)
GROUP BY u.owner_id, month
ORDER BY month DESC, call_count DESC;
```

### 담당자별 전체 활동 통계

```sql
SELECT
    u.firstname,
    u.lastname,
    (SELECT COUNT(*) FROM sales_calls c WHERE c.hubspot_owner_id = u.owner_id) as calls,
    (SELECT COUNT(*) FROM sales_meetings m WHERE m.hubspot_owner_id = u.owner_id) as meetings,
    (SELECT COUNT(*) FROM sales_emails e WHERE e.hubspot_owner_id = u.owner_id) as emails,
    (SELECT COUNT(*) FROM sales_notes n WHERE n.hubspot_owner_id = u.owner_id) as notes
FROM hubspot_users u
WHERE u.archived = 0
ORDER BY (calls + meetings + emails + notes) DESC;
```

### 특정 Deal의 활동 이력

```sql
SELECT 'call' as type, call_id as id, call_timestamp as ts, call_title as title
FROM sales_calls WHERE JSON_CONTAINS(deal_ids, '"12345"')
UNION ALL
SELECT 'meeting', meeting_id, meeting_timestamp, meeting_title
FROM sales_meetings WHERE JSON_CONTAINS(deal_ids, '"12345"')
UNION ALL
SELECT 'email', email_id, email_timestamp, email_subject
FROM sales_emails WHERE JSON_CONTAINS(deal_ids, '"12345"')
UNION ALL
SELECT 'note', note_id, note_timestamp, LEFT(note_body, 50)
FROM sales_notes WHERE JSON_CONTAINS(deal_ids, '"12345"')
ORDER BY ts DESC;
```

### 특정 Contact의 활동 이력

```sql
SELECT 'call' as type, call_id as id, call_timestamp as ts, call_title as title
FROM sales_calls WHERE JSON_CONTAINS(contact_ids, '"67890"')
UNION ALL
SELECT 'meeting', meeting_id, meeting_timestamp, meeting_title
FROM sales_meetings WHERE JSON_CONTAINS(contact_ids, '"67890"')
UNION ALL
SELECT 'email', email_id, email_timestamp, email_subject
FROM sales_emails WHERE JSON_CONTAINS(contact_ids, '"67890"')
ORDER BY ts DESC;
```

### 성사된 Deal의 활동 패턴

```sql
SELECT
    d.deal_id,
    d.deal_name,
    d.amount,
    (SELECT COUNT(*) FROM sales_calls c WHERE JSON_CONTAINS(c.deal_ids, CONCAT('"', d.deal_id, '"'))) as calls,
    (SELECT COUNT(*) FROM sales_meetings m WHERE JSON_CONTAINS(m.deal_ids, CONCAT('"', d.deal_id, '"'))) as meetings,
    (SELECT COUNT(*) FROM sales_emails e WHERE JSON_CONTAINS(e.deal_ids, CONCAT('"', d.deal_id, '"'))) as emails
FROM deals d
WHERE d.is_won = 1
ORDER BY d.amount DESC
LIMIT 20;
```
