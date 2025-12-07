# HubSpot Users (Owners)

HubSpot Owner (영업담당자, 마케터 등) 정보를 동기화합니다.

## 스키마

```sql
CREATE TABLE hubspot_users (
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
```

## 관계

- `deals.hubspot_owner_id` → `hubspot_users.owner_id` (Deal 담당자)

## 구현 파일

| 파일 | 설명 |
|------|------|
| `src/engagement_etl/hubspot_owners.py` | HubSpot Owners API 클라이언트 |
| `src/engagement_etl/hubspot_user_sync.py` | 전체 사용자 동기화 스크립트 |
| `src/engagement_etl/backfill_hubspot_users.py` | Deals 참조 사용자 backfill |

## 사용법

### 전체 동기화

HubSpot의 모든 Owner를 동기화합니다.

```bash
# 전체 동기화
python -m src.engagement_etl.hubspot_user_sync

# Dry-run (테스트)
python -m src.engagement_etl.hubspot_user_sync --dry-run

# 비활성화된 사용자 포함
python -m src.engagement_etl.hubspot_user_sync --include-archived
```

### Backfill (Deals 기반)

`deals.hubspot_owner_id`에 참조된 Owner 중 누락된 사용자만 동기화합니다.

```bash
# Backfill 실행
python -m src.engagement_etl.backfill_hubspot_users

# Dry-run
python -m src.engagement_etl.backfill_hubspot_users --dry-run
```

## Teams 필드 구조

```json
[
    {"id": "12345", "name": "Sales Team"},
    {"id": "67890", "name": "Marketing Team"}
]
```

## 활용 예시

### 담당자별 딜 현황

```sql
SELECT
    u.firstname,
    u.lastname,
    u.email,
    COUNT(d.deal_id) as deal_count,
    SUM(d.amount) as total_amount,
    SUM(CASE WHEN d.is_won = 1 THEN d.amount ELSE 0 END) as won_amount
FROM hubspot_users u
LEFT JOIN deals d ON u.owner_id = d.hubspot_owner_id
GROUP BY u.owner_id
ORDER BY won_amount DESC;
```

### 팀별 성과

```sql
SELECT
    JSON_UNQUOTE(JSON_EXTRACT(team.team, '$.name')) as team_name,
    COUNT(DISTINCT u.owner_id) as member_count,
    COUNT(d.deal_id) as deal_count,
    SUM(CASE WHEN d.is_won = 1 THEN d.amount ELSE 0 END) as won_amount
FROM hubspot_users u
CROSS JOIN JSON_TABLE(
    u.teams,
    '$[*]' COLUMNS (team JSON PATH '$')
) as team
LEFT JOIN deals d ON u.owner_id = d.hubspot_owner_id
GROUP BY team_name
ORDER BY won_amount DESC;
```
