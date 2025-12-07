# Data-Driven Marketing 프로젝트 WBS

## 프로젝트 개요

HubSpot 데이터를 기반으로 마케팅/영업 의사결정을 지원하는 데이터 파이프라인 및 분석 시스템

---

## Phase 1: 데이터 인프라 구축 ✅

### 1.1 데이터베이스 설계
- [x] MariaDB Docker 환경 구성
- [x] 스키마 설계 및 마이그레이션 체계

### 1.2 마스터 데이터 테이블
| 테이블 | 상태 | 설명 |
|--------|------|------|
| `leads` | ✅ 완료 | HubSpot Contact |
| `contents` | ✅ 완료 | CMS 콘텐츠 메타데이터 |
| `deals` | ✅ 완료 | 영업 기회 |
| `deal_contacts` | ✅ 완료 | Deal-Contact 연결 (N:M) |
| `hubspot_users` | ✅ 완료 | 영업담당자 (Owners) |
| `email_campaigns` | ✅ 완료 | 마케팅 이메일 캠페인 |
| `forms` | ✅ 완료 | 폼 메타데이터 |

### 1.3 이벤트 데이터 테이블
| 테이블 | 상태 | 설명 |
|--------|------|------|
| `engagement_events` | ✅ 완료 | 마케팅 이벤트 (page_view, form_submit, email_open/click) |
| `sales_calls` | ✅ 완료 | 영업 통화 기록 |
| `sales_meetings` | ✅ 완료 | 영업 미팅 기록 |
| `sales_notes` | ✅ 완료 | 영업 노트 |
| `sales_emails` | ✅ 완료 | 1:1 영업 이메일 |

---

## Phase 2: ETL 파이프라인 ✅

### 2.1 HubSpot API 클라이언트
| 모듈 | 상태 | 대상 |
|------|------|------|
| `hubspot_client.py` | ✅ | Contacts, Events |
| `hubspot_deals.py` | ✅ | Deals |
| `hubspot_owners.py` | ✅ | Owners/Users |
| `hubspot_engagements.py` | ✅ | Calls, Meetings, Notes, Emails |

### 2.2 동기화 스크립트
| 스크립트 | 상태 | 기능 |
|----------|------|------|
| `main.py` | ✅ | 마케팅 이벤트 동기화 |
| `deal_sync.py` | ✅ | Deals 동기화 |
| `hubspot_user_sync.py` | ✅ | Owners 동기화 |
| `sales_activities_sync.py` | ✅ | 영업활동 4종 동기화 |

### 2.3 Backfill 스크립트
| 스크립트 | 상태 | 대상 |
|----------|------|------|
| `backfill_email_campaigns.py` | ✅ | 이메일 캠페인 |
| `backfill_forms.py` | ✅ | 폼 메타데이터 |
| `backfill_hubspot_users.py` | ✅ | 누락된 Owners |
| `backfill_sales_activities.py` | ✅ | 영업활동 전체 히스토리 |

### 2.4 에러 처리
| 기능 | 상태 | 설명 |
|------|------|------|
| `error_logger.py` | ✅ | 실패 레코드 JSON 로깅 |
| `retry_failed_records.py` | ✅ | 실패 레코드 재처리 |

---

## Phase 3: 분석 기반 구축 🔄

### 3.1 마케팅 분석 프레임워크
| 항목 | 상태 | 파일 |
|------|------|------|
| Marketing Playbook | ✅ | `docs/marketing-playbook.md` |
| 분석 템플릿 | ✅ | `docs/analyses/_TEMPLATE.md` |

### 3.2 분석 케이스 (PoC)
| 분석 | 상태 | 파일 |
|------|------|------|
| AI 웨비나 타겟팅 | ✅ | `docs/analyses/2025-12-02-ai-webinar-targeting.md` |
| 이탈 위험 고객 | ✅ | `docs/analyses/2025-12-02-churn-risk-customers.md` |
| 콘텐츠 ROI Q3 | ✅ | `docs/analyses/2025-12-02-content-roi-q3.md` |

### 3.3 데이터 검증
- [x] Owner ID 커버리지 검증 (deals ↔ hubspot_users)
- [ ] Contact ID 커버리지 검증 (events ↔ leads)
- [ ] Content ID 커버리지 검증 (events ↔ contents)

---

## Phase 4: 영업 활동 분석 📋

### 4.1 담당자별 활동량 분석
- [ ] 담당자별 Call/Meeting/Email 통계 쿼리
- [ ] 기간별 활동 트렌드
- [ ] 담당자 간 비교 대시보드

### 4.2 Deal 전환 분석
- [ ] 성사 Deal의 활동 패턴 분석
- [ ] Deal Stage별 평균 활동 수
- [ ] 최적 접촉 빈도 도출

### 4.3 고객 여정 분석
- [ ] Contact별 전체 터치포인트 타임라인
- [ ] 마케팅 이벤트 → 영업 활동 → Deal 연결
- [ ] 기여도 (Attribution) 분석

---

## Phase 5: 알림/자동화 시스템 📋

### 5.1 변화 감지
- [ ] 이벤트 가중치 모델 설계
- [ ] 변화 점수 집계 쿼리
- [ ] 동적 기준 조정 로직

### 5.2 Nudge 알림
- [ ] 담당자별 고객 변화 알림
- [ ] 장기 미접촉 고객 리마인더
- [ ] 이메일 다이제스트 (Daily/Weekly)

### 5.3 입력 자동화
- [ ] 구글 캘린더 → 미팅 자동 생성
- [ ] 챗봇 인터페이스 (자연어 → 구조화)
- [ ] HubSpot 자동 업데이트 (MCP 패턴)

---

## Phase 6: 대시보드/리포팅 📋

### 6.1 운영 대시보드
- [ ] 실시간 파이프라인 현황
- [ ] ETL 상태 모니터링
- [ ] 데이터 품질 지표

### 6.2 마케팅 대시보드
- [ ] 콘텐츠 성과
- [ ] 캠페인 ROI
- [ ] 리드 소스 분석

### 6.3 영업 대시보드
- [ ] 담당자별 활동량
- [ ] 파이프라인 건강도
- [ ] 예측 지표

---

## 현재 진행 상태 요약

```
Phase 1: 데이터 인프라     ████████████ 100%
Phase 2: ETL 파이프라인    ████████████ 100%
Phase 3: 분석 기반         ████████░░░░  70%
Phase 4: 영업 활동 분석    ░░░░░░░░░░░░   0%
Phase 5: 알림/자동화       ░░░░░░░░░░░░   0%
Phase 6: 대시보드          ░░░░░░░░░░░░   0%
```

---

## 다음 우선순위

### 즉시 가능 (데이터 있음)
1. **담당자별 활동량 분석** - sales_* 테이블 기반
2. **Contact 터치포인트 타임라인** - engagement_events + sales_* 조합
3. **Deal 전환 패턴 분석** - deals + sales_* 연결

### 추가 작업 필요
1. **변화 감지 시스템** - 가중치 모델 설계 필요
2. **알림 시스템** - 알림 채널 결정 필요
3. **대시보드** - 도구 선택 필요 (Metabase, Superset, 커스텀)
