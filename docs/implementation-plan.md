# 증분 처리 플로우 구현 계획

## 개요
HubSpot Custom Property + Workflow 기반 증분 처리 파이프라인 구현

## 환경 정보
- **웹사이트**: HubSpot CMS (HubL 템플릿)
- **Email 추적**: HubSpot 기본 추적 사용 (Email Events API로 조회)
- **스케줄링**: 로컬/내부 서버 cron job
- **Custom Events**: 불필요 (모든 이벤트 네이티브 트리거 사용)
- **Workflow**: 4개 (네이티브 이벤트 트리거 사용)

## 네이티브 이벤트 트리거 활용

| 상호작용 유형 | HubSpot 네이티브 트리거 | Workflow 필요 |
|-------------|----------------------|--------------|
| Page Visit | `Page visited` | ✅ last_event_date 갱신용 |
| Form Submission | `Form submission` | ✅ last_event_date 갱신용 |
| Email Open | `Opened email` | ✅ last_event_date 갱신용 |
| Email Click | `Clicked link in email` | ✅ last_event_date 갱신용 |

> **핵심**: Custom Behavioral Event 없이 HubSpot 네이티브 이벤트만으로 모든 추적 가능

---

## 작업 순서 (의존성 기반)

```mermaid
flowchart TD
    subgraph Phase1["Phase 1: HubSpot 기본 설정 (비개발)"]
        A1[1.1 Custom Contact Property 생성<br/>last_event_date]
    end

    subgraph Phase2["Phase 2: HubSpot Workflow 설정 (비개발)"]
        B1[2.1 Workflow 생성<br/>4개 - 네이티브 이벤트 트리거]
        B2[2.2 Workflow 테스트<br/>실제 이벤트로 검증]
    end

    subgraph Phase3["Phase 3: 데이터베이스 구축 (인프라)"]
        D1[3.1 PostgreSQL 인스턴스 생성]
        D2[3.2 스키마 생성<br/>leads, contents, engagement_events]
    end

    subgraph Phase4["Phase 4: ETL 파이프라인 (개발)"]
        E1[4.1 HubSpot API 클라이언트 개발<br/>Contacts + Web Analytics + Email Events API]
        E2[4.2 DB Loader 개발]
        E3[4.3 ETL 메인 스크립트 개발]
        E4[4.4 로컬 테스트]
    end

    subgraph Phase5["Phase 5: 자동화 (인프라)"]
        F1[5.1 cron job 설정<br/>내부 서버]
        F2[5.2 알림 설정<br/>Slack/Email]
        F3[5.3 운영 배포]
    end

    A1 --> B1
    B1 --> B2

    A1 --> D1
    D1 --> D2

    B2 --> E1
    D2 --> E2
    E1 --> E3
    E2 --> E3
    E3 --> E4

    E4 --> F1
    F1 --> F2
    F2 --> F3

    style A1 fill:#fff4e1
    style B1 fill:#fff4e1
    style B2 fill:#fff4e1
    style D1 fill:#e8f5e9
    style D2 fill:#e8f5e9
    style E1 fill:#e1f5ff
    style E2 fill:#e1f5ff
    style E3 fill:#e1f5ff
    style E4 fill:#e1f5ff
    style F1 fill:#f3e5f5
    style F2 fill:#f3e5f5
    style F3 fill:#f3e5f5
```

---

## Phase 1: HubSpot 기본 설정 (비개발)

### 1.1 Custom Contact Property 생성
**담당**: HubSpot 관리자

**작업 내용**:
- HubSpot > Settings > Properties > Contact properties
- "Create property" 클릭
- 설정:
  - Object type: Contact
  - Group: Contact information (또는 새 그룹 생성)
  - Label: `Last Event Date`
  - Internal name: `last_event_date`
  - Field type: Date picker
  - Description: "마지막 이벤트 발생 날짜 (Workflow에 의해 자동 갱신)"

**검증**: Property 생성 후 Contact에서 필드 확인

> **참고**: Custom Behavioral Event는 불필요. 모든 이벤트가 HubSpot 네이티브 트리거로 추적됨.

---

## Phase 2: HubSpot Workflow 설정 (비개발)

### 2.1 Workflow 생성 (4개 - 네이티브 이벤트 트리거)
**담당**: HubSpot 관리자

**작업 내용**:
각 네이티브 이벤트에 대해 Workflow 생성 (Automation > Workflows > Create workflow > Contact-based):

**Workflow 1: 페이지 방문**
```
Name: [ETL] Update last_event_date - Page View
Trigger Type: Event enrollment trigger
Event: "Page visited"
  - 선택: Any page 또는 특정 URL 패턴 지정
Action: Set contact property "last_event_date" to "Today's date"
Settings:
  - Re-enrollment: Allow contacts to re-enroll
```

