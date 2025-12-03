# HubSpot 리드 참여 로그 수집 파이프라인 구현 문서

## 1. 비즈니스 목적 및 배경

### 목표
H.CONTENTS 사이트에서 발생하는 모든 리드의 콘텐츠 소비 이력을 체계적으로 수집하고 분석하여 데이터 기반 마케팅 의사결정 지원

### 추적 대상 상호작용
- 콘텐츠 페이지 방문
- Form 제출
- Email 클릭
- Email 오픈

### 활용 목적
- SQL 기반 분석 (고객별 콘텐츠 소비 Top N, 콘텐츠별 고유 리드 수)
- 비지도 학습 기반 군집화 (규모, 직책 등 특성 기반)
- 채용/성과 고객별 관심 콘텐츠 도출

---

## 2. 기술적 접근 방법

### 아키텍처: 하이브리드 방식 (HubSpot + 외부 DW)

```mermaid
flowchart TD
    A[H.CONTENTS 웹사이트<br/>HubSpot CMS + 네이티브 추적] -->|실시간 추적| B[HubSpot CRM]

    B -->|일별 ETL<br/>Python| C[MariaDB Data Warehouse]

    C --> D[분석 레이어<br/>Phase 2]

    subgraph HubSpot["HubSpot CRM"]
        B1[네이티브 이벤트 4종<br/>페이지뷰, 폼, 이메일 클릭/오픈]
        B2[Contact 자동 생성<br/>속성 업데이트]
        B3[Workflows 4개<br/>last_event_date 자동 갱신]
    end

    subgraph MariaDB["MariaDB DW (기존 인프라 활용)"]
        C1[leads 테이블]
        C2[contents 테이블]
        C3[engagement_events 테이블]
        C4[SQL 분석 쿼리 실행]
        C5[ML 모델 학습용 데이터]
    end

    subgraph Analytics["분석 레이어 - Phase 2"]
        D1[Streamlit 대시보드 /<br/>Tableau]
        D2[K-Means 클러스터링]
        D3[콘텐츠 추천 시스템]
    end

    style A fill:#e1f5ff
    style B fill:#fff4e1
    style C fill:#e8f5e9
    style D fill:#f3e5f5
```

### 증분 처리 상세 플로우 (Custom Property 기반)

```mermaid
sequenceDiagram
    participant Web as H.CONTENTS 웹사이트
    participant HS as HubSpot CRM
    participant WF as HubSpot Workflow
    participant ETL as Python ETL<br/>(일 1회, 오전 2시)
    participant DB as MariaDB DW

    Note over Web,DB: 실시간 이벤트 수집 (Native Event-driven)

    Web->>HS: 1. 네이티브 이벤트 발생<br/>(Page visited, Form submission,<br/>Email open/click)
    HS->>HS: 2. Event 저장 (occurredAt)
    HS->>WF: 3. Workflow Trigger<br/>(네이티브 이벤트 감지)
    WF->>HS: 4. Contact Property 갱신<br/>(last_event_date = Today)

    Note over ETL,DB: 일별 배치 동기화 (Scheduled ETL)

    ETL->>HS: 5. Contacts Search API 호출<br/>(last_event_date = 전날)
    HS-->>ETL: 6. 활동한 Contact 목록<br/>(100-1,000개)

    loop 각 Contact마다
        ETL->>HS: 7. Events API 호출<br/>(objectId = contact_id)
        HS-->>ETL: 8. Contact의 모든 이벤트
        ETL->>ETL: 9. occurredAt 기준<br/>전날 이벤트 필터링
    end

    ETL->>DB: 10. 기존 데이터 삭제<br/>(해당 날짜)
    ETL->>DB: 11. Leads 테이블 Upsert
    ETL->>DB: 12. Events 테이블 Insert
    ETL->>DB: 13. 집계 테이블 갱신

    Note over Web,DB: 핵심: Workflow가 last_event_date를 갱신하여<br/>이메일 발송 등의 자동화와 구분
```

### 핵심 설계 원칙
- **HubSpot**: 실시간 데이터 수집 + 마케팅 자동화
- **Custom Property (`last_event_date`)**: 실제 활동한 Contact만 정확하게 식별
- **MariaDB DW**: SQL 분석 + ML 데이터 저장소 (기존 인프라 활용)
- **Python ETL**: 일 1회 배치 동기화 (비용 효율적, 복잡도 관리)
- **Phase 2 접근**: MVP는 데이터 수집 + 기본 SQL 분석, ML은 데이터 충분히 쌓인 후 구현

---

## 3. HubSpot 네이티브 이벤트 활용 (Custom Event 불필요)

> **핵심 발견**: HubSpot Workflow는 네이티브 이벤트 트리거를 지원하므로 Custom Behavioral Event 없이 모든 상호작용 추적 가능

### 네이티브 이벤트 트리거 (Workflow 사용 가능)

