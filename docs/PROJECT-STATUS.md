# Data-Driven Marketing 프로젝트 현황

> 최종 업데이트: 2025-12-03

## 1. 프로젝트 개요

HubSpot CRM/CMS 데이터를 MariaDB 데이터 웨어하우스로 동기화하여, 마케터가 데이터 기반 의사결정을 할 수 있도록 지원하는 파이프라인입니다.

**핵심 목표:**
- HubSpot 분산 데이터를 통합 분석 가능한 형태로 구조화
- LLM 기반 콘텐츠 자동 분류로 수작업 태깅 제거
- 마케팅 타겟팅 및 성과 분석을 위한 표준 기준(Playbook) 정립

---

## 2. 데이터 파이프라인 상세

### 2.1 Content Sync (콘텐츠 동기화)

HubSpot CMS의 모든 공개 콘텐츠를 동기화합니다.

| 콘텐츠 타입 | HubSpot API | 설명 |
|------------|-------------|------|
| Blog Posts | `/cms/v3/blogs/posts` | 블로그 글 |
| Landing Pages | `/cms/v3/pages/landing-pages` | 랜딩 페이지 (이벤트, 캠페인) |
| Site Pages | `/cms/v3/pages/site-pages` | 일반 웹페이지 |

**동기화 방식:**
- 증분 동기화: 최근 7일간 업데이트된 콘텐츠만 처리
- 전체 동기화: 모든 published 콘텐츠 재동기화

### 2.2 LLM 기반 콘텐츠 자동 분류

GPT-4를 활용하여 콘텐츠 메타데이터를 자동 생성합니다. 콘텐츠 제목, 본문, 메타 설명을 입력으로 받아 다음 필드를 추출합니다.

| 필드 | 설명 | 분류 기준 |
|-----|------|----------|
| `topic` | HR 주제 카테고리 | 채용, 성과관리, 육성, 조직문화, 평가보상, 인사운영, 기타 |
| `funnel_stage` | 마케팅 퍼널 단계 | TOFU(인지), MOFU(고려), BOFU(결정) |
| `tags` | 키워드 태그 (JSON) | 콘텐츠 내 핵심 키워드 3~5개 |

**처리 방식:**
- 신규 콘텐츠: 동기화 시 자동 분류
- 기존 콘텐츠: `topic IS NULL`인 콘텐츠만 선별하여 backfill
- 이미 분류된 콘텐츠는 API 호출 없이 스킵 (비용 최적화)

### 2.3 Engagement ETL (참여 이벤트 수집)

리드의 웹사이트 및 이메일 상호작용을 추적합니다.

| 이벤트 타입 | 데이터 소스 | 수집 정보 |
|------------|-----------|----------|
| `page_view` | HubSpot Analytics API | 방문 URL, content_id, UTM 파라미터 |
| `form_submit` | HubSpot Forms API | 제출 폼, 입력 필드값 |
| `email_open` | HubSpot Email Events API | 이메일 열람 시각, 캠페인 ID |
| `email_click` | HubSpot Email Events API | 클릭 URL, 링크 ID |

**Backfill 특징:**
- Incremental Commit: 각 contact 처리 후 즉시 커밋 (중단 시 데이터 손실 없음)
- Resumable: 이미 처리된 lead_id는 자동 스킵 (API 호출 최소화)
- `--force` 옵션으로 전체 재처리 가능

### 2.4 Contact 및 Deal 동기화

| 데이터 | API | 주요 필드 |
|-------|-----|----------|
| Contacts | `/crm/v3/objects/contacts` | email, company, job_title, jobtitle_seniority, lifecyclestage |
| Deals | `/crm/v3/objects/deals` | dealname, amount, dealstage, is_won, close_date |
| Deal-Contact 연결 | `/crm/v4/objects/deals/associations` | N:M 관계 매핑 |

**Lifecyclestage 매핑:**
HubSpot 계정의 커스텀 라벨 설정으로 인해 별도 매핑 테이블 유지

| HubSpot Internal Value | 매핑 값 | 비고 |
|-----------------------|---------|------|
| `other` | Unclassified | 분류 전 |
| `1643490002` | LEAD | 리드 |
| `1872024283` | MQL | 마케팅 적격 리드 |
| `customer` | SQL | 세일즈 적격 리드 (주의: internal value가 'customer') |
| `1871746778` | Opportunity | 영업 기회 |

> **고객 식별:** lifecyclestage에 'Customer' 값이 없어, `deals.is_won = 1`인 딜과 연결된 리드를 고객으로 정의

---

## 3. 데이터 모델

```
┌─────────────┐     ┌───────────────────┐     ┌─────────────┐
│   leads     │────▶│ engagement_events │◀────│  contents   │
│             │     │                   │     │             │
│ lead_id     │     │ lead_id           │     │ content_id  │
│ email       │     │ event_type        │     │ title       │
│ company     │     │ content_id        │     │ topic       │
│ job_title   │     │ event_timestamp   │     │ funnel_stage│
│ seniority   │     │ utm_*             │     │ tags        │
│ lifecycle   │     └───────────────────┘     └─────────────┘
└──────┬──────┘
       │
       ▼
┌─────────────────┐     ┌─────────────┐
│  deal_contacts  │────▶│    deals    │
│                 │     │             │
│ lead_id         │     │ deal_id     │
│ deal_id         │     │ amount      │
└─────────────────┘     │ is_won      │
                        │ close_date  │
                        └─────────────┘
```