**Workflow 2: Form 제출**
```
Name: [ETL] Update last_event_date - Form Submit
Trigger Type: Event enrollment trigger
Event: "Form submission"
  - 선택: Any form 또는 특정 Form 지정
Action: Set contact property "last_event_date" to "Today's date"
Settings: Re-enrollment 허용
```

**Workflow 3: Email 오픈**
```
Name: [ETL] Update last_event_date - Email Open
Trigger Type: Event enrollment trigger
Event: "Opened email"
  - 선택: Any email 또는 특정 이메일 캠페인 지정
Action: Set contact property "last_event_date" to "Today's date"
Settings: Re-enrollment 허용
```

**Workflow 4: Email 클릭**
```
Name: [ETL] Update last_event_date - Email Click
Trigger Type: Event enrollment trigger
Event: "Clicked link in email"
  - 선택: Any link 또는 특정 링크 지정
Action: Set contact property "last_event_date" to "Today's date"
Settings: Re-enrollment 허용
```

---

### 2.2 Workflow 테스트
**담당**: HubSpot 관리자

**작업 내용**:
1. 테스트용 Contact 생성 (실제 이메일 주소 필요)
2. 각 이벤트 실행:
   - HubSpot CMS 페이지 방문
   - HubSpot Form 제출
   - 테스트 이메일 전송 후 오픈/클릭
3. Contact의 `last_event_date` 갱신 확인
4. Workflow 히스토리에서 실행 로그 확인

---

## Phase 3: 데이터베이스 구축 (인프라)

### 3.1 MariaDB 환경 구성
**담당**: DevOps / 개발자

**환경별 구성**:
- 로컬 개발: Docker Compose (`docker-compose.yml`)
- 운영: 기존 MariaDB 인스턴스 활용

**로컬 개발 환경 실행**:
```bash
# 프로젝트 루트에서 실행
docker-compose up -d

# 접속 정보
Host: localhost
Port: 3306
Database: engagement_dw
User: etl_user
Password: (환경변수 참조)
```

---

### 3.2 스키마 생성
**담당**: 백엔드 개발자

**생성 파일**: `/database/schema.sql`

**테이블**:
- `leads` - 리드 마스터
- `contents` - 콘텐츠 메타데이터
- `engagement_events` - 이벤트 로그
- `lead_content_summary` - 집계 테이블 (ETL 시 갱신)

**MariaDB 특이사항**:
- Materialized View 대신 일반 테이블 + ETL 갱신 방식
- UPSERT: `ON DUPLICATE KEY UPDATE` 사용
- JSON 타입 지원 (MariaDB 10.2+)

---

## Phase 4: ETL 파이프라인 (개발)

### 4.1 HubSpot API 클라이언트 개발
**담당**: 백엔드 개발자

**생성 파일**: `/src/etl/hubspot_client.py`

**구현 메서드**:
- `search_contacts_by_date(target_date)` - last_event_date 기준 조회
- `get_page_views_for_contact(contact_id)` - Contact별 페이지 방문 조회
- `get_form_submissions_by_date(target_date)` - Form 제출 이벤트 조회
- `get_email_events_by_date(target_date)` - Email 클릭/오픈 이벤트 조회
- 페이지네이션 처리
- Rate limiting 대응

**Email Events API 사용**:
```python
def get_email_events_by_date(self, target_date):
    """
    HubSpot Email Events API로 이메일 클릭/오픈 이벤트 조회
    GET /email/public/v1/events
    """
    url = f"{self.base_url}/email/public/v1/events"
    params = {
        "startTimestamp": start_timestamp,  # target_date 00:00:00
        "endTimestamp": end_timestamp,      # target_date 23:59:59
        "eventType": "CLICK"  # 또는 "OPEN"
    }
    # ...
```

---

### 4.2 DB Loader 개발
**담당**: 백엔드 개발자

**생성 파일**: `/src/etl/db_loader.py`

**구현 메서드**:
- `upsert_leads(contacts)` - Leads 테이블 Upsert (`ON DUPLICATE KEY UPDATE`)
- `insert_events(events)` - Events 테이블 Insert
- `delete_events_by_date(target_date)` - 재실행 대비 삭제
- `refresh_summary_table()` - 집계 테이블 갱신 (`TRUNCATE` + `INSERT`)

**MariaDB 연결**:
```python
import mariadb

conn = mariadb.connect(
    host=os.getenv('DB_HOST'),
    port=int(os.getenv('DB_PORT', 3306)),
    user=os.getenv('DB_USER'),
    password=os.getenv('DB_PASSWORD'),
    database=os.getenv('DB_NAME')
)
```

---