| 상호작용 유형 | HubSpot 네이티브 트리거 | 데이터 소스 (ETL) |
|-------------|----------------------|------------------|
| Page Visit | `Page visited` | Web Analytics API |
| Form Submission | `Form submission` | Form Submissions API |
| Email Open | `Opened email` | Email Events API |
| Email Click | `Clicked link in email` | Email Events API |

### 장점
- ✅ **Custom Behavioral Event 불필요** - 개발 복잡도 대폭 감소
- ✅ **Marketing Hub Professional 이상에서 사용 가능** - Enterprise 필수 아님
- ✅ **JavaScript 추적 코드 불필요** - HubSpot CMS 자체 추적 활용
- ✅ **HubSpot 기본 추적 데이터 활용** - 더 정확하고 완전한 데이터

### 데이터 조회 API (ETL에서 사용)
```
- Page Visit: GET /events/v3/events (Web Analytics)
- Form Submission: GET /form-integrations/v1/submissions/forms/{formGuid}
- Email Open/Click: GET /email/public/v1/events
```

---

## 4. 데이터 모델

### MariaDB 스키마

```sql
-- 리드 마스터 테이블
CREATE TABLE leads (
    lead_id VARCHAR(50) PRIMARY KEY,  -- HubSpot Contact ID
    email VARCHAR(255) UNIQUE NOT NULL,
    company VARCHAR(255),
    job_title VARCHAR(100),
    company_size VARCHAR(50),
    industry VARCHAR(100),
    created_at DATETIME,
    last_updated DATETIME,
    INDEX idx_email (email)
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4;

-- 콘텐츠 메타데이터 테이블
CREATE TABLE contents (
    content_id VARCHAR(100) PRIMARY KEY,
    title VARCHAR(500),
    category VARCHAR(100),
    url TEXT,
    publish_date DATE,
    author VARCHAR(100),
    INDEX idx_category (category)
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4;

-- 참여 이벤트 로그 테이블
CREATE TABLE engagement_events (
    event_id BIGINT AUTO_INCREMENT PRIMARY KEY,
    lead_id VARCHAR(50),
    event_type VARCHAR(50),  -- page_view, form_submit, email_click, email_open
    event_timestamp DATETIME NOT NULL,
    content_id VARCHAR(100),
    properties JSON,  -- 이벤트별 추가 속성
    INDEX idx_lead_time (lead_id, event_timestamp),
    INDEX idx_content_time (content_id, event_timestamp),
    INDEX idx_event_type (event_type),
    INDEX idx_event_date (event_timestamp),
    FOREIGN KEY (lead_id) REFERENCES leads(lead_id),
    FOREIGN KEY (content_id) REFERENCES contents(content_id)
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4;

-- 집계용 테이블 (ETL에서 TRUNCATE + INSERT로 갱신)
CREATE TABLE lead_content_summary (
    lead_id VARCHAR(50),
    content_id VARCHAR(100),
    total_interactions INT,
    page_views INT,
    form_submits INT,
    email_clicks INT,
    email_opens INT,
    last_interaction DATETIME,
    PRIMARY KEY (lead_id, content_id),
    INDEX idx_summary_lead (lead_id),
    INDEX idx_summary_content (content_id)
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4;
```

> **참고**: MariaDB는 Materialized View를 지원하지 않으므로 일반 테이블로 대체. ETL 완료 시 `TRUNCATE` + `INSERT ... SELECT`로 갱신.

### ERD (Entity Relationship Diagram)

```mermaid
erDiagram
    leads {
        varchar lead_id PK "HubSpot Contact ID"
        varchar email UK "이메일 주소"
        varchar firstname "이름"
        varchar lastname "성"
        varchar company "회사명"
        varchar job_title "직책"
        varchar company_size "회사 규모"
        varchar industry "산업군"
        datetime hubspot_created_at "HubSpot 생성일"
        datetime created_at "DW 적재일"
        datetime last_updated "DW 갱신일"
    }

    contents {
        varchar content_id PK "URL path 기반 ID"
        varchar title "콘텐츠 제목"
        varchar category "카테고리"
        varchar content_type "유형 (blog, page, landing)"
        text url "전체 URL"
        date publish_date "발행일"
        varchar author "작성자"
        datetime created_at
        datetime last_updated
    }

    engagement_events {
        bigint event_id PK "Auto increment"
        varchar lead_id FK "HubSpot Contact ID"
        varchar event_type "page_view, form_submit, email_click, email_open"
        datetime event_timestamp "이벤트 발생 시각"
        varchar content_id FK "관련 콘텐츠 ID"
        json properties "이벤트별 추가 속성"
        varchar hubspot_event_id "HubSpot 원본 ID"
        datetime created_at "DW 적재 시각"
    }

    email_campaigns {
        bigint email_campaign_id PK "HubSpot Campaign ID"
        bigint content_id "Marketing Email Content ID"
        varchar name "캠페인 이름"
        varchar subject "이메일 제목"
        varchar campaign_name "마케팅 캠페인명"
        varchar email_type "BATCH_EMAIL, AUTOMATED_EMAIL"
        varchar webversion_url "웹 버전 URL"
        mediumtext html_body "이메일 본문 HTML"
        json counters "발송/오픈/클릭 통계"
        timestamp created_at
        timestamp updated_at
    }

    forms {
        varchar form_id PK "HubSpot Form GUID"
        varchar name "Form 이름"
        varchar form_type "hubspot, flow 등"
        datetime created_at_hubspot "HubSpot 생성일"
        datetime updated_at_hubspot "HubSpot 수정일"
        boolean archived "삭제 여부"
        json field_groups "Form 필드 그룹"
        timestamp created_at
        timestamp updated_at
    }

    etl_logs {
        bigint log_id PK
        varchar job_name "ETL 작업 이름"
        date run_date "ETL 대상 날짜"
        datetime start_time "시작 시각"
        datetime end_time "종료 시각"
        enum status "RUNNING, SUCCESS, FAILED"
        int records_processed "처리 레코드 수"
        text error_message "오류 메시지"
        datetime created_at
    }

    leads ||--o{ engagement_events : "has"
    contents ||--o{ engagement_events : "referenced by"
    forms ||--o{ engagement_events : "form_submit references (via properties.hs_form_id)"
    email_campaigns ||--o{ engagement_events : "email events reference (via properties.email_campaign_id)"
```

