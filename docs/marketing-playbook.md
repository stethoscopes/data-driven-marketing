# Marketing Targeting Playbook

마케팅 캠페인 타겟팅을 위한 기준과 쿼리 가이드입니다.

## 1. 세그먼트 정의

### 직급 기준 (jobtitle_seniority)

| 세그먼트 | 조건 | 설명 |
|---------|------|------|
| 임원급 | `C-Level`, `VP`, `Director` | 의사결정권자, 예산 승인권 |
| 실무급 | `Manager` | 실무 리더, 도입 검토자 |
| 담당자 | `Staff` | 실무 담당자, 사용자 |

```sql
-- 임원급 필터
WHERE jobtitle_seniority IN ('C-Level', 'VP', 'Director')

-- 실무급 이상
WHERE jobtitle_seniority IN ('C-Level', 'VP', 'Director', 'Manager')
```

### 라이프사이클 단계 (lifecyclestage)

> **주의**: HubSpot 계정 설정에 따라 internal value와 표시 라벨이 다릅니다.
> 매핑 정보는 `src/engagement_etl/lifecycle_mapper.py` 참조

| DB 값 | HubSpot Internal | 설명 | 타겟팅 용도 |
|------|-----------------|------|-----------|
| Unclassified | other | 분류 전 | - |
| LEAD | 1643490002 | 리드 | 육성 캠페인 |
| MQL | 1872024283 | 마케팅 적격 리드 | 웨비나, 데모 제안 |
| SQL | customer | 세일즈 적격 리드 | 영업 전달 |
| Opportunity | 1871746778 | 영업 기회 | 제안서, 견적 |

**고객 식별 기준** (Customer 라벨이 없으므로):
- `deals.is_won = 1` 인 딜과 연결된 리드 = 고객

### 관심도 수준

| 수준 | 조건 | 설명 |
|-----|------|------|
| 높음 (High) | 특정 주제 콘텐츠 3회+ 조회 | 강한 관심, 적극적 탐색 |
| 보통 (Medium) | 특정 주제 콘텐츠 2회 조회 | 관심 있음 |
| 낮음 (Low) | 1회 조회 | 탐색 단계 |

### 활동 기간 기준

| 기준 | 기간 | 용도 |
|-----|------|------|
| 최근 (Recent) | 3개월 | 웨비나, 이벤트 초대, 핫 리드 |
| 중기 (Mid-term) | 6개월 | 뉴스레터, 콘텐츠 추천 |
| 장기 (Long-term) | 12개월 | 전체 관심사 분석 |
| 휴면 (Dormant) | 6개월+ 활동 없음 | 재활성화 캠페인 |

```sql
-- 최근 3개월
WHERE event_timestamp >= DATE_SUB(NOW(), INTERVAL 3 MONTH)

-- 휴면 리드 (6개월 이상 활동 없음)
WHERE lead_id NOT IN (
    SELECT DISTINCT lead_id
    FROM engagement_events
    WHERE event_timestamp >= DATE_SUB(NOW(), INTERVAL 6 MONTH)
)
```

---

## 2. 주제(Topic) 키워드 매핑

콘텐츠 필터링 시 `contents.topic` 또는 `contents.title`에서 검색합니다.

| 주제 | 검색 키워드 | 관련 콘텐츠 예시 |
|-----|-----------|----------------|
| AI/인공지능 | `AI`, `인공지능`, `ChatGPT`, `GPT`, `LLM`, `생성형` | AI 채용, 생성형 AI 활용 |
| 성과관리 | `OKR`, `KPI`, `목표`, `성과`, `피드백`, `평가` | OKR 도입 가이드, 성과 면담 |
| 채용 | `채용`, `면접`, `공고`, `인재확보`, `지원자`, `리크루팅` | 채용 트렌드, 면접 질문 |
| 조직문화 | `조직문화`, `몰입`, `복지`, `리모트`, `하이브리드`, `MZ` | 조직문화 진단, 하이브리드 근무 |
| 인재육성 | `육성`, `교육`, `역량`, `리더십`, `온보딩`, `성장` | 리더십 개발, 신입 온보딩 |
| HR Tech | `HR테크`, `HRtech`, `HRIS`, `인사시스템`, `자동화` | HR 솔루션 비교, 도입 사례 |

```sql
-- AI 관련 콘텐츠 필터
WHERE (
    c.topic LIKE '%AI%'
    OR c.title LIKE '%AI%'
    OR c.title LIKE '%인공지능%'
    OR c.title LIKE '%ChatGPT%'
    OR c.title LIKE '%GPT%'
    OR c.title LIKE '%LLM%'
    OR c.title LIKE '%생성형%'
)
```

---

## 3. 퍼널 단계 (funnel_stage)

| 단계 | 설명 | 콘텐츠 유형 |
|-----|------|-----------|
| TOFU | 인지 (Top of Funnel) | 블로그, 뉴스, 트렌드 |
| MOFU | 고려 (Middle of Funnel) | 가이드, 사례 연구, 백서 |
| BOFU | 결정 (Bottom of Funnel) | 데모, 가격, 비교표, 도입 문의 |

