# HubSpot Engagement 데이터 웨어하우스 사양

## 개요

HubSpot CRM/CMS 데이터를 MariaDB 데이터 웨어하우스로 동기화하여 마케팅 타겟팅 및 분석을 지원하는 시스템입니다.

## 전체 시스템 흐름도

```mermaid
flowchart LR
    %% ===== HubSpot Sources =====
    subgraph HS["☁️ HubSpot"]
        direction TB
        HS_BLOG["📝 Blog API"]
        HS_CONTACT["👤 Contacts API"]
        HS_DEAL["💰 Deals API"]
        HS_EVENT["📊 Events API v3"]
        HS_EMAIL["✉️ Email Events API"]
        HS_CAMP["📧 Campaign API"]
    end

    %% ===== ETL Processing =====
    subgraph ETL["🐍 Python ETL"]
        direction TB

        subgraph CS["content_sync"]
            CS_FETCH["콘텐츠 수집"]
            CS_LLM["LLM 분류<br/>topic, tags"]
        end

        subgraph EE["engagement_etl"]
            EE_CONTACT["Contact 수집"]
            EE_SENIOR["Seniority 분류<br/>C-Level~Staff"]
            EE_LIFE["Lifecycle 매핑"]
            EE_EVENT["이벤트 수집"]
            EE_UTM["UTM 파싱"]
            EE_DEAL["Deal 수집"]
            EE_STAGE["Stage 매핑<br/>284개"]
            EE_PIPE["Pipeline 매핑<br/>27개"]
            EE_PROP["Properties<br/>판매가능성, 제품"]
        end
    end

    %% ===== Database =====
    subgraph DB["🗄️ MariaDB"]
        direction TB
        DB_CONT["contents<br/>1,008건"]
        DB_LEAD["leads<br/>29,867건"]
        DB_DEAL["deals<br/>38,225건"]
        DB_DC["deal_contacts"]
        DB_EVT["engagement_events"]
        DB_CAMP["email_campaigns"]
        DB_FORM["forms"]

        DB_SESS["sessions<br/>🔶 예정"]
    end

    %% ===== Analysis =====
    subgraph ANAL["📊 분석 활용"]
        direction TB
        A_TARGET["리드 타겟팅<br/>임원급 + 관심 토픽"]
        A_UTM["UTM 분석<br/>채널별 전환율"]
        A_ROI["콘텐츠 ROI<br/>Deal 기여도"]
        A_CHURN["이탈 위험<br/>활동 감소 리드"]
    end

    %% ===== Automation (Planned) =====
    subgraph AUTO["⚙️ 자동화 🔶 예정"]
        direction TB
        AU_CRON["cron job<br/>매일 02:00"]
        AU_SLACK["Teams 알림"]
        AU_DEPLOY["운영 배포"]
    end

    %% ===== Data Flows =====
    HS_BLOG --> CS_FETCH --> CS_LLM --> DB_CONT

    HS_CONTACT --> EE_CONTACT --> EE_SENIOR --> DB_LEAD
    EE_CONTACT --> EE_LIFE --> DB_LEAD

    HS_EVENT --> EE_EVENT --> EE_UTM --> DB_EVT
    HS_EMAIL --> EE_EVENT
    HS_CAMP --> EE_EVENT --> DB_CAMP

    HS_DEAL --> EE_DEAL --> EE_STAGE --> DB_DEAL
    EE_DEAL --> EE_PIPE --> DB_DEAL
    EE_DEAL --> EE_PROP --> DB_DEAL
    EE_DEAL --> DB_DC

    DB_CONT --> A_TARGET
    DB_LEAD --> A_TARGET
    DB_EVT --> A_TARGET
    DB_EVT --> A_UTM
    DB_EVT --> A_CHURN
    DB_DEAL --> A_ROI
    DB_DC --> A_ROI

    DB_EVT -.-> DB_SESS

    ETL -.-> AU_CRON
    AU_CRON -.-> AU_SLACK
    AU_SLACK -.-> AU_DEPLOY

    %% ===== Styling =====
    %% HubSpot - Blue
    style HS_BLOG fill:#e3f2fd,stroke:#1976d2
    style HS_CONTACT fill:#e3f2fd,stroke:#1976d2
    style HS_DEAL fill:#e3f2fd,stroke:#1976d2
    style HS_EVENT fill:#e3f2fd,stroke:#1976d2
    style HS_EMAIL fill:#e3f2fd,stroke:#1976d2
    style HS_CAMP fill:#e3f2fd,stroke:#1976d2

    %% ETL - Green (Implemented)
    style CS_FETCH fill:#c8e6c9,stroke:#2e7d32
    style CS_LLM fill:#c8e6c9,stroke:#2e7d32
    style EE_CONTACT fill:#c8e6c9,stroke:#2e7d32
    style EE_SENIOR fill:#c8e6c9,stroke:#2e7d32
    style EE_LIFE fill:#c8e6c9,stroke:#2e7d32
    style EE_EVENT fill:#c8e6c9,stroke:#2e7d32
    style EE_UTM fill:#c8e6c9,stroke:#2e7d32
    style EE_DEAL fill:#c8e6c9,stroke:#2e7d32
    style EE_STAGE fill:#c8e6c9,stroke:#2e7d32
    style EE_PIPE fill:#c8e6c9,stroke:#2e7d32
    style EE_PROP fill:#c8e6c9,stroke:#2e7d32

    %% Database - Yellow (Implemented)
    style DB_CONT fill:#fff9c4,stroke:#f9a825
    style DB_LEAD fill:#fff9c4,stroke:#f9a825
    style DB_DEAL fill:#fff9c4,stroke:#f9a825
    style DB_DC fill:#fff9c4,stroke:#f9a825
    style DB_EVT fill:#fff9c4,stroke:#f9a825
    style DB_CAMP fill:#fff9c4,stroke:#f9a825
    style DB_FORM fill:#fff9c4,stroke:#f9a825

    %% Database - Orange (Planned)
    style DB_SESS fill:#fff3e0,stroke:#ef6c00,stroke-dasharray: 5 5

    %% Analysis - Purple
    style A_TARGET fill:#e1bee7,stroke:#7b1fa2
    style A_UTM fill:#e1bee7,stroke:#7b1fa2
    style A_ROI fill:#e1bee7,stroke:#7b1fa2
    style A_CHURN fill:#e1bee7,stroke:#7b1fa2

    %% Automation - Orange (Planned)
    style AU_CRON fill:#fff3e0,stroke:#ef6c00,stroke-dasharray: 5 5
    style AU_SLACK fill:#fff3e0,stroke:#ef6c00,stroke-dasharray: 5 5
    style AU_DEPLOY fill:#fff3e0,stroke:#ef6c00,stroke-dasharray: 5 5
```