#### 테이블 관계 설명

| 관계 | 설명 |
|------|------|
| `leads` → `engagement_events` | 1:N, Contact의 모든 이벤트 |
| `contents` → `engagement_events` | 1:N, 콘텐츠별 이벤트 |
| `forms` → `engagement_events` | 1:N, `properties.hs_form_id`로 연결 |
| `email_campaigns` → `engagement_events` | 1:N, `properties.email_campaign_id`로 연결 |

---

## 5. 구현 단계별 계획

### Phase 1: HubSpot 기본 설정
**목표**: HubSpot 환경 구성 및 추적 기반 마련

**작업 항목**:
- [ ] HubSpot Marketing Hub Professional 이상 라이선스 확인
- [ ] HubSpot 추적 코드를 H.CONTENTS 사이트에 설치 (HubSpot CMS인 경우 기본 설치됨)
- [ ] Custom Contact Property 생성: `last_event_date` (Date picker)
- [ ] Contact 속성 정의 (회사명, 직책, 회사 규모, 산업군 등)
- [ ] Form 생성 및 Contact 자동 생성 설정
- [ ] 이메일 오픈/클릭 추적 활성화 확인

**산출물**:
- HubSpot 추적 코드 설치 완료
- `last_event_date` Custom Property 생성 완료
- Contact 속성 정의서
- 테스트 Contact 생성 확인

---

### Phase 2: Workflow 설정 (네이티브 이벤트 트리거)
**목표**: 4가지 상호작용 발생 시 `last_event_date` 자동 갱신

**작업 항목**:
- [ ] 4개 Workflow 생성 (Automation > Workflows > Contact-based)
  - Page visited → last_event_date 갱신
  - Form submission → last_event_date 갱신
  - Opened email → last_event_date 갱신
  - Clicked link in email → last_event_date 갱신
- [ ] 각 Workflow에 Re-enrollment 허용 설정
- [ ] 테스트 Contact로 각 이벤트 발생 후 Property 갱신 확인

**Workflow 설정 예시**:
```
Name: [ETL] Update last_event_date - Page View
Trigger Type: Event enrollment trigger
Event: "Page visited" (Any page 또는 특정 URL 패턴)
Action: Set contact property "last_event_date" = Today's date
Re-enrollment: Allow
```

**산출물**:
- 4개 Workflow 생성 및 활성화 완료
- 테스트 이벤트로 동작 검증 완료

> **참고**: Custom Behavioral Event 불필요 - 네이티브 이벤트 트리거만 사용

---

### Phase 3: MariaDB DW 구축
**목표**: 분석용 데이터베이스 환경 구축 (기존 인프라 활용)

**작업 항목**:
- [ ] 로컬 개발 환경 구성 (`docker-compose.yml`)
- [ ] 데이터베이스 스키마 생성 (`/database/schema.sql`)
- [ ] 운영 MariaDB에 스키마 배포
- [ ] ETL 전용 사용자 생성 및 권한 설정

**구현 파일**:
- `/docker-compose.yml` - 로컬 MariaDB 환경
- `/database/schema.sql` - MariaDB 스키마 정의
- `/database/init.sql` - Docker 초기화 스크립트

**로컬 개발 환경**:
```bash
# 시작
docker-compose up -d

# 접속
mysql -h localhost -P 3306 -u etl_user -p engagement_dw

# 종료
docker-compose down
```

**산출물**:
- Docker 기반 로컬 MariaDB 환경
- 스키마 생성 스크립트
- 운영 환경 배포 완료

---

### Phase 4: Python ETL 파이프라인 개발
**목표**: HubSpot에서 MariaDB로 일별 데이터 동기화

