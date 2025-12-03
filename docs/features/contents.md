# Contents (콘텐츠 메타데이터)

HubSpot CMS 콘텐츠(블로그 포스트, 랜딩 페이지, 사이트 페이지)를 동기화하고 LLM 기반으로 Topic/Funnel Stage를 분류합니다.

## 지원 콘텐츠 타입

| 콘텐츠 타입 | API | 설명 |
|------------|-----|------|
| `blog` | `/cms/v3/blogs/posts` | 블로그 포스트 |
| `landing_page` | `/cms/v3/pages/landing-pages` | 랜딩 페이지 |
| `site_page` | `/cms/v3/pages/site-pages` | 사이트 페이지 |

## 스키마

```sql
CREATE TABLE contents (
    content_id VARCHAR(50) PRIMARY KEY COMMENT 'HubSpot Content ID',
    title VARCHAR(500) COMMENT '콘텐츠 제목',
    slug VARCHAR(255) COMMENT 'URL 슬러그',
    content_type VARCHAR(50) COMMENT '콘텐츠 타입 (blog/landing_page/site_page)',
    topic VARCHAR(50) COMMENT 'HR 카테고리 (LLM 자동 분류)',
    tags JSON COMMENT '키워드 태그 목록 (LLM 자동 추출)',
    funnel_stage ENUM('TOFU', 'MOFU', 'BOFU') COMMENT '마케팅 퍼널 단계 (LLM 자동 분류)',
    meta_description TEXT COMMENT '메타 설명',
    post_body MEDIUMTEXT COMMENT '본문 HTML',
    markdown_body MEDIUMTEXT COMMENT '본문 Markdown 변환',
    hubspot_created_at DATETIME COMMENT 'HubSpot 생성일시',
    hubspot_updated_at DATETIME COMMENT 'HubSpot 수정일시',
    created_at DATETIME DEFAULT CURRENT_TIMESTAMP COMMENT 'DB 생성일시',
    last_updated DATETIME DEFAULT CURRENT_TIMESTAMP ON UPDATE CURRENT_TIMESTAMP COMMENT 'DB 수정일시'
) COMMENT='HubSpot CMS 콘텐츠 메타데이터';
```

## 구현 파일

| 파일 | 설명 |
|------|------|
| `src/content_sync/main.py` | 콘텐츠 동기화 메인 |
| `src/content_sync/hubspot_client.py` | HubSpot CMS API 클라이언트 |
| `src/content_sync/llm_processor.py` | LLM 기반 메타데이터 추출 |
| `src/content_sync/backfill.py` | 기존 콘텐츠 메타데이터 backfill |

## Topic 분류 (LLM 기반)

| 카테고리 | 설명 |
|---------|------|
| 채용 | 채용, 인재확보, 면접, 공고 |
| 성과관리 | 목표관리, OKR, KPI, 피드백 |
| 육성 | 교육, 역량개발, 리더십, 온보딩 |
| 조직문화 | 조직문화, 몰입, 복지, 근무환경 |
| 평가보상 | 인사평가, 급여, 인센티브 |
| 인사운영 | 근태, 휴가, 인사정보시스템 |
| 기타 | 위 카테고리에 해당하지 않음 |

## Funnel Stage 분류

**데이터 소스:** HubSpot 마케팅 캠페인명 파싱

| 단계 | 설명 | 콘텐츠 예시 |
|-----|------|-----------|
| TOFU | 인지 단계 | 블로그, 뉴스, 일반 정보성 콘텐츠 |
| MOFU | 고려 단계 | 사례 연구, 비교 가이드, 웨비나, 백서 |
| BOFU | 결정 단계 | 가격 페이지, 데모 신청, 무료 체험 |

## 사용법

```bash
# 증분 동기화 (최근 7일간 업데이트된 콘텐츠)
python -m src.content_sync.main

# 전체 동기화 (블로그 + 랜딩 + 사이트 페이지)
python -m src.content_sync.main --full-sync

# Dry run (데이터 확인만)
python -m src.content_sync.main --dry-run

# LLM 메타데이터 backfill
python -m src.content_sync.backfill
python -m src.content_sync.backfill --full  # HubSpot API 호출 포함
```
