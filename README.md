# Data-Driven Marketing

HubSpot 데이터를 활용한 마케팅 분석 파이프라인

## 개요

HubSpot CRM/CMS 데이터를 MariaDB 데이터 웨어하우스로 동기화하여 마케팅 분석을 지원합니다.

### 주요 기능

- **Content Sync**: HubSpot 블로그/페이지 콘텐츠 동기화
- **Engagement ETL**: 리드 참여 이벤트 (page_view, form_submit, email_open, email_click) 수집
- **LLM 메타데이터**: GPT 기반 콘텐츠 분류 (topic, tags, funnel_stage)

## 프로젝트 구조

```
data-driven-marketing/
├── database/           # DB 스키마 및 마이그레이션
├── docs/               # 설계 문서
├── logs/               # 실행 로그 (gitignored)
├── scripts/            # 실행 스크립트
└── src/
    ├── content_sync/   # 콘텐츠 동기화 모듈
    └── engagement_etl/ # 참여 이벤트 ETL 모듈
```

## 설치

```bash
# 가상환경 생성
python -m venv venv
source venv/bin/activate

# 의존성 설치
pip install -r requirements.txt

# 환경변수 설정
cp .env.example .env
# .env 파일에 HUBSPOT_API_KEY, DB 정보 입력
```

## 실행

### Docker (MariaDB)

```bash
docker compose up -d
```

### Content Sync

```bash
# 콘텐츠 동기화 (블로그 + 랜딩 + 사이트 페이지)
python -m src.content_sync.main

# 전체 동기화
python -m src.content_sync.main --full-sync

# LLM 메타데이터 backfill
python -m src.content_sync.backfill_metadata
```

### Engagement ETL

```bash
# 증분 동기화 (마지막 실행 이후 이벤트)
python -m src.engagement_etl.main

# 전체 동기화
python -m src.engagement_etl.main --full-sync

# Backfill 스크립트 (전체 contact 대상)
python -m src.engagement_etl.backfill_page_views
python -m src.engagement_etl.backfill_form_submissions
python -m src.engagement_etl.backfill_email_events
python -m src.engagement_etl.backfill_content_id

# Contacts Backfill
python -m src.engagement_etl.backfill_contacts

# Deal 동기화
python -m src.engagement_etl.deal_sync

# Deal 전체 동기화
python -m src.engagement_etl.deal_sync --full-sync

# HubSpot Users (Owners) 동기화
python -m src.engagement_etl.hubspot_user_sync

# HubSpot Users Backfill (Deals 참조 기준)
python -m src.engagement_etl.backfill_hubspot_users
```

## 데이터 모델

| 테이블 | 설명 |
|--------|------|
| `leads` | HubSpot Contact 정보 |
| `contents` | 웹 콘텐츠 메타데이터 |
| `engagement_events` | 참여 이벤트 로그 |
| `deals` | HubSpot Deal 정보 |
| `deal_contacts` | Deal-Contact 연결 (N:M) |
| `hubspot_users` | HubSpot 사용자 (Owner) 정보 |
| `email_campaigns` | 이메일 캠페인 정보 |
| `forms` | HubSpot 폼 정보 |
| `etl_logs` | ETL 실행 이력 |

## 문서

- [Engagement 데이터 개선 로드맵](docs/engagement-data-improvement-roadmap.md)
- [HubSpot 파이프라인 설계](docs/hubspot-engagement-pipeline-plan.md)
- [구현 계획](docs/implementation-plan.md)