**작업 항목**:
- [ ] Python 프로젝트 초기화 (requirements.txt, venv)
- [ ] HubSpot API 클라이언트 구현
  - Analytics Events API를 통한 이벤트 데이터 추출 (occurredAt 기준)
  - Contacts API를 통한 리드 정보 추출
- [ ] MariaDB 데이터 적재 로직 구현
- [ ] 증분 처리 로직 구현
- [ ] 에러 핸들링 및 로깅
- [ ] 로컬 테스트

**구현 파일**:
- `/src/etl/main.py` - ETL 오케스트레이션 메인 스크립트
- `/src/etl/hubspot_client.py` - HubSpot API 클라이언트
- `/src/etl/db_loader.py` - MariaDB 데이터 적재
- `/requirements.txt` - Python 의존성 관리

**증분 처리 전략**:

**HubSpot API 제약사항:**
- Events API(`GET /events/v3/events`)는 날짜 범위 필터링 미지원
- `occurredAt` 기준 쿼리 파라미터 없음
- Contact ID 또는 Event Type으로만 조회 가능
- `lastmodifieddate`는 워크플로우/이메일 발송으로도 갱신됨 (예: 단체 이메일 발송 시 15k Contact 동시 갱신)

**해결 방안: Custom Property + Workflow 기반 증분 조회**

### 핵심 아이디어
네이티브 이벤트 발생 시 HubSpot Workflow를 통해 Contact의 전용 property(`last_event_date`)를 갱신하여, 실제 활동이 있었던 Contact만 정확하게 식별합니다.

### 구현 단계

**1. HubSpot 설정**

a) **Custom Contact Property 생성**
   - Property 이름: `last_event_date`
   - Type: Date picker
   - 용도: 마지막 이벤트 발생 날짜 저장

b) **Workflow 생성 (4개 - 네이티브 이벤트 트리거)**
   ```
   Workflow 1: 페이지 방문 감지
   - Trigger: Native Event "Page visited"
   - Action: Set Contact property "last_event_date" = Today's date

   Workflow 2: Form 제출 감지
   - Trigger: Native Event "Form submission"
   - Action: Set Contact property "last_event_date" = Today's date

   Workflow 3: Email 오픈 감지
   - Trigger: Native Event "Opened email"
   - Action: Set Contact property "last_event_date" = Today's date

   Workflow 4: Email 클릭 감지
   - Trigger: Native Event "Clicked link in email"
   - Action: Set Contact property "last_event_date" = Today's date
   ```

   > **참고**: Custom Behavioral Event 불필요 - 모든 트리거가 HubSpot 네이티브 이벤트

**2. ETL 증분 조회 로직**

a) **전날 활동한 Contacts 식별**
   - Contacts Search API 사용
   - `last_event_date` = 전날 날짜인 Contact만 조회
   - 이메일 발송 등의 자동화는 `last_event_date`를 갱신하지 않으므로 필터링됨
   - 평균 100-1,000개의 Contact만 처리 (효율적)

b) **각 Contact의 이벤트 조회**
   - 식별된 Contact ID 목록에 대해 `/events/v3/events?objectType=contact&objectId={id}` 호출
   - 각 Contact의 모든 이벤트 조회 후, Python에서 `occurredAt` 기준 전날 필터링
   - 병렬 처리로 성능 최적화

c) **신규 Contact 처리**
   - `createdate` 기준으로 전날 생성된 Contact 추가 조회
   - 이벤트 없는 신규 가입자도 누락 방지

**3. 장점**
- ✅ 실제 활동한 Contact만 정확하게 식별 (15k → 100-1k로 대폭 감소)
- ✅ 이메일 발송 등 자동화에 의한 오염 방지
- ✅ HubSpot 네이티브 기능(Workflow)만 사용, 추가 인프라 불필요
- ✅ 증분 처리 정확도 향상

**ETL 실패 시 재처리 전략**:
- 해당 날짜의 MariaDB 데이터 삭제 후 전체 재실행
- `DELETE FROM engagement_events WHERE DATE(event_timestamp) = '{target_date}'`
- `DELETE FROM leads WHERE lead_id IN (해당 날짜 처리된 ID)`
- 중복 방지를 위한 Clean Slate 접근

