# 지식 그래프 인프라 도입 검토

## 개요

현재 MariaDB 기반 관계형 데이터베이스에서 지식 그래프 기반 시스템으로의 전환을 검토한 내용입니다.

---

## 1. 온톨로지(Ontology) 개념

### 정의

**온톨로지**는 특정 도메인 내의 **개념(concepts)**, **속성(properties)**, **관계(relationships)**를 형식적으로 정의한 체계입니다.

### 핵심 구성요소

| 구성요소 | 설명 | 예시 |
|---------|------|------|
| 클래스(Class) | 개념의 분류 | 고객, 제품, 주문 |
| 인스턴스(Instance) | 클래스의 구체적 사례 | 홍길동, iPhone 15 |
| 속성(Property) | 개념의 특성 | 이름, 가격, 이메일 |
| 관계(Relation) | 개념 간 연결 | "고객이 제품을 구매한다" |

### 활용 분야

- **시맨틱 웹**: 웹 데이터의 의미를 기계가 이해할 수 있게 함
- **AI/지식 그래프**: 지식 표현 및 추론
- **데이터 통합**: 이종 시스템 간 데이터 매핑

---

## 2. 현재 데이터 구조

### Entity Relationship

```
leads ←── engagement_events ──→ contents
  │                                 │
  └──── deal_contacts ────→ deals   │
              │                     │
              └── hubspot_users     └── topic, funnel_stage
```

### 주요 엔티티

| 엔티티 | 테이블 | 역할 |
|-------|-------|------|
| 리드 | `leads` | 연락처/잠재고객 마스터 |
| 콘텐츠 | `contents` | 마케팅 콘텐츠 메타데이터 |
| 참여 이벤트 | `engagement_events` | 리드-콘텐츠 상호작용 |
| 거래 | `deals` | 영업 기회 |
| 거래-리드 연결 | `deal_contacts` | N:M 관계 매핑 |
| 사용자 | `hubspot_users` | 영업 담당자 |

---

## 3. 지식 그래프 도입 시 기대 효과

### 3.1 복잡한 관계 질의의 단순화

**현재 (SQL)**
```sql
-- "AI 콘텐츠를 본 임원급 중 Deal이 성사된 사람과 같은 회사 소속은?"
SELECT DISTINCT l2.*
FROM leads l1
JOIN deal_contacts dc ON l1.lead_id = dc.lead_id
JOIN deals d ON dc.deal_id = d.deal_id AND d.is_won = 1
JOIN leads l2 ON l1.company = l2.company
JOIN engagement_events ee ON l2.lead_id = ee.lead_id
JOIN contents c ON ee.content_id = c.content_id
WHERE c.topic = 'AI' AND l2.jobtitle_seniority IN ('C-Level', 'VP', 'Director');
```

**지식 그래프 (Cypher)**
```cypher
MATCH (won_lead)-[:CONVERTED_TO]->(deal:Deal {is_won: true}),
      (won_lead)-[:WORKS_AT]->(company),
      (colleague)-[:WORKS_AT]->(company),
      (colleague)-[:VIEWED]->(content:Content {topic: 'AI'})
WHERE colleague.seniority IN ['C-Level', 'VP', 'Director']
RETURN colleague
```

### 3.2 숨겨진 관계 발견 (Path Finding)

| 발견 가능한 패턴 | 설명 |
|----------------|------|
| 영향력 경로 | A가 본 콘텐츠 → B가 같은 콘텐츠 조회 → B의 Deal 클로즈 |
| 콘텐츠 여정 | TOFU → MOFU → BOFU 전환 패턴 자동 탐지 |
| 네트워크 효과 | 같은 회사 내 임원 A 전환 → 동료 B, C 관심 증가 |

```cypher
-- 전환 성공 리드의 콘텐츠 소비 경로 패턴
MATCH path = (lead)-[:VIEWED*1..5]->(content)-[:INFLUENCED]->(deal:Deal {is_won: true})
RETURN path, length(path) as journey_length
ORDER BY journey_length
```

### 3.3 의미 기반 추론 (Semantic Reasoning)

HR 도메인 온톨로지 적용 시:

```
HR Domain Ontology
├── 인재관리
│   ├── 채용 (Recruiting)
│   ├── 육성 (Development)
│   └── 평가보상 (Compensation)
├── 조직관리
│   ├── 조직문화 (Culture)
│   └── 성과관리 (Performance)
└── 운영
    └── 인사운영 (HR Operations)
```

**효과**: "인재관리에 관심있는 리드"를 질의하면 채용, 육성, 평가보상 콘텐츠 조회자가 **자동 포함**

### 3.4 마케팅 인사이트 강화