### 4.3 ETL 메인 스크립트 개발
**담당**: 백엔드 개발자

**생성 파일**: `/src/etl/main.py`

**구현 플로우**:
1. 전날 활동한 Contacts 조회 (last_event_date 기준)
2. 각 Contact의 이벤트 조회
3. occurredAt 기준 전날 이벤트 필터링
4. 기존 데이터 삭제 (해당 날짜)
5. 데이터 적재
6. Materialized View 갱신

---

### 4.4 로컬 테스트
**담당**: 백엔드 개발자

**검증 항목**:
- 실제 HubSpot 데이터로 ETL 실행
- PostgreSQL에 데이터 적재 확인
- 재실행 시 중복 없음 확인
- 에러 발생 시 롤백 확인

---

## Phase 5: 자동화 (인프라)

### 5.1 cron job 설정
**담당**: DevOps / 개발자

**설정 위치**: 내부 서버

**crontab 설정**:
```bash
# 매일 오전 2시 (KST) ETL 실행
0 2 * * * /path/to/venv/bin/python /path/to/src/etl/main.py >> /var/log/hubspot-etl.log 2>&1
```

**실행 스크립트** (`/scripts/run_etl.sh`):
```bash
#!/bin/bash
set -e

cd /path/to/project
source .env
source venv/bin/activate

python src/etl/main.py

# 실패 시 알림
if [ $? -ne 0 ]; then
    curl -X POST -H 'Content-type: application/json' \
      --data '{"text":"ETL 실패: HubSpot 증분 처리"}' \
      $SLACK_WEBHOOK_URL
fi
```

**설정**:
- 실행 시간: 매일 오전 2시 (KST)
- 로그 파일: `/var/log/hubspot-etl.log`
- 로그 로테이션: logrotate 설정 권장

---

### 5.2 알림 설정
**담당**: DevOps

**구현 내용**:
- ETL 실패 시 Slack/Email 알림
- 일일 실행 결과 리포트 (선택)

---

### 5.3 운영 배포
**담당**: DevOps / 개발자

**작업 내용**:
- 환경 변수 설정 (HubSpot API Key, DB 연결 정보)
- 배포 (AWS Lambda, EC2, 또는 컨테이너)
- 모니터링 설정

---

## 생성될 파일 목록

### 개발 (이 프로젝트)
| 파일 경로 | 담당 | 설명 |
|-----------|------|------|
| `/docker-compose.yml` | DevOps | 로컬 MariaDB 환경 |
| `/database/schema.sql` | 백엔드 | MariaDB 스키마 |
| `/database/init.sql` | 백엔드 | Docker 초기화 스크립트 |
| `/src/etl/main.py` | 백엔드 | ETL 메인 스크립트 |
| `/src/etl/hubspot_client.py` | 백엔드 | HubSpot API 클라이언트 |
| `/src/etl/db_loader.py` | 백엔드 | MariaDB 적재 로직 |
| `/scripts/run_etl.sh` | 백엔드 | ETL 실행 스크립트 |
| `/requirements.txt` | 백엔드 | Python 의존성 |
| `.env.example` | 백엔드 | 환경 변수 템플릿 |

### HubSpot 설정 (비개발)
| 항목 | 담당 | 설명 |
|------|------|------|
| `last_event_date` Property | HubSpot 관리자 | Custom Contact Property |
| Workflow 4개 | HubSpot 관리자 | 네이티브 이벤트 트리거로 Property 갱신 |

> **참고**: Custom Behavioral Event 불필요 - 모든 이벤트가 HubSpot 네이티브 트리거로 추적됨

---

## 선행 조건 확인 필요

- [x] HubSpot Marketing Hub Professional 이상 라이선스 (Workflow 사용)
- [x] Docker 및 Docker Compose 설치 (로컬 개발용)
- [x] 기존 MariaDB 인스턴스 접근 권한 (운영용)
- [ ] 내부 서버 cron 설정 권한
- [x] HubSpot Private App 생성 및 API Key 발급
- [ ] Slack Webhook URL (알림용, 선택)

> **참고**: 기존 MariaDB 인프라를 활용하여 추가 DB 비용 없음.

---

## 구현 완료 현황 (2025-12-01 업데이트)

### Phase 1-3: 기본 설정 및 인프라 ✅ 완료

| 작업 | 상태 | 비고 |
|------|------|------|
| HubSpot Custom Property (`last_event_date`) | ✅ 완료 | Workflow 연동 |
| HubSpot Workflow 4개 | ✅ 완료 | 네이티브 이벤트 트리거 |
| Docker 기반 MariaDB 환경 | ✅ 완료 | `docker-compose.yml` |
| 데이터베이스 스키마 | ✅ 완료 | 5개 테이블 |