**예시 코드**:
```python
# main.py
import os
from datetime import datetime, timedelta
from hubspot_client import HubSpotClient
from db_loader import DBLoader

def run_daily_etl(target_date=None):
    """
    일별 ETL 실행
    Args:
        target_date: 처리할 날짜 (YYYY-MM-DD). None이면 어제 날짜
    """
    if target_date is None:
        target_date = (datetime.now() - timedelta(days=1)).strftime('%Y-%m-%d')

    print(f"ETL 시작: {target_date}")

    # HubSpot에서 데이터 추출
    hs_client = HubSpotClient(api_key=os.getenv('HUBSPOT_API_KEY'))

    # 1. 전날 생성/수정된 Contact 조회 (Contacts Search API)
    modified_contacts = hs_client.search_contacts_by_date(target_date)
    print(f"수정된 Contact: {len(modified_contacts)}개")

    # 2. 각 Contact의 이벤트 조회
    all_events = []
    for contact in modified_contacts:
        contact_id = contact['id']
        # Events API: GET /events/v3/events?objectType=contact&objectId={id}
        events = hs_client.get_events_for_contact(contact_id)

        # Python에서 occurredAt 기준 전날 이벤트 필터링
        target_events = [
            e for e in events
            if e.get('occurredAt', '').startswith(target_date)
        ]
        all_events.extend(target_events)

    print(f"추출된 이벤트: {len(all_events)}개")

    # MariaDB에 적재
    db = DBLoader(connection_string=os.getenv('DB_CONN_STRING'))

    try:
        # 3. 기존 데이터 삭제 (재실행 대비)
        db.delete_events_by_date(target_date)

        # 4. 데이터 적재
        db.upsert_leads(modified_contacts)
        db.insert_events(all_events)
        db.refresh_materialized_view('lead_content_engagement_summary')

        print(f"ETL 완료: {len(all_events)}개 이벤트, {len(modified_contacts)}개 리드 처리")

    except Exception as e:
        print(f"ETL 실패: {e}")
        # 실패 시 해당 날짜 데이터 롤백
        db.delete_events_by_date(target_date)
        raise

if __name__ == '__main__':
    run_daily_etl()
```

**hubspot_client.py 주요 메서드**:
```python
# hubspot_client.py
import requests
from datetime import datetime, timedelta

class HubSpotClient:
    def __init__(self, api_key):
        self.api_key = api_key
        self.base_url = "https://api.hubapi.com"
        self.headers = {"Authorization": f"Bearer {api_key}"}

    def search_contacts_by_date(self, target_date):
        """
        Contacts Search API로 특정 날짜에 활동한 Contact 조회
        last_event_date property 사용 (Workflow로 갱신됨)
        """
        url = f"{self.base_url}/crm/v3/objects/contacts/search"

        # target_date를 "YYYY-MM-DD" 형식의 문자열로 변환
        # HubSpot Date property는 midnight UTC 기준

        payload = {
            "filterGroups": [{
                "filters": [
                    {
                        "propertyName": "last_event_date",
                        "operator": "EQ",
                        "value": target_date  # "2025-11-27" 형식
                    }
                ]
            }],
            "properties": [
                "email", "firstname", "lastname", "company",
                "jobtitle", "last_event_date"
            ],
            "limit": 100
        }

        all_contacts = []
        after = None

        while True:
            if after:
                payload['after'] = after

            response = requests.post(url, headers=self.headers, json=payload)
            data = response.json()

            all_contacts.extend(data.get('results', []))

            paging = data.get('paging', {})
            if 'next' not in paging:
                break
            after = paging['next']['after']

        return all_contacts

    def get_events_for_contact(self, contact_id):
        """
        특정 Contact의 모든 Custom Behavioral Events 조회
        """
        url = f"{self.base_url}/events/v3/events"
        params = {
            "objectType": "contact",
            "objectId": contact_id
        }

        response = requests.get(url, headers=self.headers, params=params)
        data = response.json()

        return data.get('results', [])
```

**산출물**:
- 동작하는 ETL 파이프라인
- 테스트 데이터로 검증 완료
- ETL 실행 로그

---

### Phase 5: 스케줄링 및 자동화
**목표**: ETL을 매일 자동 실행

**작업 항목**:
- [ ] cron job 설정 (간단한 경우) 또는 Apache Airflow DAG 작성
- [ ] 실패 시 알림 설정 (Slack, 이메일)
- [ ] ETL 실행 모니터링 대시보드 (선택)
- [ ] 운영 환경 배포 (AWS Lambda + EventBridge 또는 EC2)

**Airflow DAG 예시**:
```python
# /airflow/dags/hubspot_daily_etl.py
from airflow import DAG
from airflow.operators.python import PythonOperator
from datetime import datetime, timedelta

default_args = {
    'owner': 'data-team',
    'retries': 2,
    'retry_delay': timedelta(minutes=5),
}

dag = DAG(
    'hubspot_daily_etl',
    default_args=default_args,
    description='HubSpot 참여 로그 일별 ETL',
    schedule_interval='0 2 * * *',  # 매일 오전 2시
    start_date=datetime(2025, 1, 1),
    catchup=False,
)

def run_etl_task():
    from src.etl.main import run_daily_etl
    run_daily_etl()

etl_task = PythonOperator(
    task_id='extract_load_hubspot_data',
    python_callable=run_etl_task,
    dag=dag,
)
```

**산출물**:
- 자동 실행되는 일별 ETL 파이프라인
- 알림 시스템 구성
- 운영 환경 배포 완료

---

### Phase 6: SQL 분석 쿼리 개발
**목표**: 요구사항에 맞는 SQL 분석 쿼리 작성