```sql
-- BOFU 콘텐츠 조회자 (구매 의향 높음)
WHERE c.funnel_stage = 'BOFU'
```

---

## 4. 캠페인별 기본 타겟팅 가이드

### 웨비나 초대

**목적**: 특정 주제에 관심 있는 의사결정권자 초대

| 항목 | 기준 |
|-----|------|
| 직급 | 임원급 (C-Level, VP, Director) |
| 관심도 | 관련 주제 콘텐츠 2회+ 조회 |
| 기간 | 최근 3개월 |
| 추가 필터 | (선택) lifecyclestage IN ('LEAD', 'MQL', 'SQL') |

```sql
SELECT l.lead_id, l.email, l.firstname, l.lastname, l.job_title, l.company,
       COUNT(*) as topic_views
FROM leads l
JOIN engagement_events e ON l.lead_id = e.lead_id
JOIN contents c ON e.content_id = c.content_id
WHERE e.event_type = 'page_view'
  AND e.event_timestamp >= DATE_SUB(NOW(), INTERVAL 3 MONTH)
  AND l.jobtitle_seniority IN ('C-Level', 'VP', 'Director')
  AND (/* 주제 키워드 조건 */)
GROUP BY l.lead_id
HAVING COUNT(*) >= 2
ORDER BY topic_views DESC;
```

### 제품 데모 제안

**목적**: 구매 의향이 높은 리드에게 데모 제안

| 항목 | 기준 |
|-----|------|
| 직급 | 임원급 + Manager |
| 관심도 | BOFU 콘텐츠 1회+ 조회 |
| 기간 | 최근 1개월 |
| 추가 필터 | 진행 중인 딜 없음 |

```sql
SELECT l.lead_id, l.email, l.firstname, l.lastname, l.job_title, l.company
FROM leads l
JOIN engagement_events e ON l.lead_id = e.lead_id
JOIN contents c ON e.content_id = c.content_id
LEFT JOIN deal_contacts dc ON l.lead_id = dc.contact_id
WHERE e.event_type = 'page_view'
  AND e.event_timestamp >= DATE_SUB(NOW(), INTERVAL 1 MONTH)
  AND c.funnel_stage = 'BOFU'
  AND l.jobtitle_seniority IN ('C-Level', 'VP', 'Director', 'Manager')
  AND dc.contact_id IS NULL  -- 딜 없음
GROUP BY l.lead_id
ORDER BY COUNT(*) DESC;
```

### 뉴스레터/콘텐츠 추천

**목적**: 관심사 기반 맞춤 콘텐츠 발송

| 항목 | 기준 |
|-----|------|
| 직급 | 전체 |
| 관심도 | 특정 주제 1회+ 조회 |
| 기간 | 최근 6개월 |

### 재활성화 캠페인

**목적**: 휴면 리드 재참여 유도

| 항목 | 기준 |
|-----|------|
| 대상 | 6개월 이상 활동 없음 |
| 과거 관심 | 특정 주제 3회+ 조회 이력 (전체 기간) |

```sql
SELECT l.lead_id, l.email, l.company,
       COUNT(*) as past_views,
       MAX(e.event_timestamp) as last_activity
FROM leads l
JOIN engagement_events e ON l.lead_id = e.lead_id
JOIN contents c ON e.content_id = c.content_id
WHERE e.event_type = 'page_view'
  AND (/* 주제 키워드 조건 */)
GROUP BY l.lead_id
HAVING MAX(e.event_timestamp) < DATE_SUB(NOW(), INTERVAL 6 MONTH)
   AND COUNT(*) >= 3
ORDER BY past_views DESC;
```

### 이탈 위험 고객 관리

**목적**: 활동 감소 고객 선제 대응

| 항목 | 기준 |
|-----|------|
| 대상 | 기존 고객 (Won Deal 보유: `deals.is_won = 1`) |
| 조건 | 최근 3개월 활동 < 이전 3개월 활동의 50% |

> **참고**: lifecyclestage에 'Customer' 값이 없으므로 Won Deal 기준으로 고객 식별

```sql
-- 고객 식별 (Won Deal 기준)
SELECT DISTINCT dc.lead_id
FROM deal_contacts dc
JOIN deals d ON dc.deal_id = d.deal_id
WHERE d.is_won = 1
```

---

## 5. 콘텐츠 ROI 분석

콘텐츠가 실제 매출에 얼마나 기여했는지 분석합니다.

### 기여 로직 (Attribution)

> **중요**: 콘텐츠 조회 **이후**에 클로즈된 딜만 기여로 인정합니다.
> `deal.close_date >= content_view_timestamp`

| 시나리오 | 기여 인정 |
|---------|:--------:|
| 콘텐츠 조회 → 딜 클로즈 | ✅ 인정 |
| 딜 클로즈 → 콘텐츠 조회 | ❌ 제외 |

