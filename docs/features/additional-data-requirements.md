# 추가 데이터 확보 요구사항

**작성일**: 2025-12-07
**관련 문서**: [Sales Aggregate 매핑 분석](../analyses/2025-12-07-sales-aggregate-mapping.md)

---

## 개요

sales_aggregate.xlsx 시트의 완전한 데이터 통합을 위해 HubSpot 외 추가 데이터 소스 연동이 필요합니다.

---

## 1. 에이치닷 플랫폼 데이터

### 1.1 필요 데이터

| 필드 | 설명 | 데이터 타입 | 우선순위 |
|------|------|------------|---------|
| **에이치닷 사용여부** | 에이치닷 플랫폼 활성 사용 여부 | boolean | 높음 |
| **신뢰레벨 (P1/P2/P3)** | 에이치닷 참여도 기반 등급 | enum | 높음 |
| **신뢰지수** | 행동 기반 자동 계산 점수 (9-99) | integer | 높음 |
| **변화량** | 신뢰지수 주간/월간 변화 | string (▲8, ▼5 등) | 중간 |

### 1.2 신뢰레벨 정의

| 레벨 | 정의 |
|------|------|
| **P1** | 에이치닷 주 3회 이상 방문, 아티클 적극 조회, 뉴스레터 구독, MBM 2회+ 참석, 성공사례 인터뷰 등재 (콘텐츠 70%+ 소비) |
| **P2** | 에이치닷 월 3회 정도 방문, MBM 1회 참석 경험, 보통 수준 참여 |
| **P3** | 에이치닷 거의 미방문, 뉴스레터 미구독, MBM 미참석 |

### 1.3 연동 방안 (제안)

**옵션 A: API 연동**
- 에이치닷 시스템에서 REST API 제공
- 실시간 또는 일배치 동기화
- 필요 API: `GET /api/companies/{company_id}/engagement`

**옵션 B: 데이터베이스 직접 연동**
- 에이치닷 DB에서 직접 조회
- ETL 스케줄 (일 1회)
- 읽기 전용 접근 권한 필요

**옵션 C: 정기 파일 내보내기**
- 에이치닷에서 CSV/Excel 내보내기
- 수동 또는 자동화된 파일 전송
- 가장 단순하나 실시간성 낮음

### 1.4 예상 스키마

```sql
CREATE TABLE hdot_engagement (
    company_id VARCHAR(50) PRIMARY KEY,
    company_name VARCHAR(500),
    is_active_user BOOLEAN DEFAULT FALSE,
    trust_level ENUM('P1', 'P2', 'P3'),
    trust_score INT CHECK (trust_score BETWEEN 0 AND 100),
    trust_score_change VARCHAR(10),  -- ▲8, ▼5, -
    last_visit_date DATE,
    visit_count_weekly INT,
    newsletter_subscribed BOOLEAN,
    mbm_attendance_count INT,
    content_consumption_rate DECIMAL(5,2),
    synced_at DATETIME DEFAULT CURRENT_TIMESTAMP,
    INDEX idx_trust_level (trust_level),
    INDEX idx_trust_score (trust_score)
);
```

---

## 2. 이벤트/MBM 참석 데이터 ✅ 완료

> **상태**: HubSpot Marketing Events Participation API 연동 완료 (2025-12-07)

### 2.1 구현 완료 내용

**HubSpot Marketing Events Participation API** 연동으로 이벤트 참석 데이터 자동 수집 구현됨.

| 항목 | 내용 |
|------|------|
| **API 엔드포인트** | `GET /marketing/v3/marketing-events/participations/{marketingEventId}/breakdown` |
| **수집 데이터** | 등록자, 참석자, 불참자 상태 및 참석 시간/비율 |
| **현재 데이터** | 20개 이벤트, 1,782건 참석 기록 |
| **동기화 스크립트** | `src/engagement_etl/sync_event_participations.py` |

### 2.2 수집되는 데이터

| 필드 | 설명 | 데이터 타입 |
|------|------|------------|
| `participation_id` | HubSpot Participation ID | VARCHAR(50) |
| `lead_id` | Contact ID | VARCHAR(50) |
| `event_id` | Marketing Event ID | VARCHAR(50) |
| `event_name` | 이벤트명 | VARCHAR(500) |
| `attendance_status` | REGISTERED, ATTENDED, NO_SHOW, CANCELLED | ENUM |
| `event_date` | 이벤트 날짜 | DATE |
| `attended_at` | 참석 일시 | DATETIME |
| `attendance_duration_seconds` | 참석 시간 (초) | INT |
| `attendance_percentage` | 참석률 (%) | DECIMAL(5,2) |

### 2.3 현재 동기화 결과 (2025-12-07)

| 상태 | 건수 |
|------|------|
| REGISTERED | 876 |
| ATTENDED | 821 |
| NO_SHOW | 84 |
| **총계** | **1,782** |

주요 이벤트:
- 251029_H.Insight Day: 196건 (109 참석)
- 250613_사람경영포럼: 170건 (39 참석)
- 251128_H.Insight Day: 163건 (71 참석)

### 2.4 구현된 스키마