**작업 항목**:
- [ ] 리드별 상위 N개 콘텐츠 조회 쿼리
- [ ] 콘텐츠별 유니크 리드 수 조회 쿼리
- [ ] 시계열 인게이지먼트 트렌드 분석 쿼리
- [ ] 쿼리 성능 최적화 (인덱스 튜닝)
- [ ] 쿼리 라이브러리 문서화

**구현 파일**:
- `/analytics/queries.sql` - 주요 분석 쿼리 모음

**예시 쿼리**:
```sql
-- 1. 리드별 상위 5개 콘텐츠
SELECT
    l.email,
    c.title AS content_title,
    s.total_interactions,
    s.last_interaction
FROM lead_content_engagement_summary s
JOIN leads l ON s.lead_id = l.lead_id
JOIN contents c ON s.content_id = c.content_id
WHERE ROW_NUMBER() OVER (PARTITION BY s.lead_id ORDER BY s.total_interactions DESC) <= 5
ORDER BY l.email, s.total_interactions DESC;

-- 2. 콘텐츠별 유니크 리드 수
SELECT
    c.title AS content_title,
    c.category,
    COUNT(DISTINCT e.lead_id) AS unique_leads,
    COUNT(*) AS total_interactions
FROM engagement_events e
JOIN contents c ON e.content_id = c.content_id
GROUP BY c.content_id, c.title, c.category
ORDER BY unique_leads DESC;

-- 3. 채용 관련 콘텐츠에 관심 있는 리드
SELECT
    l.email,
    l.company,
    l.job_title,
    COUNT(DISTINCT s.content_id) AS recruitment_content_count,
    SUM(s.total_interactions) AS total_engagement
FROM lead_content_engagement_summary s
JOIN leads l ON s.lead_id = l.lead_id
JOIN contents c ON s.content_id = c.content_id
WHERE c.category = '채용'
GROUP BY l.lead_id, l.email, l.company, l.job_title
HAVING COUNT(DISTINCT s.content_id) >= 3  -- 3개 이상 채용 콘텐츠 소비
ORDER BY total_engagement DESC;
```

**산출물**:
- 검증된 SQL 분석 쿼리 라이브러리
- 성능 최적화 완료
- 쿼리 사용 가이드

---

## 6. Phase 2 계획 (ML 및 고급 분석)

### Phase 2-1: 데이터 충분성 검증
- 최소 3개월 이상 데이터 수집 완료 후 시작
- 데이터 품질 검사 (결측치, 이상치 처리)
- EDA (Exploratory Data Analysis)

### Phase 2-2: 리드 클러스터링
**구현 파일**: `/src/models/clustering.py`

```python
# clustering.py
from sklearn.cluster import KMeans
from sklearn.preprocessing import StandardScaler
import pandas as pd

def cluster_leads(engagement_df, n_clusters=5):
    # Feature Engineering
    features = engagement_df.pivot_table(
        index='lead_id',
        columns='content_category',
        values='total_interactions',
        fill_value=0
    )

    # Normalization
    scaler = StandardScaler()
    features_scaled = scaler.fit_transform(features)

    # K-Means Clustering
    kmeans = KMeans(n_clusters=n_clusters, random_state=42)
    clusters = kmeans.fit_predict(features_scaled)

    return clusters
```

### Phase 2-3: 콘텐츠 추천 시스템
- 협업 필터링 기반 추천
- 유사 리드가 소비한 콘텐츠 추천

### Phase 2-4: 대시보드 개발
**구현 파일**: `/src/dashboards/streamlit_app.py`

```python
# streamlit_app.py
import streamlit as st
import pandas as pd
import plotly.express as px

st.title("리드 인게이지먼트 대시보드")

# 데이터 로드
df = load_data_from_postgres()

# 시각화
fig = px.bar(df, x='content_title', y='unique_leads',
             title='콘텐츠별 유니크 리드 수')
st.plotly_chart(fig)
```

---

## 7. 고려사항 및 리스크

### 7.1 기술적 리스크

| 리스크 | 영향도 | 완화 방안 |
|--------|--------|-----------|
| **HubSpot API Rate Limit 초과** | 중 | Batch API 사용, 요청 간 sleep 추가, 증분 처리로 데이터량 최소화 |
| **추적 픽셀 차단 (Ad Blocker)** | 중 | 서버사이드 클릭 추적 병행, Form 제출은 영향 없음 |
| **ETL 실패로 인한 데이터 누락** | 고 | 재시도 로직, 실패 알림, 수동 복구 프로세스 문서화 |
| **데이터베이스 성능 저하** | 중 | 인덱스 최적화, 집계 테이블 활용, 파티셔닝 고려 |
| **HubSpot API 변경** | 저 | API 버전 고정, 변경사항 모니터링 |

### 7.2 비용 리스크

