# 테스트 데이터 검증 체크리스트

**테스트 기업**: [테스트]이나리즈시 (company_id: 231208574664)
**테스트 담당자**: 정원태 (lead_id: 54646240786)
**테스트 Deal**: [테스트]이나리즈시_역량검사_12월 (deal_id: 234312438474)
**생성일**: 2025-12-07
**최종 업데이트**: 2025-12-07

---

## Sales Aggregate 컬럼 기준 데이터 검증

### 1. 기업정보 섹션

| No | 컬럼명 | 데이터 소스 | 채워짐 | 값 |
|----|--------|-------------|:------:|-----|
| 1 | No. | - | - | (순번) |
| 2 | 기업명 | HubSpot Company | [x] | [테스트]이나리즈시 |
| 3 | 기업규모 | HubSpot `company_size` | [x] | T0 |
| 4 | 구분 | HubSpot `segment` (업종) | [x] | IT |
| 5 | 제품사용 | HubSpot `company_products` | [x] | ats-obtained (공채ATS 보유) |
| 6 | 담당자 | HubSpot `hubspot_owner_id` | [x] | 378844947 |
| 7 | 재계약일자 | HubSpot Deal `close_date` | [x] | 2025-12-31 |
| 8 | 계약금액 | HubSpot Deal `amount` | [x] | 5,500,000원 |

### 2. 신뢰형성 섹션 (Awareness)

| No | 컬럼명 | 데이터 소스 | 채워짐 | 값 |
|----|--------|-------------|:------:|-----|
| 9 | 에이치닷 | 에이치닷 시스템 (미연동) | [ ] | - |
| 10 | 신뢰레벨 | 에이치닷 시스템 (미연동) | [ ] | - |
| 11 | 신뢰지수 | 에이치닷 시스템 (미연동) | [ ] | - |
| 12 | 변화량 | 에이치닷 시스템 (미연동) | [ ] | - |
| 13 | Rank | 계산값 (신뢰지수 기반) | [ ] | - |

### 3. 가치인식 섹션 (Consideration) - MBM/이벤트 참석

| No | 컬럼명 | 데이터 소스 | 채워짐 | 값 |
|----|--------|-------------|:------:|-----|
| 14-28 | 날짜별 이벤트 참석 (15개) | HubSpot Marketing Events Participation API | [x] | [테스트]유부초밥박람회 (ATTENDED) |

### 4. 도입결정 섹션 (Decision) - 업셀/크로스셀

| No | 컬럼명 | 데이터 소스 | 채워짐 | 값 |
|----|--------|-------------|:------:|-----|
| 29 | 고객반응 | HubSpot Deal `customer_response_rating` | [x] | jung (중) |
| 30 | (타겟) 목표일자 | HubSpot Deal `expected_implementation_date` | [x] | 2025-12-31 |
| 31 | (목표) 업크로스셀 추가매출 | HubSpot Deal `amount` | [x] | 5,500,000원 |
| 32 | 고객반응(상세) | HubSpot Meeting body | [x] | 서류전형 자동화 관심, 7500만원 품의 진행 |
| 33 | 관심기능 | HubSpot Deal `interested_features` | [ ] | (HubSpot 필드 미생성) |

### 5. 도입결정 섹션 (Decision) - 신규 Deal

| No | 컬럼명 | 데이터 소스 | 채워짐 | 값 |
|----|--------|-------------|:------:|-----|
| 34 | 고객반응 | HubSpot Deal `customer_response_rating` | [x] | jung (중) |
| 35 | 가능성 | HubSpot Deal `confirmation_of_sales_secured` | [x] | likely (가능성중간) |
| 36 | (타겟) 목표일자 | HubSpot Deal `expected_implementation_date` | [x] | 2025-12-31 |
| 37 | (목표) 매출 | HubSpot Deal `amount` | [x] | 5,500,000원 |
| 38 | 테스트 | HubSpot Deal Stage | [ ] | - |
| 39 | 견적서 | HubSpot Deal Stage | [ ] | - |
| 40 | 품의 | HubSpot Deal Stage | [ ] | - |
| 41 | 계약 | HubSpot Deal Stage | [ ] | - |
| 42 | 시뮬레이션 | 계산값 (매출 × 가능성) | [ ] | (계산 필요) |