### Phase 4: ETL 파이프라인 ✅ 완료

#### Content Sync Pipeline
```bash
python -m src.content_sync.main           # 증분 동기화
python -m src.content_sync.main --full    # 전체 동기화
```

| 구현 파일 | 설명 |
|-----------|------|
| `src/content_sync/main.py` | 메인 ETL 오케스트레이션 |
| `src/content_sync/hubspot_blog.py` | HubSpot Blog API 클라이언트 |
| `src/content_sync/db_loader.py` | MariaDB 적재 로직 |

**결과**: 1,008개 블로그 콘텐츠 동기화 완료

#### Engagement ETL Pipeline
```bash
python -m src.engagement_etl.main           # 증분 동기화
python -m src.engagement_etl.main --full    # 전체 동기화
python -m src.engagement_etl.main --dry-run # 테스트 실행
```

| 구현 파일 | 설명 |
|-----------|------|
| `src/engagement_etl/main.py` | 메인 ETL 오케스트레이션 |
| `src/engagement_etl/hubspot_events.py` | Events API v3 클라이언트 (페이지뷰, 폼) |
| `src/engagement_etl/hubspot_email.py` | Email Events API v1 + Campaign API 클라이언트 |
| `src/engagement_etl/db_loader.py` | MariaDB 적재 로직 |
| `src/engagement_etl/url_mapper.py` | URL → content_id 매핑 (캐싱 포함) |

**지원 이벤트**:
- ✅ Page View (Events API v3)
- ✅ Form Submit (Events API v3)
- ✅ Email Open (Email Events API v1)
- ✅ Email Click (Email Events API v1)

**성능 최적화**:
- Contact 기반 이메일 이벤트 조회 (recipient 파라미터 활용)
- URL 매핑 캐시 (1,008개 URL 사전 로드)
- 증분 동기화 시 약 40초 내 완료

### Email Campaigns 기능 ✅ 신규 구현

이메일 이벤트 처리 시 자동으로 캠페인 상세 정보를 조회/저장합니다.

**테이블 스키마** (`email_campaigns`):
```sql
CREATE TABLE email_campaigns (
    email_campaign_id BIGINT PRIMARY KEY,
    content_id BIGINT,
    name VARCHAR(500),
    subject VARCHAR(500),
    campaign_name VARCHAR(500),
    email_type VARCHAR(50),
    webversion_url VARCHAR(1000),
    html_body MEDIUMTEXT,
    counters JSON,
    created_at TIMESTAMP,
    updated_at TIMESTAMP
);
```

**사용 API**:
- Campaign API v1: `GET /email/public/v1/campaigns/{campaignId}`
- Marketing Email API v1: `GET /marketing-emails/v1/emails/{contentId}`

**구현 메서드**:
- `HubSpotEmailClient.get_email_campaign_details(campaign_id)`
- `HubSpotEmailClient.get_multiple_campaign_details(campaign_ids)`
- `EngagementDBLoader.upsert_email_campaign(campaign_data)`
- `EngagementDBLoader.get_existing_campaign_ids(campaign_ids)`

**결과**: 19개 이메일 캠페인 동기화 완료 (14개 HTML 본문 포함)

### 현재 데이터 현황

| 테이블 | 레코드 수 | 설명 |
|--------|----------|------|
| contents | 1,008 | HubSpot 블로그 콘텐츠 |
| leads | 75+ | 참여 이벤트 발생 리드 |
| engagement_events | 784+ | 페이지뷰, 폼, 이메일 이벤트 |
| email_campaigns | 19 | 이메일 캠페인 상세 정보 |

### Phase 5: 자동화 ⏳ 진행 예정

| 작업 | 상태 | 비고 |
|------|------|------|
| cron job 설정 | ⏳ 대기 | 매일 오전 2시 실행 |
| Slack 알림 연동 | ⏳ 대기 | 실패 시 알림 |
| 운영 환경 배포 | ⏳ 대기 | EC2 또는 기존 서버 |

### 실행 스크립트

**콘텐츠 동기화** (`scripts/run_content_sync.sh`):
```bash
./scripts/run_content_sync.sh           # 증분 동기화
./scripts/run_content_sync.sh --full    # 전체 동기화
```

**참여 ETL** (`scripts/run_engagement_etl.sh`):
```bash
./scripts/run_engagement_etl.sh         # 증분 동기화
./scripts/run_engagement_etl.sh --full  # 전체 동기화
```

### 권장 운영 스케줄

```bash
# crontab 예시 (매일 오전 2시)
0 2 * * * /path/to/scripts/run_content_sync.sh >> /var/log/content-sync.log 2>&1
5 2 * * * /path/to/scripts/run_engagement_etl.sh >> /var/log/engagement-etl.log 2>&1
```