### 기간별 콘텐츠 매출 기여 분석

```sql
-- 특정 기간 콘텐츠의 매출 기여도 분석
WITH period_contents AS (
    SELECT content_id, title, publish_date
    FROM contents
    WHERE publish_date >= '2025-07-01'      -- 시작일
      AND publish_date < '2025-10-01'       -- 종료일
),
valid_contributions AS (
    -- 콘텐츠 조회 이후에 클로즈된 딜만 기여 인정
    SELECT DISTINCT
        e.content_id,
        e.lead_id,
        d.deal_id,
        d.amount,
        MIN(e.event_timestamp) as first_view,
        d.close_date
    FROM engagement_events e
    JOIN period_contents c ON e.content_id = c.content_id
    JOIN deal_contacts dc ON e.lead_id = dc.lead_id
    JOIN deals d ON dc.deal_id = d.deal_id
    WHERE e.event_type = 'page_view'
      AND d.is_won = 1
      AND d.close_date >= DATE(e.event_timestamp)  -- 핵심: 조회 이후 클로즈
    GROUP BY e.content_id, e.lead_id, d.deal_id, d.amount, d.close_date
)
SELECT
    c.content_id,
    c.title,
    c.publish_date,
    COUNT(DISTINCT vc.lead_id) as converted_viewers,
    COUNT(DISTINCT vc.deal_id) as deals,
    COALESCE(SUM(vc.amount), 0) as contributed_revenue
FROM period_contents c
LEFT JOIN valid_contributions vc ON c.content_id = vc.content_id
GROUP BY c.content_id, c.title, c.publish_date
HAVING deals > 0
ORDER BY contributed_revenue DESC;
```

### 콘텐츠 ROI 요약

```sql
-- 기간 내 콘텐츠 전체 ROI 요약
WITH period_contents AS (
    SELECT content_id FROM contents
    WHERE publish_date >= '2025-07-01' AND publish_date < '2025-10-01'
),
content_viewers AS (
    SELECT DISTINCT e.content_id, e.lead_id
    FROM engagement_events e
    JOIN period_contents c ON e.content_id = c.content_id
    WHERE e.event_type = 'page_view'
),
valid_deals AS (
    SELECT DISTINCT d.deal_id, d.amount
    FROM engagement_events e
    JOIN period_contents c ON e.content_id = c.content_id
    JOIN deal_contacts dc ON e.lead_id = dc.lead_id
    JOIN deals d ON dc.deal_id = d.deal_id
    WHERE e.event_type = 'page_view'
      AND d.is_won = 1
      AND d.close_date >= DATE(e.event_timestamp)
)
SELECT
    (SELECT COUNT(*) FROM period_contents) as total_contents,
    (SELECT COUNT(DISTINCT lead_id) FROM content_viewers) as total_viewers,
    COUNT(*) as attributed_deals,
    SUM(amount) as attributed_revenue
FROM valid_deals;
```

---

## 6. UTM 채널 분석

### 채널 그룹핑

| utm_medium | 채널 그룹 |
|-----------|---------|
| `cpc`, `ppc`, `paid` | Paid Search |
| `social`, `facebook`, `linkedin` | Social |
| `email`, `newsletter` | Email |
| `organic`, `(none)`, NULL | Organic |
| `referral` | Referral |

```sql
-- 채널별 전환율 분석
SELECT
    CASE
        WHEN utm_medium IN ('cpc', 'ppc', 'paid') THEN 'Paid Search'
        WHEN utm_medium IN ('social', 'facebook', 'linkedin', 'instagram') THEN 'Social'
        WHEN utm_medium IN ('email', 'newsletter') THEN 'Email'
        WHEN utm_medium IN ('referral') THEN 'Referral'
        ELSE 'Organic'
    END as channel_group,
    COUNT(DISTINCT e.lead_id) as leads,
    COUNT(DISTINCT d.deal_id) as deals,
    ROUND(COUNT(DISTINCT d.deal_id) / COUNT(DISTINCT e.lead_id) * 100, 2) as conversion_rate
FROM engagement_events e
LEFT JOIN deal_contacts dc ON e.lead_id = dc.contact_id
LEFT JOIN deals d ON dc.deal_id = d.deal_id
WHERE e.event_type = 'page_view'
GROUP BY channel_group;
```

---

## 7. 데이터 테이블 참조

| 테이블 | 주요 컬럼 | 용도 |
|-------|---------|------|
| `leads` | lead_id, email, job_title, jobtitle_seniority, company, lifecyclestage | 리드 정보 |
| `contents` | content_id, title, topic, funnel_stage, tags | 콘텐츠 메타데이터 |
| `engagement_events` | lead_id, event_type, content_id, event_timestamp, utm_* | 참여 이벤트 |
| `deals` | deal_id, dealname, amount, dealstage, pipeline | 딜 정보 |
| `deal_contacts` | deal_id, contact_id | 딜-리드 연결 |
