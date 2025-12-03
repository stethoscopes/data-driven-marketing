"""
Pipeline ID → Label 매퍼

HubSpot Pipeline ID를 사람이 읽기 쉬운 라벨로 변환합니다.
"""

from typing import Optional


# HubSpot Pipeline 매핑
PIPELINE_MAP = {
    "default": "[inHR+] New Sales",
    "117584684": "[SK] 신규마케팅팀",
    "123680024": "[SK] 공공사업팀",
    "61325395": "[JOBDA] Concierge Service",
    "64402546": "[JOBDA] Customer Sales Stage",
    "65728430": "[JOBDA] Public Sales Stage",
    "72923805": "[JOBDA] 마케팅_인바운드 Deal",
    "24315402": "23상_IN 신규(JOBDA)",
    "9610094": "[재계약]inHR Deals",
    "47848093": "[마케팅]inHR Deals",
    "31273369": "고객사 완검화 대시보드(23년2분기)",
    "31292586": "신규 고객화 대시보드(23년 2분기)",
    "26783387": "잡다 베이직(신규)",
    "26643285": "잡다 베이직(CX)",
    "706217367": "[SK] 고가사업팀",
    "114847038": "[고객가치] 재계약",
    "705358120": "[SK] 신규사업팀",
    "706444707": "[SK] 공공사업팀_New",
    "717188678": "[SK]온라인마케팅팀",
    "1130313440": "2025하_신규사업팀_채용",
    "60746068": "[JOBDA] New Sales",
    "1140618992": "career site",
    "1193545406": "[JOBDA] Concierge Site",
    "1369009870": "SK퍼스트무버_신규",
    "679795738": "[SK] 인바운드",
    "687514121": "[마케팅기획실]ATS_PRIME무료보급",
    "701788431": "[MBM] 25년 실무자대상",
}


def map_pipeline(pipeline_id: Optional[str]) -> Optional[str]:
    """
    Pipeline ID를 라벨로 변환합니다.

    Args:
        pipeline_id: HubSpot pipeline ID

    Returns:
        매핑된 라벨 또는 원본 ID (매핑이 없는 경우)
    """
    if not pipeline_id:
        return None

    return PIPELINE_MAP.get(pipeline_id, pipeline_id)


def get_all_pipelines() -> dict:
    """현재 정의된 모든 pipeline 매핑을 반환합니다."""
    return PIPELINE_MAP.copy()
