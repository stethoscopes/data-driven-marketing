# Leads (Contact) 데이터

HubSpot Contact 정보를 동기화하고 직급(Seniority) 및 Lifecycle Stage를 분류합니다.

## 스키마

```sql
CREATE TABLE leads (
    lead_id VARCHAR(50) PRIMARY KEY COMMENT 'HubSpot Contact ID',
    email VARCHAR(255) UNIQUE NOT NULL COMMENT '이메일 주소',
    firstname VARCHAR(100) COMMENT '이름',
    lastname VARCHAR(100) COMMENT '성',
    company VARCHAR(255) COMMENT '회사명',
    company_id VARCHAR(50) COMMENT 'HubSpot Company ID (연결된 회사)',
    job_title VARCHAR(100) COMMENT '직함 (원본)',
    jobtitle_seniority VARCHAR(50) COMMENT '직급 레벨 (C-Level/VP/Director/Manager/Staff/Unknown)',
    lifecyclestage VARCHAR(50) COMMENT '라이프사이클 단계 (LEAD/MQL/SQL/Opportunity)',
    hubspot_created_at DATETIME COMMENT 'HubSpot 생성일시',
    created_at DATETIME DEFAULT CURRENT_TIMESTAMP COMMENT 'DB 생성일시',
    last_updated DATETIME DEFAULT CURRENT_TIMESTAMP ON UPDATE CURRENT_TIMESTAMP COMMENT 'DB 수정일시',
    INDEX idx_leads_seniority (jobtitle_seniority),
    INDEX idx_leads_lifecycle (lifecyclestage)
) COMMENT='HubSpot Contact 정보';
```

## Seniority 분류

**구현 파일:** `src/engagement_etl/seniority_classifier.py`

| Seniority | 영문 패턴 | 한글 패턴 |
|-----------|----------|----------|
| **C-Level** | CEO, COO, CFO, CTO, CMO, CHRO, CIO, Chief | 대표이사, 대표, 사장, 회장 |
| **VP** | VP, Vice President | 부사장, 전무, 상무, 상무이사 |
| **Director** | Director, Head of | 이사, 본부장, 센터장, 실장, 소장 |
| **Manager** | Manager, Head, Lead, Leader, Supervisor, PM | 부장, 차장, 과장, 팀장, 매니저, 리더, 수석, 책임, 선임 |
| **Staff** | Specialist, Analyst, Associate, Coordinator, Assistant, Intern | 대리, 주임, 사원, 담당자, 연구원, 인턴 |
| **Unknown** | - | 미분류 |

**분포 (29,867건 기준):**

| Seniority | Count | 비율 |
|-----------|-------|------|
| Manager | 15,237 | 51% |
| Staff | 8,490 | 28% |
| Unknown | 2,236 | 7.5% |
| Director | 1,932 | 6.5% |
| C-Level | 1,322 | 4.4% |
| VP | 650 | 2.2% |

## Lifecycle Stage 매핑

**구현 파일:** `src/engagement_etl/lifecycle_mapper.py`

> **주의**: HubSpot 계정의 커스텀 설정으로 인해 internal value와 UI 라벨이 다릅니다.
> 특히 `customer` internal value가 "SQL"로 표시됩니다.

| HubSpot Internal | HubSpot UI 라벨 | DB 저장값 |
|-----------------|----------------|----------|
| other | 신규채용LCS_분류 전 | Unclassified |
| 1643490002 | LEAD | LEAD |
| 1872024283 | MQL (Marketing Qualified Lead) | MQL |
| **customer** | **SQL (Sales Qualified Lead)** | **SQL** |
| 1871746778 | Opportunity | Opportunity |

**고객(Customer) 식별:**
- lifecyclestage에 'Customer' 값이 없음
- Won Deal (`deals.is_won = 1`) 보유 여부로 고객 판별

**매핑 확인 방법:**
```bash
# HubSpot API로 현재 설정 확인
GET /crm/v3/properties/contacts/lifecyclestage
```

## 사용법

```bash
# HubSpot에서 모든 contact 동기화
python -m src.engagement_etl.backfill_contacts --dry-run
python -m src.engagement_etl.backfill_contacts

# 분류기 테스트
python -m src.engagement_etl.seniority_classifier
python -m src.engagement_etl.lifecycle_mapper
```