| 현재 가능한 분석 | 지식 그래프로 확장 |
|-----------------|-------------------|
| A가 B 콘텐츠를 봤다 | A와 B 사이의 **모든 연결 경로** 탐색 |
| 임원급 필터링 | 임원급 → 의사결정자 → 예산권한자 **추론** |
| 단순 조회수 집계 | **영향력 전파** 시뮬레이션 |
| 개별 리드 분석 | **클러스터/커뮤니티** 탐지 |

### 3.5 LLM 연동 시나리오

```
[사용자] "AI에 관심있는 삼성전자 임원 찾아줘"
    ↓
[LLM] → Cypher 변환
    ↓
MATCH (l:Lead)-[:WORKS_AT]->(c:Company {name: '삼성전자'}),
      (l)-[:VIEWED]->(content:Content)-[:HAS_TOPIC]->(:Topic {name: 'AI'})
WHERE l.seniority IN ['C-Level', 'VP', 'Director']
RETURN l
```

---

## 4. 인프라 아키텍처

### 4.1 전체 구조

```
┌─────────────────────────────────────────────────────────────────────┐
│                        Data Sources                                  │
│  ┌──────────┐  ┌──────────┐  ┌──────────┐  ┌──────────┐            │
│  │ HubSpot  │  │ Website  │  │  Email   │  │  Other   │            │
│  │   API    │  │ Analytics│  │ Platform │  │  CRMs    │            │
│  └────┬─────┘  └────┬─────┘  └────┬─────┘  └────┬─────┘            │
└───────┼─────────────┼─────────────┼─────────────┼───────────────────┘
        │             │             │             │
        ▼             ▼             ▼             ▼
┌─────────────────────────────────────────────────────────────────────┐
│                    ETL / Data Pipeline                               │
│  ┌─────────────────────────────────────────────────────────────┐   │
│  │  Apache Airflow / Dagster / Prefect                         │   │
│  │  (스케줄링, 오케스트레이션, 모니터링)                          │   │
│  └─────────────────────────────────────────────────────────────┘   │
└─────────────────────────────────────────────────────────────────────┘
                                │
                                ▼
┌─────────────────────────────────────────────────────────────────────┐
│                    Knowledge Graph Layer                             │
│  ┌───────────────┐  ┌───────────────┐  ┌───────────────┐           │
│  │  Graph DB     │  │  Ontology     │  │  Reasoning    │           │
│  │  (Neo4j/      │  │  Management   │  │  Engine       │           │
│  │   Neptune)    │  │  (Protégé)    │  │  (Optional)   │           │
│  └───────────────┘  └───────────────┘  └───────────────┘           │
└─────────────────────────────────────────────────────────────────────┘
                                │
                                ▼
┌─────────────────────────────────────────────────────────────────────┐
│                    Application Layer                                 │
│  ┌───────────────┐  ┌───────────────┐  ┌───────────────┐           │
│  │  Query API    │  │  Analytics    │  │  LLM/RAG     │           │
│  │  (GraphQL)    │  │  Dashboard    │  │  Integration  │           │
│  └───────────────┘  └───────────────┘  └───────────────┘           │
└─────────────────────────────────────────────────────────────────────┘
```

### 4.2 그래프 데이터베이스 옵션

| 옵션 | 특징 | 적합한 경우 |
|-----|------|-----------|
| **Neo4j** | 가장 성숙한 생태계, Cypher 쿼리 | 범용, 온프레미스/클라우드 |
| **Amazon Neptune** | AWS 네이티브, 관리형 | AWS 인프라 사용 시 |
| **Azure Cosmos DB (Gremlin)** | Azure 네이티브 | Azure 인프라 사용 시 |
| **TigerGraph** | 대규모 분석 특화 | 수억 노드 이상 |
| **JanusGraph** | 오픈소스, 확장성 | 비용 절감, 커스텀 필요 |

**권장**: 현재 규모(마케팅 데이터)에서는 **Neo4j AuraDB** (관리형) 또는 **Amazon Neptune**

### 4.3 온톨로지 관리

| 구성요소 | 도구/형식 |
|---------|----------|
| 설계 도구 | Protégé (오픈소스) |
| 표현 형식 | OWL/RDF 또는 Property Graph (Neo4j 권장) |
| 버전 관리 | Git + 스키마 마이그레이션 |
| 문서화 | WebVOWL, LODE |

**마케팅 도메인 온톨로지 예시**:
```turtle
# RDF/OWL 형식
:Lead a owl:Class ;
    rdfs:subClassOf :Person .

:Executive a owl:Class ;
    rdfs:subClassOf :Lead ;
    owl:equivalentClass [
        owl:intersectionOf (
            :Lead
            [owl:hasValue "C-Level", "VP", "Director" ;
             owl:onProperty :seniority]
        )
    ] .

:interestedIn a owl:ObjectProperty ;
    rdfs:domain :Lead ;
    rdfs:range :Topic .
```

