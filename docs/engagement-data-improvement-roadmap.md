# HubSpot Engagement 데이터 개선 로드맵

## 개요

Engagement 데이터 파이프라인의 향후 개선 과제를 정리한 문서입니다.

> **현재 구현된 기능은 [engagement-data-spec.md](./engagement-data-spec.md) 참조**

---

## 1. 현재 한계점

| 영역 | 현재 상태 | 한계 | 영향 |
|-----|----------|------|------|
| **세션** | 개념 없음 | 세션 ID 없음 | 방문당 페이지뷰, 이탈률 계산 불가 |
| **매출 연결** | 저장 안함 | Deal 데이터 없음 | 콘텐츠/캠페인 ROI 계산 불가 |

---

## 2. P2: 중기 과제

### 2.1 Deal/Pipeline 연동

**목적:** 콘텐츠/캠페인의 매출 기여도(ROI) 분석

**신규 테이블:**

```sql
CREATE TABLE deals (
    deal_id VARCHAR(50) PRIMARY KEY,
    deal_name VARCHAR(500),
    amount DECIMAL(15, 2),
    deal_stage VARCHAR(100),
    pipeline VARCHAR(100),
    close_date DATE,
    created_at DATETIME,
    last_updated DATETIME
);

CREATE TABLE deal_contacts (
    deal_id VARCHAR(50),
    lead_id VARCHAR(50),
    PRIMARY KEY (deal_id, lead_id),
    FOREIGN KEY (deal_id) REFERENCES deals(deal_id),
    FOREIGN KEY (lead_id) REFERENCES leads(lead_id)
);
```

**API:** HubSpot CRM Deals API + Associations API

**활용 시나리오:**
- 계약 성사 리드들이 가장 많이 본 콘텐츠 Top N
- 콘텐츠별 파이프라인 기여도 (영향받은 Deal 금액)
- 콘텐츠 → 계약 성사까지의 평균 기간

---

## 3. P3: 장기 과제

### 3.1 세션 기반 분석

**목적:** 방문당 페이지뷰, 이탈률, 전환율 계산

```sql
CREATE TABLE sessions (
    session_id VARCHAR(100) PRIMARY KEY,
    lead_id VARCHAR(50),
    session_start DATETIME,
    session_end DATETIME,
    page_views INT,
    first_page_content_id VARCHAR(100),
    last_page_content_id VARCHAR(100),
    FOREIGN KEY (lead_id) REFERENCES leads(lead_id)
);
```

---

## 4. Phase 5: 자동화

### 4.1 cron job 설정

- 일별 ETL 자동 실행
- content_sync, engagement_etl 스케줄링

### 4.2 모니터링

- ETL 실패 시 Slack 알림
- 데이터 품질 모니터링 대시보드

---

## 5. 시나리오별 개선 효과

| 시나리오 | 현재 | P2 적용 후 | P3 적용 후 |
|---------|------|-----------|-----------|
| 계약 성사 리드의 Top 콘텐츠 | ❌ 불가 | ✅ 가능 | ✅ 가능 |
| 콘텐츠 매출 기여도 분석 | ❌ 불가 | ✅ 가능 | ✅ 가능 |
| 콘텐츠 ROI 분석 | ❌ 불가 | ✅ 가능 | ✅ 가능 |
| 유입 채널별 성과 | ✅ 구현됨 | ✅ 가능 | ✅ 가능 |
| 방문당 페이지뷰 분석 | ❌ 불가 | ❌ 불가 | ✅ 가능 |

---

## 6. 선택적 작업

### 6.1 HubSpot Contact 전체 재수집

`lifecyclestage` 필드 채우기 (현재 채움률 약 10%)

```bash
python -m src.engagement_etl.backfill_contacts
```

> 60,000+ contacts 전체 재수집 필요 (약 10-15분 소요)

---

*문서 작성일: 2025-12-02*
*마지막 업데이트: 2025-12-02*
