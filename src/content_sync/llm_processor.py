#!/usr/bin/env python3
"""
LLM-based Content Processor
Extracts keywords, categories, and funnel stage from blog content using GPT-4o-mini.

Based on pattern from hubspot/using pipeline.
"""

import os
import json
import logging
from typing import Optional

from dotenv import load_dotenv
from langchain_openai import ChatOpenAI
from langchain_core.prompts import PromptTemplate
from langchain_core.output_parsers import JsonOutputParser

load_dotenv()

logger = logging.getLogger(__name__)


# HR-related categories (from hubspot/using)
CATEGORIES = [
    "채용",
    "성과관리",
    "육성",
    "조직문화",
    "평가보상",
    "인사운영",
    "기타",
]

# Funnel stages for content classification
FUNNEL_STAGES = ["TOFU", "MOFU", "BOFU"]


class ContentLLMProcessor:
    """Process blog content using LLM to extract metadata."""

    def __init__(self, model: str = "gpt-4o-mini", temperature: float = 0):
        """
        Initialize the LLM processor.

        Args:
            model: OpenAI model name
            temperature: LLM temperature (0 for deterministic output)
        """
        self.llm = ChatOpenAI(temperature=temperature, model=model)
        self.json_parser = JsonOutputParser()
        self._setup_chains()

    def _setup_chains(self):
        """Setup LangChain processing chains."""
        # Keyword extraction prompt
        self.keyword_prompt = PromptTemplate(
            input_variables=["title", "description", "content"],
            template="""### Role
당신은 HR 콘텐츠 데이터에서 HR과 관련된 적절한 키워드를 추출하는 전문가입니다.

### Task
1. 데이터 분석: 콘텐츠의 title, description, content 필드를 모두 고려하여 분석합니다.
2. 키워드 특성: 구체적이고 핵심적인 HR 관련 용어를 추출합니다.
3. 키워드 수: 최대 3개의 키워드를 추출합니다.
4. 키워드 형식: 명사 또는 명사구 형태로 추출합니다.

### Input Data
- Title: {title}
- Description: {description}
- Content: {content}

### Output Format
반드시 아래 JSON 형식으로만 응답하세요:
{{"keywords": ["키워드1", "키워드2", "키워드3"]}}

### Response
"""
        )

        # Category classification prompt
        self.category_prompt = PromptTemplate(
            input_variables=["title", "description", "keywords"],
            template="""### Role
당신은 HR 콘텐츠를 적절한 카테고리로 분류하는 전문가입니다.

### Available Categories
- 채용: 인재 채용, 면접, 채용 브랜딩, 인재 확보 관련
- 성과관리: 성과 평가, 목표 설정, KPI, OKR 관련
- 육성: 교육, 훈련, 역량 개발, 리더십 개발 관련
- 조직문화: 조직 문화, 팀 빌딩, 직원 경험, 복지 관련
- 평가보상: 급여, 보상, 인센티브, 복리후생 관련
- 인사운영: HR 시스템, 인사 행정, 근태 관리, 노무 관련
- 기타: 위 카테고리에 해당하지 않는 경우

### Input Data
- Title: {title}
- Description: {description}
- Keywords: {keywords}

### Output Format
반드시 아래 JSON 형식으로만 응답하세요. category는 위 카테고리 중 하나여야 합니다:
{{"category": "카테고리명"}}

### Response
"""
        )

        # Funnel stage classification prompt
        self.funnel_prompt = PromptTemplate(
            input_variables=["title", "description", "category"],
            template="""### Role
당신은 마케팅 퍼널 단계에 따라 콘텐츠를 분류하는 전문가입니다.

### Funnel Stages
- TOFU (Top of Funnel): 인식 단계. 일반적인 정보, 트렌드, 개념 설명 콘텐츠. 브랜드 인지도 향상 목적.
  예: "HR 트렌드", "OKR이란?", "MZ세대 특징"

- MOFU (Middle of Funnel): 고려 단계. 문제 해결 방법, 가이드, 비교 분석 콘텐츠. 솔루션 탐색 단계.
  예: "성과관리 시스템 도입 가이드", "HR 솔루션 비교", "평가 제도 개선 방법"

- BOFU (Bottom of Funnel): 결정 단계. 제품/서비스 소개, 사례 연구, 데모, 무료 체험 관련 콘텐츠.
  예: "고객 성공 사례", "제품 기능 소개", "무료 체험 안내"

### Input Data
- Title: {title}
- Description: {description}
- Category: {category}

### Output Format
반드시 아래 JSON 형식으로만 응답하세요. funnel_stage는 TOFU, MOFU, BOFU 중 하나여야 합니다:
{{"funnel_stage": "STAGE"}}

### Response
"""
        )

        # Create chains
        self.keyword_chain = self.keyword_prompt | self.llm | self.json_parser
        self.category_chain = self.category_prompt | self.llm | self.json_parser
        self.funnel_chain = self.funnel_prompt | self.llm | self.json_parser

    def extract_keywords(
        self, title: str, description: str = "", content: str = ""
    ) -> list[str]:
        """
        Extract HR-related keywords from content.

        Args:
            title: Content title
            description: Content description/meta description
            content: Content body text (truncated if too long)

        Returns:
            List of up to 3 keywords
        """
        try:
            # Truncate content to avoid token limits
            truncated_content = content[:3000] if content else ""

            result = self.keyword_chain.invoke({
                "title": title or "",
                "description": description or "",
                "content": truncated_content,
            })

            keywords = result.get("keywords", [])
            # Ensure max 3 keywords
            return keywords[:3] if keywords else []

        except Exception as e:
            logger.warning(f"Keyword extraction failed for '{title}': {e}")
            return []

    def classify_category(
        self, title: str, description: str = "", keywords: list[str] = None
    ) -> str:
        """
        Classify content into HR category.

        Args:
            title: Content title
            description: Content description
            keywords: Previously extracted keywords

        Returns:
            Category name (one of CATEGORIES)
        """
        try:
            keywords_str = ", ".join(keywords) if keywords else ""

            result = self.category_chain.invoke({
                "title": title or "",
                "description": description or "",
                "keywords": keywords_str,
            })

            category = result.get("category", "기타")
            # Validate category
            return category if category in CATEGORIES else "기타"

        except Exception as e:
            logger.warning(f"Category classification failed for '{title}': {e}")
            return "기타"

    def classify_funnel_stage(
        self, title: str, description: str = "", category: str = ""
    ) -> str:
        """
        Classify content into funnel stage.

        Args:
            title: Content title
            description: Content description
            category: Content category

        Returns:
            Funnel stage (TOFU, MOFU, or BOFU)
        """
        try:
            result = self.funnel_chain.invoke({
                "title": title or "",
                "description": description or "",
                "category": category or "",
            })

            funnel_stage = result.get("funnel_stage", "TOFU")
            # Validate funnel stage
            return funnel_stage if funnel_stage in FUNNEL_STAGES else "TOFU"

        except Exception as e:
            logger.warning(f"Funnel stage classification failed for '{title}': {e}")
            return "TOFU"

    def process_content(self, content_data: dict) -> dict:
        """
        Process a single content item through the LLM pipeline.
        Extracts keywords and classifies category.
        Note: funnel_stage is now derived from HubSpot campaigns, not LLM.

        Args:
            content_data: Dictionary with title, description, content fields

        Returns:
            Dictionary with keywords and category (topic)
        """
        title = content_data.get("title", "")
        description = content_data.get("meta_description", "") or content_data.get("description", "")
        body = content_data.get("post_body", "") or content_data.get("content", "")

        # Step 1: Extract keywords
        keywords = self.extract_keywords(title, description, body)
        logger.debug(f"Extracted keywords for '{title}': {keywords}")

        # Step 2: Classify category
        category = self.classify_category(title, description, keywords)
        logger.debug(f"Classified category for '{title}': {category}")

        # Note: funnel_stage is derived from campaign names, not LLM

        return {
            "keywords": keywords,
            "tags": json.dumps(keywords, ensure_ascii=False),  # JSON string for DB
            "topic": category,
        }

    def process_batch(
        self, contents: list[dict], progress_callback: callable = None
    ) -> list[dict]:
        """
        Process multiple content items.

        Args:
            contents: List of content dictionaries
            progress_callback: Optional callback(current, total) for progress updates

        Returns:
            List of processed results with content_id and extracted metadata
        """
        results = []
        total = len(contents)

        for i, content in enumerate(contents):
            content_id = content.get("content_id") or content.get("id")

            try:
                processed = self.process_content(content)
                processed["content_id"] = content_id
                results.append(processed)

            except Exception as e:
                logger.error(f"Failed to process content {content_id}: {e}")
                results.append({
                    "content_id": content_id,
                    "keywords": [],
                    "tags": "[]",
                    "topic": "기타",
                    "funnel_stage": "TOFU",
                    "error": str(e),
                })

            if progress_callback:
                progress_callback(i + 1, total)

        return results


