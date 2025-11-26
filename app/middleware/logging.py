"""
로깅 미들웨어 (Logging Middleware)

이 모듈은 모든 HTTP 요청/응답에 대한 로깅을 담당합니다.

주요 기능:
- Request ID 자동 생성 및 추적
- 요청/응답 시간 측정
- HTTP 메서드, 경로, 상태 코드 로깅
- User ID 자동 추출 (인증된 경우)
- 에러 발생 시 상세 로깅
"""
import time
import uuid
from typing import Callable

from fastapi import Request, Response
from starlette.middleware.base import BaseHTTPMiddleware
from starlette.types import ASGIApp

from app.core.logging import get_logger, log_context, clear_all_log_context

logger = get_logger(__name__)


class RequestLoggingMiddleware(BaseHTTPMiddleware):
    """
    HTTP 요청/응답 로깅 미들웨어

    모든 HTTP 요청에 대해:
    1. 고유한 Request ID 생성
    2. 요청 시작 시간 기록
    3. 요청 처리
    4. 응답 시간 계산 및 로깅
    5. 컨텍스트 정리

    Request ID는 응답 헤더에도 포함되어 클라이언트가 추적할 수 있습니다.
    """

    async def dispatch(
        self, request: Request, call_next: Callable
    ) -> Response:
        """
        요청 처리 및 로깅

        Args:
            request: FastAPI Request 객체
            call_next: 다음 미들웨어/라우터 호출 함수

        Returns:
            Response: HTTP 응답 객체

        Note:
            - Request ID는 X-Request-ID 헤더에서 읽거나 자동 생성
            - 모든 로그는 자동으로 request_id를 포함
            - 에러 발생 시에도 로그 컨텍스트는 정리됨
        """
        # Request ID 생성 또는 기존 ID 사용
        request_id = request.headers.get("X-Request-ID") or str(uuid.uuid4())

        # 로그 컨텍스트에 request_id 추가
        log_context(
            request_id=request_id,
            method=request.method,
            path=request.url.path,
            client_ip=request.client.host if request.client else None,
        )

        # 요청 시작 시간 기록
        start_time = time.time()

        try:
            # 요청 처리
            response = await call_next(request)

            # 응답 시간 계산 (밀리초)
            process_time_ms = (time.time() - start_time) * 1000

            # 성공 로그
            logger.info(
                "http_request_completed",
                status_code=response.status_code,
                process_time_ms=round(process_time_ms, 2),
            )

            # Response 헤더에 Request ID 추가
            response.headers["X-Request-ID"] = request_id
            response.headers["X-Process-Time"] = f"{process_time_ms:.2f}ms"

            return response

        except Exception as exc:
            # 에러 발생 시 로깅
            process_time_ms = (time.time() - start_time) * 1000

            logger.error(
                "http_request_failed",
                error=str(exc),
                error_type=type(exc).__name__,
                process_time_ms=round(process_time_ms, 2),
                exc_info=True,  # 스택 트레이스 포함
            )

            # 에러를 다시 발생시켜 FastAPI의 에러 핸들러가 처리하도록 함
            raise

        finally:
            # 요청 처리 완료 후 컨텍스트 정리
            clear_all_log_context()


class UserContextMiddleware(BaseHTTPMiddleware):
    """
    사용자 컨텍스트 로깅 미들웨어

    인증된 요청의 경우 user_id를 로그 컨텍스트에 자동 추가합니다.
    이를 통해 모든 로그가 사용자를 추적할 수 있습니다.

    Note:
        - RequestLoggingMiddleware 이후에 등록되어야 함
        - request.state.user에 User 객체가 있다고 가정
    """

    async def dispatch(
        self, request: Request, call_next: Callable
    ) -> Response:
        """
        사용자 정보 추출 및 로그 컨텍스트에 추가

        Args:
            request: FastAPI Request 객체
            call_next: 다음 미들웨어/라우터 호출 함수

        Returns:
            Response: HTTP 응답 객체
        """
        # 요청 처리 (의존성 주입에서 user를 설정할 수 있도록)
        response = await call_next(request)

        # 인증된 사용자가 있는 경우 컨텍스트에 추가
        if hasattr(request.state, "user") and request.state.user:
            user = request.state.user
            log_context(
                user_id=str(user.id),
                user_email=user.email,
                user_role=user.role,
            )

        return response