**현재 Deal Stage**: Interest 1 (미팅 완료) - [SK] 신규마케팅팀 파이프라인

---

## 검증 요약

### 채워진 항목: 16/25 (64%)

| 섹션 | 채워진/전체 | 비율 |
|------|------------|------|
| 기업정보 | 7/7 | **100%** |
| 신뢰형성 (에이치닷) | 0/5 | 0% |
| 가치인식 (이벤트) | 1/1 | **100%** |
| 도입결정 (업셀) | 4/5 | **80%** |
| 도입결정 (신규) | 4/7 | 57% |

### 누락 원인

| 원인 | 항목 수 | 해결 방안 |
|------|---------|----------|
| 에이치닷 시스템 미연동 | 5 | API/DB 연동 협의 필요 |
| HubSpot 필드 미생성 | 1 | `interested_features` 필드 생성 대기 |
| Deal Stage 진행 필요 | 4 | 영업 진행에 따라 업데이트 |
| 계산값 | 1 | 로직 구현 필요 |

---

## 생성된 Engagement 기록

| 타입 | ID | 일시 | 내용 |
|------|-----|------|------|
| Call | 275378190059 | 2025-12-01 | 미팅 요청 통화 (차년도 구축 검토) |
| Meeting | 275430823660 | 2025-12-02 | 제품 소개 미팅 (서류자동화, 7500만원 품의) |

---

## 데이터 소스별 연동 상태

| 소스 | 연동 상태 | 비고 |
|------|:---------:|------|
| HubSpot Company | ✅ 완료 | ETL 구현됨 |
| HubSpot Deal | ✅ 완료 | ETL 구현됨 |
| HubSpot Contact | ✅ 완료 | ETL 구현됨 |
| HubSpot Marketing Events | ✅ 완료 | Participation API 연동 |
| HubSpot Calls | ✅ 완료 | Engagement 생성됨 |
| HubSpot Meetings | ✅ 완료 | Engagement 생성됨 |
| HubSpot Owners | ✅ 완료 | 담당자 매핑 |
| 에이치닷 시스템 | ❌ 미연동 | API/DB 연동 협의 필요 |

---

## Neo4j 그래프 구조

```
(Company:[테스트]이나리즈시)
    ├──[:HAS_DEAL]──>(Deal:[테스트]이나리즈시_역량검사_12월)
    │                    ↑
    │                    ├──[:RELATED_TO]──(Call:미팅요청통화)
    │                    └──[:RELATED_TO]──(Meeting:제품소개미팅)
    │
(Lead:정원태)
    ├──[:WORKS_AT]──>(Company)
    ├──[:HAS_DEAL]──>(Deal)
    ├──[:ATTENDED]──>(MarketingEvent:[테스트]유부초밥박람회)
    ├──[:HAD_CALL]──>(Call)
    └──[:HAD_MEETING]──>(Meeting)
```

---

## 검증 쿼리

### MariaDB
```sql
SELECT * FROM companies WHERE company_id = '231208574664';
SELECT * FROM leads WHERE company_id = '231208574664';
SELECT * FROM deals WHERE deal_id = '234312438474';
SELECT * FROM event_attendance WHERE lead_id = '54646240786';
```

### Neo4j
```cypher
-- 테스트 기업 전체 관계
MATCH (c:Company {company_id: '231208574664'})-[r]-(n)
RETURN c, r, n

-- Contact의 모든 활동
MATCH (l:Lead {lead_id: '54646240786'})-[r]-(n)
RETURN l, r, n
```
