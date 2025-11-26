"""
구조화된 로깅 설정 (Structured Logging)

이 모듈은 structlog을 사용하여 JSON 형식의 구조화된 로그를 생성합니다.
모든 로그는 컨텍스트 정보(request_id, user_id 등)를 포함하여 추적 가능성을 향상시킵니다.

주요 기능:
- JSON 로그 포맷 (프로덕션)
- 컬러 출력 (개발 환경)
- Request ID 자동 추적
- User ID 컨텍스트 추가
- 에러 스택 트레이스 자동 포함
"""
import logging
import sys
from typing import Any, Dict

import structlog
from structlog.types import EventDict, Processor

from app.core.config import settings


def add_app_context(logger: Any, method_name: str, event_dict: EventDict) -> EventDict:
    """
    애플리케이션 컨텍스트 정보를 로그에 추가

    Args:
        logger: 로거 인스턴스
        method_name: 호출된 메서드 이름
        event_dict: 이벤트 딕셔너리

    Returns:
        EventDict: 컨텍스트가 추가된 이벤트 딕셔너리
    """
    event_dict["app"] = settings.APP_NAME
    event_dict["env"] = settings.ENV
    return event_dict


def configure_logging() -> None:
    """
    애플리케이션 전역 로깅 설정

    개발 환경:
    - 컬러 출력으로 가독성 향상
    - 예쁜 포맷 (ConsoleRenderer)

    프로덕션 환경:
    - JSON 형식 출력 (로그 집계 시스템과 통합)
    - 타임스탬프, 로그 레벨, 컨텍스트 자동 포함

    공통 프로세서:
    - 타임스탬프 추가 (ISO 8601 형식)
    - 로그 레벨 추가
    - 스택 정보 추가 (에러 발생 시)
    - 예외 정보 자동 포맷팅
    """

    # 공통 프로세서 체인
    shared_processors: list[Processor] = [
        # 표준 라이브러리 로깅과 통합
        structlog.stdlib.add_log_level,
        structlog.stdlib.add_logger_name,

        # 컨텍스트 관리
        structlog.contextvars.merge_contextvars,

        # 애플리케이션 컨텍스트 추가
        add_app_context,

        # 타임스탬프 추가 (ISO 8601)
        structlog.processors.TimeStamper(fmt="iso"),

        # 스택 정보 추가 (에러 발생 시)
        structlog.processors.StackInfoRenderer(),

        # 예외 정보 포맷팅
        structlog.processors.format_exc_info,

        # Unicode 디코딩 에러 처리
        structlog.processors.UnicodeDecoder(),
    ]

    # 환경별 렌더러 설정
    if settings.is_development:
        # 개발 환경: 컬러 콘솔 출력
        renderer = structlog.dev.ConsoleRenderer(colors=True)
    else:
        # 프로덕션: JSON 출력
        renderer = structlog.processors.JSONRenderer()

    # structlog 설정
    structlog.configure(
        processors=shared_processors + [
            # 표준 라이브러리 로깅과 연동
            structlog.stdlib.ProcessorFormatter.wrap_for_formatter,
        ],
        # 로거 팩토리 설정 (표준 라이브러리 logging 사용)
        logger_factory=structlog.stdlib.LoggerFactory(),
        # 컨텍스트 클래스 설정
        context_class=dict,
        # 캐시 로거 호출 (성능 향상)
        cache_logger_on_first_use=True,
    )

    # 표준 라이브러리 logging 설정
    formatter = structlog.stdlib.ProcessorFormatter(
        foreign_pre_chain=shared_processors,
        processors=[
            structlog.stdlib.ProcessorFormatter.remove_processors_meta,
            renderer,
        ],
    )

    # 콘솔 핸들러 설정
    handler = logging.StreamHandler(sys.stdout)
    handler.setFormatter(formatter)

    # 루트 로거 설정
    root_logger = logging.getLogger()
    root_logger.addHandler(handler)
    root_logger.setLevel(
        logging.DEBUG if settings.DEBUG else logging.INFO
    )

    # 외부 라이브러리 로그 레벨 조정 (노이즈 감소)
    logging.getLogger("uvicorn.access").setLevel(logging.WARNING)
    logging.getLogger("uvicorn.error").setLevel(logging.INFO)
    logging.getLogger("sqlalchemy.engine").setLevel(
        logging.INFO if settings.DEBUG else logging.WARNING
    )


def get_logger(name: str | None = None) -> structlog.stdlib.BoundLogger:
    """
    구조화된 로거 인스턴스 생성

    Args:
        name: 로거 이름 (모듈명 권장)

    Returns:
        BoundLogger: 구조화된 로거 인스턴스

    Example:
        >>> logger = get_logger(__name__)
        >>> logger.info("user_login", user_id="123", ip="192.168.1.1")
        >>> logger.error("database_error", error="Connection timeout", retry_count=3)
    """
    return structlog.get_logger(name)


def log_context(**kwargs: Any) -> None:
    """
    현재 컨텍스트에 로그 정보 추가

    이 함수로 추가된 정보는 이후 모든 로그에 자동으로 포함됩니다.
    주로 request_id, user_id 등을 추가할 때 사용합니다.

    Args:
        **kwargs: 추가할 컨텍스트 키-값 쌍

    Example:
        >>> log_context(request_id="abc-123", user_id="user-456")
        >>> logger.info("processing_request")
        # 출력: {"event": "processing_request", "request_id": "abc-123", "user_id": "user-456", ...}
    """
    structlog.contextvars.bind_contextvars(**kwargs)


def clear_log_context(*args: str) -> None:
    """
    컨텍스트에서 특정 키 제거

    Args:
        *args: 제거할 키 이름들

    Example:
        >>> clear_log_context("request_id", "user_id")
    """
    structlog.contextvars.unbind_contextvars(*args)


def clear_all_log_context() -> None:
    """
    모든 컨텍스트 정보 제거

    주로 요청 처리 완료 후 정리할 때 사용합니다.
    """
    structlog.contextvars.clear_contextvars()
