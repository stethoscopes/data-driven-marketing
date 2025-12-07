"""
ETL Error Logger

동기화 실패 레코드를 파일로 로깅합니다.
수동 retry를 위해 JSON 형식으로 저장합니다.

Usage:
    from src.engagement_etl.error_logger import ETLErrorLogger

    error_logger = ETLErrorLogger("sales_activities_sync")
    error_logger.log_error("sales_calls", record_data, error_message)
    error_logger.close()  # 파일 저장
"""

import os
import json
import logging
from datetime import datetime
from pathlib import Path
from typing import Optional

logger = logging.getLogger(__name__)


class ETLErrorLogger:
    """ETL 실패 레코드 로거"""

    def __init__(self, job_name: str, log_dir: str = None):
        """
        에러 로거 초기화

        Args:
            job_name: ETL 작업명 (파일명에 사용)
            log_dir: 로그 디렉토리 (기본: logs/etl_errors)
        """
        self.job_name = job_name
        self.start_time = datetime.now()
        self.errors = []

        # 로그 디렉토리 설정
        if log_dir:
            self.log_dir = Path(log_dir)
        else:
            project_root = Path(__file__).parent.parent.parent
            self.log_dir = project_root / "logs" / "etl_errors"

        self.log_dir.mkdir(parents=True, exist_ok=True)

        # 파일명: {job_name}_{timestamp}.json
        timestamp = self.start_time.strftime("%Y%m%d_%H%M%S")
        self.log_file = self.log_dir / f"{job_name}_{timestamp}.json"

    def log_error(
        self,
        table_name: str,
        record_data: dict,
        error_message: str,
        record_id: str = None
    ) -> None:
        """
        실패 레코드 로깅

        Args:
            table_name: 대상 테이블명
            record_data: 실패한 레코드 데이터
            error_message: 에러 메시지
            record_id: 레코드 ID (없으면 자동 추출 시도)
        """
        # record_id 자동 추출
        if not record_id:
            for key in ["call_id", "meeting_id", "note_id", "email_id", "deal_id", "lead_id"]:
                if key in record_data:
                    record_id = str(record_data[key])
                    break

        error_entry = {
            "timestamp": datetime.now().isoformat(),
            "table": table_name,
            "record_id": record_id,
            "error": error_message,
            "data": record_data,
        }

        self.errors.append(error_entry)

        # 콘솔에도 로깅
        logger.warning(f"[{table_name}] Failed record {record_id}: {error_message}")

    def get_error_count(self) -> int:
        """에러 건수 반환"""
        return len(self.errors)

    def get_errors_by_table(self) -> dict:
        """테이블별 에러 건수 반환"""
        counts = {}
        for error in self.errors:
            table = error["table"]
            counts[table] = counts.get(table, 0) + 1
        return counts

    def save(self) -> Optional[str]:
        """
        에러 로그 파일 저장

        Returns:
            저장된 파일 경로 또는 None (에러 없는 경우)
        """
        if not self.errors:
            logger.info("No errors to save")
            return None

        report = {
            "job_name": self.job_name,
            "start_time": self.start_time.isoformat(),
            "end_time": datetime.now().isoformat(),
            "total_errors": len(self.errors),
            "errors_by_table": self.get_errors_by_table(),
            "errors": self.errors,
        }

        with open(self.log_file, "w", encoding="utf-8") as f:
            json.dump(report, f, ensure_ascii=False, indent=2, default=str)

        logger.info(f"Error log saved: {self.log_file}")
        logger.info(f"Total errors: {len(self.errors)}")
        for table, count in self.get_errors_by_table().items():
            logger.info(f"  - {table}: {count}")

        return str(self.log_file)

    def close(self) -> Optional[str]:
        """save()의 별칭"""
        return self.save()

    def __enter__(self):
        return self

    def __exit__(self, exc_type, exc_val, exc_tb):
        self.save()


def load_error_log(file_path: str) -> dict:
    """
    에러 로그 파일 로드

    Args:
        file_path: 에러 로그 파일 경로

    Returns:
        에러 로그 딕셔너리
    """
    with open(file_path, "r", encoding="utf-8") as f:
        return json.load(f)


def get_failed_records(file_path: str, table_name: str = None) -> list[dict]:
    """
    에러 로그에서 실패 레코드 추출

    Args:
        file_path: 에러 로그 파일 경로
        table_name: 특정 테이블만 필터링 (선택)

    Returns:
        실패 레코드 데이터 리스트
    """
    log = load_error_log(file_path)
    errors = log.get("errors", [])

    if table_name:
        errors = [e for e in errors if e["table"] == table_name]

    return [e["data"] for e in errors]