| 항목 | 예상 비용 (월) | 완화 방안 |
|------|----------------|-----------|
| **HubSpot Marketing Hub Professional** | $800+ | 네이티브 이벤트 사용으로 Enterprise 불필요 |
| **MariaDB** | $0 | 기존 인프라 활용 (추가 비용 없음) |
| **데이터 저장 비용** | $50-100 | 오래된 로그 아카이빙, S3 이동 |
| **cron 서버 (EC2 t3.micro)** | $10-30 | 기존 서버 활용 가능 |

**MVP 총 비용**: 약 $1,000-1,500/월 (Enterprise 불필요로 대폭 절감)

### 7.3 컴플라이언스 및 프라이버시

| 요구사항 | 조치 사항 |
|----------|-----------|
| **GDPR / 개인정보보호법** | 쿠키 동의 팝업 추가, 명확한 개인정보처리방침 |
| **데이터 보안** | MariaDB SSL 연결, API 키 환경변수 관리, 접근 제어 |
| **데이터 보관 기간** | 리드 삭제 요청 처리 프로세스, 2년 보관 후 자동 삭제 |

### 7.4 운영 리스크

| 리스크 | 완화 방안 |
|--------|-----------|
| **담당자 부재 시 장애 대응** | 운영 매뉴얼 작성, On-call 로테이션 |
| **HubSpot 설정 변경으로 인한 추적 중단** | 설정 변경 시 사전 테스트, 변경 로그 관리 |
| **데이터 불일치 (HubSpot vs DW)** | 일일 데이터 품질 검사 스크립트, 불일치 알림 |

---

## 8. 성공 지표 (KPI)

### 데이터 수집 품질
- 일일 이벤트 수집 성공률: 99% 이상
- ETL 실행 성공률: 95% 이상
- 데이터 지연 시간: 24시간 이내

### 비즈니스 가치
- SQL 분석 쿼리 응답 시간: 5초 이내
- 마케팅 팀의 주간 데이터 활용 횟수: 10회 이상
- 리드 스코어링 정확도: 70% 이상 (Phase 2)

---

## 9. 구현 파일 목록

### MVP (Phase 1)
```
/src/etl/
  ├── main.py                    # ETL 메인 스크립트
  ├── hubspot_client.py          # HubSpot API 클라이언트
  └── db_loader.py               # MariaDB 데이터 적재

/database/
  ├── schema.sql                 # MariaDB 스키마 정의
  └── init.sql                   # Docker 초기화 스크립트

/analytics/
  └── queries.sql                # 주요 SQL 분석 쿼리

/scripts/
  └── run_etl.sh                 # ETL 실행 스크립트 (cron용)

requirements.txt                 # Python 의존성
.env.example                     # 환경 변수 템플릿
README.md                        # 프로젝트 개요 및 설정 가이드
```

> **참고**: JavaScript 추적 라이브러리 불필요 - HubSpot 네이티브 이벤트 사용

### Phase 2 (ML 추가)
```
/src/models/
  ├── clustering.py              # K-Means 리드 클러스터링
  └── recommendation.py          # 콘텐츠 추천 엔진

/src/dashboards/
  └── streamlit_app.py           # Streamlit 대시보드

/notebooks/
  └── eda.ipynb                  # 탐색적 데이터 분석
```

---

## 10. 다음 단계

### 즉시 시작 가능 작업
1. HubSpot Marketing Hub Professional 이상 라이선스 확인
2. Custom Contact Property `last_event_date` 생성
3. 4개 Workflow 생성 (네이티브 이벤트 트리거)
4. 로컬 MariaDB 환경 구성 (`docker-compose up -d`)
5. 프로젝트 디렉토리 구조 생성
6. Python 가상환경 설정 및 의존성 설치

### 초기 구축 목표
- HubSpot Workflow 4개 생성 및 활성화 완료
- 테스트 Contact로 네이티브 이벤트 발생 시 `last_event_date` 갱신 확인
- MariaDB 스키마 생성 완료

> **핵심 변경사항**: Custom Behavioral Event 불필요 - 모든 추적을 HubSpot 네이티브 이벤트로 처리

### 문의 및 지원
- HubSpot 설정: HubSpot Support 또는 계정 매니저
- 기술 구현: 개발팀 내부 리뷰
- 데이터 분석: 데이터 팀과 협업

---

## 11. 구현 현황 (2025-12-01 업데이트)

### 완료된 파이프라인

#### Content Sync Pipeline ✅
HubSpot CMS에서 블로그 콘텐츠를 MariaDB로 동기화하는 파이프라인 구현 완료.

| 항목 | 상태 |
|------|------|
| HubSpot Blog API 연동 | ✅ 완료 |
| contents 테이블 동기화 | ✅ 완료 (1,008개 블로그) |
| 증분 동기화 지원 | ✅ 완료 |

**실행 방법**:
```bash
python -m src.content_sync.main           # 증분 동기화
python -m src.content_sync.main --full    # 전체 동기화
```

#### Engagement ETL Pipeline ✅
HubSpot에서 참여 이벤트를 수집하여 MariaDB로 동기화하는 파이프라인 구현 완료.