---

## 4. 마케팅 Playbook

타겟팅 및 분석을 위한 표준 기준을 정의한 문서입니다. → [`marketing-playbook.md`](./marketing-playbook.md)

### 4.1 세그먼트 정의

| 기준 | 세그먼트 | 조건 |
|-----|---------|------|
| 직급 | 임원급 | C-Level, VP, Director |
| 직급 | 실무급 | Manager |
| 직급 | 담당자 | Staff |
| 관심도 | 높음 | 특정 주제 콘텐츠 3회+ 조회 |
| 관심도 | 보통 | 2회 조회 |
| 관심도 | 낮음 | 1회 조회 |
| 활동 기간 | 최근 | 3개월 이내 |
| 활동 기간 | 휴면 | 6개월+ 미활동 |

### 4.2 주제(Topic) 키워드 매핑

콘텐츠 필터링 시 `contents.topic` 또는 `contents.title`에서 검색합니다.

| 주제 | 검색 키워드 |
|-----|-----------|
| AI/인공지능 | AI, 인공지능, ChatGPT, GPT, LLM, 생성형 |
| 성과관리 | OKR, KPI, 목표, 성과, 피드백, 평가 |
| 채용 | 채용, 면접, 공고, 인재확보, 리크루팅 |
| 조직문화 | 조직문화, 몰입, 복지, 리모트, MZ |
| 인재육성 | 육성, 교육, 역량, 리더십, 온보딩 |

### 4.3 콘텐츠 기여(Attribution) 로직

콘텐츠가 매출에 기여했는지 판단할 때, **시점 검증**이 필수입니다.

| 시나리오 | 기여 인정 |
|---------|:--------:|
| 콘텐츠 조회 → 딜 클로즈 | ✅ |
| 딜 클로즈 → 콘텐츠 조회 | ❌ |

```sql
-- 핵심 조건
WHERE d.close_date >= DATE(e.event_timestamp)
```

---

## 5. 분석 시뮬레이션

마케터의 실제 비즈니스 질문을 기반으로 데이터 분석 시나리오를 시뮬레이션하고 있습니다. 각 분석은 질문 해석 → 쿼리 설계 → 결과 도출 → 인사이트 정리의 과정을 거쳐 문서화됩니다.

### 수행된 분석

| 분석 | 비즈니스 질문 | 주요 결과 |
|-----|--------------|----------|
| [웨비나 타겟팅](./analyses/2025-12-02-ai-webinar-targeting.md) | "AI 기술에 관심 있는 임원급 리드에게 웨비나 홍보" | 7명 추출, Opportunity 2명 우선 초대 권장 |
| [이탈 위험 고객](./analyses/2025-12-02-churn-risk-customers.md) | "관심도가 급격히 떨어진 기존 고객 관리" | 20명+ 이탈 위험, 8명 완전 이탈(100%) |
| [콘텐츠 ROI](./analyses/2025-12-02-content-roi-q3.md) | "지난 분기 블로그 글의 매출 기여도" | 13건 기여, ₩2.7억 (시점 검증 후 74% 감소) |

상세 분석 과정은 [`docs/analyses/`](./analyses/) 폴더를 참조하세요.

### 분석 가능 영역

| 관점 | 분석 케이스 |
|-----|-----------|
| 마케팅 | 채널별 ROI, MQL 전환 콘텐츠, 퍼널 전환율, 재활성화 대상 |
| 영업 | Won/Lost 패턴, 딜 속도 분석, 파이프라인 예측 |
| 고객 성공 | 확장 기회, 다중 리드 계정(ABM), 이탈 예측 |

---

## 6. 발견된 이슈 및 해결

| 이슈 | 원인 | 해결 방법 |
|-----|------|----------|
| lifecyclestage 매핑 오류 | HubSpot 커스텀 라벨 설정 (`customer` internal value → UI에서는 'SQL') | `lifecycle_mapper.py`에 정확한 매핑 테이블 구현 |
| 콘텐츠 ROI 74% 과대 계상 | 딜 클로즈 후 콘텐츠 조회 건을 기여로 잘못 포함 | 쿼리에 `close_date >= event_timestamp` 시점 검증 추가 |
| 고객 식별 불가 | lifecyclestage에 'Customer' 단계 없음 | Won Deal (`is_won = 1`) 기준으로 고객 정의 |
| Backfill 중단 시 재시작 문제 | 처음부터 API 재호출 | lead_id 기준 스킵 로직 구현 (이미 처리된 건 API 호출 안 함) |

---

## 7. 기술 스택

| 구성 요소 | 기술 |
|----------|------|
| 언어 | Python 3.10+ |
| 데이터베이스 | MariaDB (Docker) |
| API | HubSpot CRM/CMS/Analytics API |
| LLM | OpenAI GPT-4 |
| 패키지 관리 | pip + requirements.txt |

---

*Generated by Claude Code*