```sql
-- database/migrations/011_add_marketing_events.sql
CREATE TABLE event_attendance (
    id BIGINT AUTO_INCREMENT PRIMARY KEY,
    participation_id VARCHAR(50) COMMENT 'HubSpot Participation ID',
    lead_id VARCHAR(50) NOT NULL COMMENT 'Contact ID',
    event_id VARCHAR(50) COMMENT 'Marketing Event ID',
    event_name VARCHAR(500) COMMENT '이벤트명',
    attendance_status ENUM('REGISTERED', 'ATTENDED', 'NO_SHOW', 'CANCELLED'),
    event_date DATE COMMENT '이벤트 날짜',
    registered_at DATETIME COMMENT '등록 일시',
    attended_at DATETIME COMMENT '참석 일시',
    attendance_duration_seconds INT COMMENT '참석 시간 (초)',
    attendance_percentage DECIMAL(5,2) COMMENT '참석률 (%)',
    source ENUM('hubspot_event', 'hubspot_contact', 'sheet', 'hubspot_participation_api'),
    synced_at DATETIME DEFAULT CURRENT_TIMESTAMP,
    UNIQUE KEY uk_participation (participation_id),
    UNIQUE KEY uk_lead_event_status (lead_id, event_id, attendance_status),
    INDEX idx_lead_id (lead_id),
    INDEX idx_event_id (event_id),
    INDEX idx_event_date (event_date)
);
```

### 2.5 남은 작업

- [ ] Company와 Contact 매핑을 통한 기업별 MBM 참석 현황 집계
- [ ] 시트의 수동 기록된 과거 참석 데이터 마이그레이션 (선택적)

---

## 3. 영업팀 주관 평가 데이터 (부분 완료)

> **상태**: HubSpot Deal 커스텀 필드 이관 진행 (2025-12-07)

### 3.1 필드별 상태

| 필드 | HubSpot 이관 | 설명 |
|------|:-----------:|------|
| **고객반응 (상/중/하)** | ✅ 추가 예정 | `customer_response_rating` (Dropdown) |
| **관심기능** | ✅ 추가 예정 | `interested_features` (Textarea) |
| **고객반응 상세** | ➖ | Meeting/Note body에 기록 |
| **업셀 목표** | ✅ 기존 | `hs_forecast_amount` 활용 |
| **목표일자** | ✅ 기존 | `expected_implementation_date` 활용 |
| **가능성** | ✅ 기존 | `confirmation_of_sales_secured` 활용 |
| **시뮬레이션** | ➖ | 연산값 (매출 × 가능성), 필드 불필요 |

### 3.2 HubSpot Deal 추가 필드

HubSpot Admin에서 Deal에 아래 2개 필드 생성 필요:

| 필드명 (Internal) | 레이블 | Field Type | 옵션값 |
|------------------|--------|------------|--------|
| `customer_response_rating` | 고객반응 | Dropdown (enumeration) | 상, 중, 하 |
| `interested_features` | 관심기능 | Multi-line text (textarea) | - |

### 3.3 ETL 구현 상태

- [x] 마이그레이션 작성 (`013_add_deal_sales_fields.sql`)
- [x] hubspot_deals.py 필드 추가
- [x] db_loader.py upsert 메서드 수정
- [ ] **HubSpot Admin에서 필드 생성 (수동 작업 필요)**

### 3.4 기존 HubSpot 필드 활용

시트의 다른 필드들은 이미 HubSpot에 존재하여 별도 추가 불필요:

| 시트 필드 | HubSpot 필드 | 비고 |
|----------|-------------|------|
| 가능성 | `confirmation_of_sales_secured` | 확정/확보/중간/낮음/미정 |
| 목표일자 | `expected_implementation_date` | 도입예정시기 |
| 업셀 목표 | `hs_forecast_amount` | 예측 금액 |
| 고객회신상태 | `customer_response_status_for_quote` | 견적서 회신 상태 |

### 3.5 남은 작업

- [ ] HubSpot Admin에서 Deal 커스텀 필드 2개 생성
- [ ] 영업팀에 HubSpot 입력 가이드 전달
- [ ] 데이터 동기화 테스트

---

## 4. 우선순위 및 권장 로드맵

### Phase 1: HubSpot 커스텀 필드 확장 ✅ 완료
- Companies: 14개 추가 필드 (21,855건 동기화)
- Deals: 14개 추가 필드 동기화

### Phase 2: 이벤트 참석 데이터 ✅ 완료
- HubSpot Marketing Events Participation API 연동
- 20개 이벤트, 1,782건 참석 기록 동기화
- 실시간 REGISTERED/ATTENDED/NO_SHOW 상태 수집

### Phase 3: 에이치닷 연동 논의 (미정)
- 에이치닷 팀과 API/DB 연동 가능성 협의
- 신뢰지수, 신뢰레벨 데이터 확보 방안 결정

### Phase 4: 영업팀 주관 평가 데이터 ⏳ 진행중
- HubSpot Deal 커스텀 필드 2개 추가 예정 (고객반응, 관심기능)
- ETL 코드 준비 완료, HubSpot 필드 생성 대기

---

## 5. 담당자 액션 아이템

| 액션 | 담당자 | 상태 |
|------|--------|------|
| ~~HubSpot Companies/Deals 추가 필드 ETL 확장~~ | 개발팀 | ✅ 완료 |
| ~~MBM 실제 참석자 데이터 확보 방법~~ | 개발팀 | ✅ 완료 (Participation API) |
| ~~영업팀 주관 평가 필드 ETL 준비~~ | 개발팀 | ✅ 완료 (고객반응, 관심기능) |
| **HubSpot Deal 커스텀 필드 생성** | HubSpot 관리자 | ⏳ 대기 |
| 에이치닷 API 존재 여부 확인 | 에이치닷 개발팀 | 대기 |
| 신뢰지수 계산 로직 문서화 | 에이치닷 팀 | 대기 |
| Company-Contact 매핑 기반 기업별 MBM 참석 집계 | 개발팀 | 예정 |
