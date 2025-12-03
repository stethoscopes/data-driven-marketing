# data-driven-marketing Development Guidelines

Auto-generated from all feature plans. Last updated: 2025-11-28

## Active Technologies

- JavaScript/Node.js (for HubSpot serverless functions/workflows) or Python 3.10+ (for external integration server if needed) (001-hubspot-engagement-log)

## Project Structure

```text
src/
tests/
```

## Commands

cd src [ONLY COMMANDS FOR ACTIVE TECHNOLOGIES][ONLY COMMANDS FOR ACTIVE TECHNOLOGIES] pytest [ONLY COMMANDS FOR ACTIVE TECHNOLOGIES][ONLY COMMANDS FOR ACTIVE TECHNOLOGIES] ruff check .

## Code Style

JavaScript/Node.js (for HubSpot serverless functions/workflows) or Python 3.10+ (for external integration server if needed): Follow standard conventions

## Recent Changes

- 001-hubspot-engagement-log: Added JavaScript/Node.js (for HubSpot serverless functions/workflows) or Python 3.10+ (for external integration server if needed)

<!-- MANUAL ADDITIONS START -->

## Marketing Targeting

마케팅 타겟팅 쿼리 요청 시 [Marketing Playbook](docs/marketing-playbook.md)을 참조하여 기준을 적용합니다.

- **직급 기준**: jobtitle_seniority 컬럼 사용 (C-Level, VP, Director = 임원급)
- **관심도 기준**: 특정 주제 콘텐츠 조회 횟수 (2회+ = 관심 있음, 3회+ = 높은 관심)
- **기간 기준**: 웨비나/이벤트는 최근 3개월, 뉴스레터는 6개월
- **주제 키워드**: playbook의 주제별 키워드 매핑 참조

예시: "AI 웨비나 홍보 대상 추출" 요청 시
→ 임원급 + AI 키워드 콘텐츠 2회+ 조회 + 최근 3개월 조건 자동 적용

## Marketing Analysis Workflow

마케팅 데이터 분석 요청 시 다음 워크플로우를 따릅니다:

### 1. 분석 수행
- [Marketing Playbook](docs/marketing-playbook.md) 기준 적용
- 시점 검증 등 데이터 정합성 확인

### 2. 결과 문서화
분석 완료 후 `docs/analyses/` 폴더에 결과 저장:
- 파일명: `YYYY-MM-DD-{분석주제}.md`
- 템플릿: `docs/analyses/_TEMPLATE.md` 참조
- 필수 포함: 질문, 도출과정, 쿼리, 결과, 인사이트, 근거

### 3. 분석 파일 구조
```
docs/analyses/
├── _TEMPLATE.md                          # 분석 템플릿
├── 2025-12-02-ai-webinar-targeting.md    # AI 웨비나 타겟팅
├── 2025-12-02-churn-risk-customers.md    # 이탈 위험 고객
└── 2025-12-02-content-roi-q3.md          # Q3 콘텐츠 ROI
```

### 4. 주요 체크리스트
- [ ] Playbook 기준 적용 여부
- [ ] 시점 검증 (예: 콘텐츠 조회 → 딜 클로즈 순서)
- [ ] 결과 문서 저장

<!-- MANUAL ADDITIONS END -->