### 범례

| 색상 | 스타일 | 의미 |
|------|--------|------|
| 🔵 파랑 | 실선 | HubSpot 데이터 소스 |
| 🟢 녹색 | 실선 | ETL 처리 (구현 완료) |
| 🟡 노랑 | 실선 | MariaDB 테이블 (구현 완료) |
| 🟣 보라 | 실선 | 분석 활용 |
| 🟠 주황 | **점선** | 구현 예정 |

## Feature 문서

| Feature | 설명 | 문서 |
|---------|------|------|
| Leads | Contact 정보, Seniority/Lifecycle 분류 | [leads.md](features/leads.md) |
| Deals | Deal 정보, Pipeline/Stage 매핑 | [deals.md](features/deals.md) |
| Contents | 콘텐츠 메타데이터, LLM 기반 Topic 분류 | [contents.md](features/contents.md) |
| Engagement Events | 참여 이벤트, UTM 추적 | [engagement-events.md](features/engagement-events.md) |
| Analytics Queries | 분석 쿼리 모음 | [analytics-queries.md](features/analytics-queries.md) |

## 테이블 구성

| 테이블 | 설명 | 주요 필드 |
|--------|------|----------|
| `leads` | HubSpot Contact 정보 | lead_id, email, company, job_title, jobtitle_seniority, lifecyclestage |
| `contents` | 웹사이트 콘텐츠 메타데이터 | content_id, title, topic, tags, funnel_stage |
| `engagement_events` | 모든 상호작용 이벤트 | lead_id, event_type, event_timestamp, content_id |
| `deals` | HubSpot Deal 정보 | deal_id, deal_name, amount, deal_stage, pipeline_id, close_date |
| `deal_contacts` | Deal-Contact 연결 (N:M) | deal_id, contact_id |
| `email_campaigns` | 이메일 캠페인 정보 | email_campaign_id, name, subject, counters |
| `forms` | HubSpot 폼 정보 | form_id, name, form_type, field_groups |
| `etl_logs` | ETL 실행 이력 | job_name, status, records_processed |

## 아키텍처

```
HubSpot CRM/CMS
      │
      ▼
┌─────────────────┐
│  Python ETL     │
│  - content_sync │
│  - engagement   │
│  - llm_proc     │
└────────┬────────┘
         │
         ▼
┌─────────────────┐
│    MariaDB      │
│  engagement_dw  │
└─────────────────┘
```

## 빠른 시작

```bash
# Docker (MariaDB)
docker compose up -d

# 콘텐츠 동기화
python -m src.content_sync.main

# Engagement ETL
python -m src.engagement_etl.main

# Deal 동기화
python -m src.engagement_etl.deal_sync
```

---

*문서 작성일: 2025-12-02*
