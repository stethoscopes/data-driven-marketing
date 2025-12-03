# Engagement Events (참여 이벤트)

리드의 웹사이트 및 이메일 상호작용 이벤트를 수집하고 UTM 파라미터를 추적합니다.

## 스키마

```sql
CREATE TABLE engagement_events (
    event_id BIGINT AUTO_INCREMENT PRIMARY KEY COMMENT '이벤트 고유 ID',
    lead_id VARCHAR(50) NOT NULL COMMENT 'HubSpot Contact ID (FK: leads)',
    event_type VARCHAR(50) NOT NULL COMMENT '이벤트 유형 (page_view/form_submit/email_open/email_click)',
    event_timestamp DATETIME NOT NULL COMMENT '이벤트 발생 시각',
    content_id VARCHAR(50) COMMENT '연결된 콘텐츠 ID (FK: contents)',
    email_campaign_id VARCHAR(50) COMMENT '이메일 캠페인 ID (FK: email_campaigns)',
    form_id VARCHAR(50) COMMENT '폼 ID (FK: forms)',
    page_url VARCHAR(2000) COMMENT '페이지 URL (UTM 파라미터 포함)',
    utm_source VARCHAR(100) COMMENT 'UTM 소스 (google, facebook 등)',
    utm_medium VARCHAR(100) COMMENT 'UTM 매체 (cpc, email, social 등)',
    utm_campaign VARCHAR(255) COMMENT 'UTM 캠페인명',
    utm_content VARCHAR(255) COMMENT 'UTM 콘텐츠 (광고 구분용)',
    utm_term VARCHAR(255) COMMENT 'UTM 검색어',
    created_at DATETIME DEFAULT CURRENT_TIMESTAMP COMMENT 'DB 생성일시',
    INDEX idx_events_lead (lead_id),
    INDEX idx_events_type (event_type),
    INDEX idx_events_timestamp (event_timestamp),
    INDEX idx_events_content (content_id)
) COMMENT='리드 참여 이벤트 로그';
```

## 이벤트 유형

| 이벤트 | 설명 | 데이터 소스 |
|--------|------|-----------|
| `page_view` | 웹페이지 방문 | HubSpot Analytics API |
| `form_submit` | 폼 제출 | HubSpot Forms API |
| `email_open` | 이메일 열람 | HubSpot Email Events API |
| `email_click` | 이메일 내 링크 클릭 | HubSpot Email Events API |

## UTM 파라미터

`engagement_events` 테이블에서 UTM 추적 지원:

| 컬럼 | 타입 | 설명 | 예시 |
|-----|------|------|------|
| page_url | VARCHAR(2000) | 전체 페이지 URL | https://example.com/blog?utm_source=google |
| utm_source | VARCHAR(100) | 트래픽 소스 | google, facebook, linkedin |
| utm_medium | VARCHAR(100) | 마케팅 매체 | cpc, email, social, organic |
| utm_campaign | VARCHAR(255) | 캠페인 이름 | spring_sale_2025 |
| utm_content | VARCHAR(255) | 광고 콘텐츠 구분 | banner_a, text_link |
| utm_term | VARCHAR(255) | 검색 키워드 | hr software |

## 관련 테이블

### email_campaigns

```sql
CREATE TABLE email_campaigns (
    email_campaign_id VARCHAR(50) PRIMARY KEY COMMENT 'HubSpot 이메일 캠페인 ID',
    name VARCHAR(255) COMMENT '캠페인명',
    subject VARCHAR(500) COMMENT '이메일 제목',
    counters JSON COMMENT '통계 (sent, open, click 등)',
    hubspot_created_at DATETIME COMMENT 'HubSpot 생성일시',
    created_at DATETIME DEFAULT CURRENT_TIMESTAMP COMMENT 'DB 생성일시'
) COMMENT='이메일 캠페인 메타데이터';
```

### forms

```sql
CREATE TABLE forms (
    form_id VARCHAR(50) PRIMARY KEY COMMENT 'HubSpot 폼 GUID',
    name VARCHAR(255) COMMENT '폼 이름',
    form_type VARCHAR(50) COMMENT '폼 타입 (hubspot, popup 등)',
    field_groups JSON COMMENT '필드 그룹 정의',
    hubspot_created_at DATETIME COMMENT 'HubSpot 생성일시',
    created_at DATETIME DEFAULT CURRENT_TIMESTAMP COMMENT 'DB 생성일시'
) COMMENT='HubSpot 폼 메타데이터';
```

## 사용법

```bash
# 증분 동기화 (마지막 실행 이후 이벤트)
python -m src.engagement_etl.main

# 전체 동기화
python -m src.engagement_etl.main --full-sync
```

## Backfill 스크립트

전체 Contact에 대한 이벤트 소급 적용 스크립트입니다. 모두 incremental commit을 지원하여 중단 시에도 재시작 가능합니다.

```bash
# Page Views Backfill (전체 contact 대상)
python -m src.engagement_etl.backfill_page_views
python -m src.engagement_etl.backfill_page_views --dry-run
python -m src.engagement_etl.backfill_page_views --limit 100

# Form Submissions Backfill
python -m src.engagement_etl.backfill_form_submissions
python -m src.engagement_etl.backfill_form_submissions --dry-run
python -m src.engagement_etl.backfill_form_submissions --force  # 이미 처리된 contact도 재처리

# Email Events Backfill (email_open, email_click)
python -m src.engagement_etl.backfill_email_events
python -m src.engagement_etl.backfill_email_events --dry-run
python -m src.engagement_etl.backfill_email_events --force

# Content ID Backfill (hs_content_id → content_id 매핑)
python -m src.engagement_etl.backfill_content_id
python -m src.engagement_etl.backfill_content_id --dry-run

# Email Campaigns Backfill (이벤트에 참조된 캠페인 메타데이터)
python -m src.engagement_etl.backfill_email_campaigns
python -m src.engagement_etl.backfill_email_campaigns --dry-run

# Forms Backfill (이벤트에 참조된 폼 메타데이터)
python -m src.engagement_etl.backfill_forms
python -m src.engagement_etl.backfill_forms --dry-run
```

| 스크립트 | 대상 | API |
|---------|-----|-----|
| `backfill_page_views` | `page_view` 이벤트 | Events API v3 (`e_visited_page`) |
| `backfill_form_submissions` | `form_submit` 이벤트 | Events API v3 (`e_form_submission_v2`) |
| `backfill_email_events` | `email_open`, `email_click` 이벤트 | Email Events API v1 |
| `backfill_content_id` | content_id 매핑 | DB 직접 업데이트 (hs_content_id 기반) |
| `backfill_email_campaigns` | email_campaigns 테이블 | Marketing Email API |
| `backfill_forms` | forms 테이블 | Forms API v3 |
