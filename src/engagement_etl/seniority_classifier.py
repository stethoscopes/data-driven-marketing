"""
Job Title Seniority Classifier
Classifies job titles into seniority levels based on Korean and English patterns.
"""

import re
from typing import Optional


# Seniority levels in order of precedence
SENIORITY_LEVELS = ["C-Level", "VP", "Director", "Manager", "Staff"]

# Patterns for each seniority level (checked in order)
SENIORITY_PATTERNS = {
    "C-Level": [
        # English C-suite titles
        r"\bCEO\b",
        r"\bCOO\b",
        r"\bCFO\b",
        r"\bCTO\b",
        r"\bCMO\b",
        r"\bCHRO\b",
        r"\bCIO\b",
        r"\bChief\b",
        # Korean C-suite titles
        r"대표이사",
        r"대표$",  # 대표 at end of string
        r"^대표",  # 대표 at start
        r"^사장$",  # Exact match for 사장 (not 부사장)
        r"회장",
    ],
    "VP": [
        # English VP titles
        r"\bVP\b",
        r"Vice\s*President",
        r"Executive\s*Vice",
        # Korean VP titles
        r"부사장",
        r"전무",
        r"상무이사",
        r"상무$",
        r"^상무",
    ],
    "Director": [
        # English Director titles
        r"\bDirector\b",
        r"\bHead\s+of\b",
        # Korean Director titles
        r"이사$",
        r"^이사",
        r"본부장",
        r"센터장",
        r"실장",
        r"소장",
    ],
    "Manager": [
        # English Manager titles
        r"\bManager\b",
        r"\bHead\b",
        r"\bLead\b",
        r"\bLeader\b",
        r"\bSupervisor\b",
        r"\bPM\b",
        # Korean Manager titles (by seniority)
        r"부장",
        r"차장",
        r"과장",
        r"팀장",
        r"파트장",
        r"그룹장",
        r"매니저",
        r"리더",
        r"수석",
        r"책임",
        r"선임",
        r"프로",
    ],
    "Staff": [
        # English Staff titles
        r"\bSpecialist\b",
        r"\bAnalyst\b",
        r"\bAssociate\b",
        r"\bCoordinator\b",
        r"\bAssistant\b",
        r"\bIntern\b",
        r"\bExecutive\b",
        r"\bOfficer\b",
        # Korean Staff titles
        r"대리",
        r"주임",
        r"사원",
        r"담당자",
        r"담당$",
        r"인사담당",
        r"채용담당",
        r"연구원",
        r"행정원",
        r"인턴",
        r"팀원",
        r"직원",
        r"컨설턴트",
        r"계장",
    ],
}


def classify_seniority(job_title: Optional[str]) -> str:
    """
    Classify a job title into a seniority level.

    Args:
        job_title: The job title string to classify

    Returns:
        Seniority level: "C-Level", "VP", "Director", "Manager", "Staff", or "Unknown"
    """
    if not job_title or not job_title.strip():
        return "Unknown"

    title = job_title.strip()

    # Check each seniority level in order of precedence
    for level in SENIORITY_LEVELS:
        patterns = SENIORITY_PATTERNS.get(level, [])
        for pattern in patterns:
            if re.search(pattern, title, re.IGNORECASE):
                return level

    return "Unknown"


def classify_seniority_batch(job_titles: list[Optional[str]]) -> list[str]:
    """
    Classify multiple job titles.

    Args:
        job_titles: List of job title strings

    Returns:
        List of seniority levels
    """
    return [classify_seniority(title) for title in job_titles]


# Test cases
if __name__ == "__main__":
    test_titles = [
        # C-Level
        ("CEO", "C-Level"),
        ("대표이사", "C-Level"),
        ("대표", "C-Level"),
        ("Chief HR Officer", "C-Level"),
        # VP
        ("부사장", "VP"),
        ("상무", "VP"),
        ("전무", "VP"),
        ("VP of Sales", "VP"),
        # Director
        ("이사", "Director"),
        ("본부장", "Director"),
        ("센터장", "Director"),
        ("Director of Engineering", "Director"),
        # Manager
        ("팀장", "Manager"),
        ("부장", "Manager"),
        ("차장", "Manager"),
        ("과장", "Manager"),
        ("매니저", "Manager"),
        ("HR Manager", "Manager"),
        ("책임매니저", "Manager"),
        ("선임", "Manager"),
        # Staff
        ("대리", "Staff"),
        ("주임", "Staff"),
        ("사원", "Staff"),
        ("인사담당자", "Staff"),
        ("연구원", "Staff"),
        ("인턴", "Staff"),
        # Unknown
        ("", "Unknown"),
        (None, "Unknown"),
        ("-", "Unknown"),
        ("없음", "Unknown"),
    ]

    print("Testing seniority classifier...")
    print("-" * 60)

    passed = 0
    failed = 0

    for title, expected in test_titles:
        result = classify_seniority(title)
        status = "PASS" if result == expected else "FAIL"
        if result == expected:
            passed += 1
        else:
            failed += 1
        print(f"{status}: '{title}' -> {result} (expected: {expected})")

    print("-" * 60)
    print(f"Results: {passed} passed, {failed} failed")