| 이벤트 유형 | API | 상태 |
|------------|-----|------|
| Page View | Events API v3 | ✅ 완료 |
| Form Submit | Events API v3 | ✅ 완료 |
| Email Open | Email Events API v1 | ✅ 완료 |
| Email Click | Email Events API v1 | ✅ 완료 |

**실행 방법**:
```bash
python -m src.engagement_etl.main           # 증분 동기화
python -m src.engagement_etl.main --full    # 전체 동기화
python -m src.engagement_etl.main --dry-run # 테스트 실행
```

**성능 최적화**:
- Contact 기반 이메일 이벤트 조회 방식 적용
- 이메일 주소로 직접 조회하여 불필요한 API 호출 제거
- 증분 동기화 시 약 40초 내 완료

### Email Campaigns 기능 ✅

이메일 이벤트 처리 시 자동으로 이메일 캠페인 상세 정보를 조회하여 저장합니다.

**저장 데이터**:
| 필드 | 설명 |
|------|------|
| email_campaign_id | HubSpot 캠페인 ID |
| subject | 이메일 제목 |
| name | 캠페인 이름 |
| campaign_name | 마케팅 캠페인 이름 |
| html_body | 이메일 본문 HTML |
| webversion_url | 웹 버전 URL |
| counters | 발송/오픈/클릭 통계 |

**동작 방식**:
1. 이메일 이벤트에서 `email_campaign_id` 추출
2. DB에 없는 캠페인 ID 확인
3. HubSpot Campaign API + Marketing Email API 조회
4. `email_campaigns` 테이블에 저장

### Forms 기능 ✅ (신규)

Form 제출 이벤트 처리 시 자동으로 Form 메타데이터를 조회하여 저장합니다.

**저장 데이터**:
| 필드 | 설명 |
|------|------|
| form_id | HubSpot Form GUID |
| name | Form 이름 |
| form_type | Form 유형 (hubspot, flow 등) |
| field_groups | Form 필드 그룹 정보 (JSON) |
| archived | 삭제 여부 |

**동작 방식**:
1. Form 제출 이벤트에서 `properties.hs_form_id` 추출
2. DB에 없는 Form ID 확인
3. HubSpot Forms API v3 조회 (`GET /marketing/v3/forms/{formId}`)
4. `forms` 테이블에 저장

**조회 예시**:
```sql
-- Contact의 Form 제출 이력 (Form 이름 포함)
SELECT
    ee.event_timestamp,
    f.name AS form_name,
    f.form_type
FROM engagement_events ee
LEFT JOIN forms f ON JSON_UNQUOTE(JSON_EXTRACT(ee.properties, '$.hs_form_id')) = f.form_id
WHERE ee.lead_id = '338986310358'
  AND ee.event_type = 'form_submit';
```

### 현재 데이터 현황

```sql
-- 테이블별 레코드 수 (2025-12-01 기준)
SELECT 'contents' as table_name, COUNT(*) as count FROM contents
UNION ALL
SELECT 'leads', COUNT(*) FROM leads
UNION ALL
SELECT 'engagement_events', COUNT(*) FROM engagement_events
UNION ALL
SELECT 'email_campaigns', COUNT(*) FROM email_campaigns
UNION ALL
SELECT 'forms', COUNT(*) FROM forms;
```

| 테이블 | 레코드 수 |
|--------|----------|
| contents | 1,008 |
| leads | 75+ |
| engagement_events | 784+ |
| email_campaigns | 19 |
| forms | 5 |

### 구현 파일 구조

```
src/
├── content_sync/                    # 콘텐츠 동기화 파이프라인
│   ├── __init__.py
│   ├── main.py                      # 메인 ETL 스크립트
│   ├── hubspot_blog.py              # HubSpot Blog API 클라이언트
│   └── db_loader.py                 # MariaDB 적재 로직
│
├── engagement_etl/                  # 참여 이벤트 ETL 파이프라인
│   ├── __init__.py
│   ├── main.py                      # 메인 ETL 스크립트
│   ├── hubspot_events.py            # Events API v3 클라이언트 (페이지뷰, 폼) + Forms API
│   ├── hubspot_email.py             # Email Events API v1 클라이언트 + Campaign API
│   ├── db_loader.py                 # MariaDB 적재 로직 (leads, events, campaigns, forms)
│   └── url_mapper.py                # URL → content_id 매핑

scripts/
├── run_content_sync.sh              # 콘텐츠 동기화 실행 스크립트
└── run_engagement_etl.sh            # 참여 ETL 실행 스크립트

database/
├── schema.sql                       # MariaDB 스키마 정의
└── init.sql                         # Docker 초기화 스크립트
```

### 다음 단계 (Phase 2)

- [ ] SQL 분석 쿼리 라이브러리 작성
- [ ] Cron 스케줄링 설정 (매일 오전 2시)
- [ ] 모니터링 및 알림 설정
- [ ] Streamlit 대시보드 개발