def main():
    """Test the LLM processor with sample content."""
    logging.basicConfig(level=logging.INFO)

    processor = ContentLLMProcessor()

    # Sample content for testing
    sample = {
        "title": "2024년 HR 트렌드: MZ세대를 위한 성과관리 혁신",
        "meta_description": "MZ세대 직원들의 성과관리를 위한 새로운 접근법과 OKR 도입 가이드",
        "post_body": """
        최근 기업들은 MZ세대 직원들의 특성을 고려한 새로운 성과관리 방식을 도입하고 있습니다.
        기존의 연간 평가 체계에서 벗어나 분기별 또는 월별 피드백 시스템으로 전환하는 추세입니다.

        OKR(Objectives and Key Results)은 이러한 변화를 주도하는 대표적인 방법론입니다.
        목표 설정의 투명성과 정기적인 체크인을 통해 직원들의 몰입도를 높일 수 있습니다.

        성공적인 OKR 도입을 위해서는 다음 사항을 고려해야 합니다:
        1. 경영진의 적극적인 참여와 지원
        2. 단계적 도입과 시범 운영
        3. 지속적인 교육과 코칭
        """
    }

    print("Processing sample content...")
    result = processor.process_content(sample)

    print(f"\nResults:")
    print(f"  Keywords: {result['keywords']}")
    print(f"  Topic: {result['topic']}")
    print(f"  Funnel Stage: {result['funnel_stage']}")
    print(f"  Tags (JSON): {result['tags']}")


if __name__ == "__main__":
    main()