### 4.4 ETL / 데이터 파이프라인

| 컴포넌트 | 옵션 | 역할 |
|---------|-----|------|
| 오케스트레이션 | Airflow, Dagster, Prefect | 작업 스케줄링, 의존성 관리 |
| 변환 | dbt, Python (현재 사용 중) | 데이터 정제, 매핑 |
| 그래프 로딩 | Neo4j Admin Import, Bulk Loader | 대량 데이터 적재 |
| CDC (변경 감지) | Debezium, Airbyte | 실시간 동기화 |

### 4.5 쿼리 및 API 레이어

| 방식 | 도구 |
|-----|------|
| 직접 쿼리 | Cypher (Neo4j) / Gremlin (Neptune) |
| API Gateway | GraphQL (Apollo, Hasura) |
| 자연어 쿼리 | LLM + Text-to-Cypher |

### 4.6 시각화 및 분석

| 도구 | 용도 |
|-----|------|
| Neo4j Bloom | 그래프 탐색, 비즈니스 사용자용 |
| Graphistry | 대규모 그래프 시각화 |
| Metabase / Superset | 대시보드 (그래프 DB 커넥터) |
| Jupyter + py2neo | 데이터 분석, 탐색 |

---

## 5. 클라우드별 추천 스택

### AWS 기반

```
┌────────────────────────────────────────┐
│  Amazon Neptune (Graph DB)             │
│  AWS Glue (ETL)                        │
│  Amazon MWAA (Airflow 관리형)          │
│  AWS AppSync (GraphQL API)             │
│  Amazon QuickSight (시각화)            │
│  Amazon Bedrock (LLM 연동)             │
└────────────────────────────────────────┘
```

### GCP 기반

```
┌────────────────────────────────────────┐
│  Neo4j AuraDB (Graph DB)               │
│  Cloud Composer (Airflow 관리형)        │
│  Cloud Functions (ETL)                 │
│  Vertex AI (LLM 연동)                  │
└────────────────────────────────────────┘
```

### 비용 효율 (Self-hosted)

```
┌────────────────────────────────────────┐
│  Neo4j Community (Docker)              │
│  Airflow (Docker Compose)              │
│  FastAPI + Strawberry (GraphQL)        │
│  Grafana (모니터링)                     │
└────────────────────────────────────────┘
```

---

## 6. 예상 비용 (월 기준)

| 구성 | 소규모 | 중규모 |
|-----|-------|-------|
| Neo4j AuraDB | $65+ | $400+ |
| Amazon Neptune | $150+ | $500+ |
| ETL (Airflow 관리형) | $300+ | $500+ |
| Self-hosted (EC2/VM) | $100~200 | $300~500 |

현재 데이터 규모(Leads, Contents, Events)를 고려하면 **소규모~중규모** 사이로 예상됩니다.

---

## 7. 마이그레이션 전략

### Phase 1: 병행 운영

- 현재 MariaDB 유지
- Neo4j에 동일 데이터 복제
- 쿼리 성능/정확도 비교

### Phase 2: 점진적 전환

- 신규 분석 쿼리 → Neo4j
- 기존 리포트 → MariaDB (당분간 유지)
- ETL 파이프라인 이중화

### Phase 3: 완전 전환

- MariaDB 폐기
- Neo4j 단일 소스
- 온톨로지 기반 추론 활성화

---

## 8. 장단점 요약

| 장점 | 단점/비용 |
|-----|----------|
| 복잡한 관계 질의 간소화 | 새로운 DB 인프라 필요 (Neo4j 등) |
| 의미 기반 추론 가능 | 온톨로지 설계/유지보수 필요 |
| 패턴 발견 용이 | 학습 곡선 존재 |
| 유연한 스키마 확장 | 현재 MariaDB와 이중 관리 |
| LLM과 자연스러운 연동 | 초기 구축 비용 |

---

## 9. 다음 단계

1. [ ] 클라우드 환경 결정 (AWS / GCP / Self-hosted)
2. [ ] 예산 및 운영 인력 검토
3. [ ] PoC (Proof of Concept) 범위 정의
4. [ ] 파일럿 데이터셋 선정 (예: 특정 캠페인 데이터)
5. [ ] 온톨로지 초안 설계

---

## 참고 자료

- [Neo4j Documentation](https://neo4j.com/docs/)
- [Amazon Neptune User Guide](https://docs.aws.amazon.com/neptune/)
- [Protégé Ontology Editor](https://protege.stanford.edu/)
- [Knowledge Graphs: Fundamentals, Techniques, and Applications](https://kgbook.org/)
