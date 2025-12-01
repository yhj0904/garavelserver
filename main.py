"""
Garavel Server - Main Application

AI 기반 예약 시스템 및 이미지 분석 서비스를 제공하는 FastAPI 웹 서버입니다.

주요 기능:
- AI CAPTCHA: OCR, 이미지 세그멘테이션, NLP 기반 보안 인증
- 네일 AR: MediaPipe 기반 손 인식 및 네일 시뮬레이션
- 배송량 예측: YOLOv8 + MiDaS 기반 박스 부피 계산
- LLM 챗봇: Function calling 기반 자연어 예약 시스템
- 다중 테넌트 예약: 사용자/지점 관리자/마스터 관리자 권한 관리
"""
from contextlib import asynccontextmanager
from typing import Dict, Any
from fastapi import FastAPI, HTTPException, status
from fastapi.middleware.cors import CORSMiddleware
from fastapi.middleware.trustedhost import TrustedHostMiddleware
from fastapi.responses import JSONResponse
import logging

from app.core.config import settings
from app.core.database import engine, Base
from app.core.redis import redis_manager
from app.core.logging import configure_logging, get_logger

# 구조화된 로깅 설정
configure_logging()
logger = get_logger(__name__)


@asynccontextmanager
async def lifespan(app: FastAPI):
    """
    애플리케이션 생명주기 이벤트 관리

    시작 시:
    - Redis 연결 초기화
    - 개발 환경에서 데이터베이스 테이블 자동 생성

    종료 시:
    - Redis 연결 종료
    - 데이터베이스 연결 풀 정리
    """
    # 애플리케이션 시작 시
    logger.info(f"Starting {settings.APP_NAME}...")
    logger.info(f"Environment: {settings.ENV}")
    logger.info(f"Debug mode: {settings.DEBUG}")

    # Redis 연결 초기화
    try:
        await redis_manager.init()
        logger.info("Redis connected successfully")
    except Exception as e:
        logger.error(f"Failed to connect to Redis: {e}")
        # Redis는 필수는 아니므로 계속 진행

    # 개발 환경에서만 데이터베이스 테이블 자동 생성
    if settings.is_development:
        async with engine.begin() as conn:
            # 모든 모델을 import하여 테이블이 등록되도록 함
            from app.models import (
                User, Branch, Staff, Booking,
                Review, Favorite, Notification, Inventory, Inquiry,
                Board, BoardComment, BoardLike
            )
            await conn.run_sync(Base.metadata.create_all)
            logger.info("Database tables created/verified")

    yield

    # 애플리케이션 종료 시
    logger.info("Shutting down application...")
    await redis_manager.close()
    await engine.dispose()


# FastAPI 애플리케이션 생성
app = FastAPI(
    title=settings.APP_NAME,
    description="""
    ## 🚀 Garavel Server API

    AI 기반 예약 시스템 및 이미지 분석 서비스를 제공하는 RESTful API 서버입니다.

    ### 주요 기능

    #### 🔐 인증 및 보안
    - JWT 기반 인증
    - OAuth 2.0 (Kakao, Naver, Google)
    - AI CAPTCHA 시스템

    #### 📅 예약 시스템
    - 실시간 예약 관리
    - 지점별/직원별 스케줄 관리
    - 자동 알림 (SMS, 카카오톡)

    #### 🤖 AI 서비스
    - LLM 기반 챗봇 (자연어 예약)
    - 네일 AR 시뮬레이션
    - 배송 부피 자동 계산

    #### 👥 사용자 관리
    - 다중 테넌트 지원
    - 역할 기반 접근 제어 (RBAC)
    - 회원 등급 시스템

    ### 기술 스택
    - **Framework**: FastAPI 0.121.3
    - **Database**: PostgreSQL 16 with pgvector
    - **Cache**: Redis
    - **ML/AI**: PyTorch, YOLOv8, MediaPipe, OpenAI GPT-4
    - **Task Queue**: Celery

    ### API 문서
    - **Swagger UI**: `/docs`
    - **ReDoc**: `/redoc`
    """,
    version="1.0.0",
    docs_url="/docs" if settings.DEBUG else None,
    redoc_url="/redoc" if settings.DEBUG else None,
    lifespan=lifespan,
    openapi_tags=[
        {
            "name": "health",
            "description": "헬스체크 및 시스템 상태 확인"
        },
        {
            "name": "auth",
            "description": "인증 및 권한 관리"
        },
        {
            "name": "users",
            "description": "사용자 관리"
        },
        {
            "name": "bookings",
            "description": "예약 관리"
        },
        {
            "name": "branches",
            "description": "지점 관리"
        },
        {
            "name": "staff",
            "description": "직원 관리"
        },
        {
            "name": "reviews",
            "description": "리뷰 및 평점 관리"
        },
        {
            "name": "favorites",
            "description": "즐겨찾기 관리 (지점, 직원, 서비스)"
        },
        {
            "name": "notifications",
            "description": "알림 관리 (푸시, SMS, 이메일)"
        },
        {
            "name": "inventory",
            "description": "재고 관리 (네일 폴리쉬, 장비, 차량 등)"
        },
        {
            "name": "admin",
            "description": "관리자 전용 기능 (예약 승인/거절, 통계, 달력)"
        },
        {
            "name": "inquiries",
            "description": "고객 문의 관리 (QnA, 1:1 문의)"
        },
        {
            "name": "captcha",
            "description": "AI CAPTCHA (OCR, 이미지 세그멘테이션, NLP)"
        },
        {
            "name": "ai",
            "description": "AI 서비스 (네일 AR, 배송량 예측 등)"
        },
        {
            "name": "chat",
            "description": "실시간 채팅 및 LLM 챗봇"
        },
        {
            "name": "boards",
            "description": "게시판 및 커뮤니티 (공지, 갤러리, 자유게시판, 댓글)"
        }
    ]
)

# Add CORS middleware
app.add_middleware(
    CORSMiddleware,
    allow_origins=settings.CORS_ORIGINS,
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)

# Add Trusted Host middleware (security)
if settings.is_production:
    app.add_middleware(
        TrustedHostMiddleware,
        allowed_hosts=["*.garavel.com", "garavel.com"]
    )

# Add Logging middleware (Request ID tracking)
from app.middleware import RequestLoggingMiddleware, UserContextMiddleware
app.add_middleware(RequestLoggingMiddleware)
app.add_middleware(UserContextMiddleware)


# Root endpoint
@app.get(
    "/",
    summary="루트 엔드포인트",
    description="API 서버의 기본 정보를 반환합니다.",
    response_description="서버 상태 정보",
    tags=["health"],
    response_model=Dict[str, Any]
)
async def root():
    """
    루트 엔드포인트 - API 서버 기본 정보 제공

    Returns:
        dict: 서버 이름, 버전, 상태, 환경, API 문서 URL 포함

    Example Response:
        {
            "name": "Garavel Server",
            "version": "1.0.0",
            "status": "running",
            "environment": "development",
            "api_docs": "/docs"
        }
    """
    return {
        "name": settings.APP_NAME,
        "version": "1.0.0",
        "status": "running",
        "environment": settings.ENV,
        "api_docs": "/docs" if settings.DEBUG else None
    }


# Health check endpoint
@app.get(
    "/health",
    summary="헬스체크",
    description="""
    서버 및 연결된 서비스들의 상태를 확인합니다.

    모니터링 시스템에서 사용되며, 다음 항목들을 체크합니다:
    - PostgreSQL 데이터베이스 연결 상태
    - Redis 캐시 서버 연결 상태

    모든 서비스가 정상일 때 "healthy", 일부 서비스에 문제가 있으면 "degraded" 상태를 반환합니다.
    """,
    response_description="헬스체크 결과",
    tags=["health"],
    response_model=Dict[str, str]
)
async def health_check():
    """
    헬스체크 엔드포인트 - 시스템 상태 모니터링

    Returns:
        dict: 각 서비스의 연결 상태 정보

    Example Response:
        {
            "status": "healthy",
            "service": "Garavel Server",
            "environment": "production",
            "database": "connected",
            "redis": "connected"
        }
    """
    # 기본 상태 정보 설정
    health_status = {
        "status": "healthy",
        "service": settings.APP_NAME,
        "environment": settings.ENV
    }

    # PostgreSQL 데이터베이스 연결 확인
    try:
        async with engine.begin() as conn:
            await conn.execute("SELECT 1")
        health_status["database"] = "connected"
    except Exception as e:
        # 데이터베이스 연결 실패 시 상태를 degraded로 변경
        health_status["database"] = f"error: {str(e)}"
        health_status["status"] = "degraded"

    # Redis 캐시 서버 연결 확인
    try:
        redis = await redis_manager.get_redis()
        await redis.ping()
        health_status["redis"] = "connected"
    except Exception as e:
        # Redis 연결 실패 시 상태를 degraded로 변경
        health_status["redis"] = f"error: {str(e)}"
        health_status["status"] = "degraded"

    return health_status


# Include API routers
from app.api.v1 import auth, booking, branch, staff, captcha, review, favorite, notification, inventory, admin_booking, inquiry, board

# 인증 라우터 등록
app.include_router(
    auth.router,
    prefix=f"{settings.API_V1_STR}/auth",
    tags=["auth"]
)

# 예약 라우터 등록
app.include_router(
    booking.router,
    prefix=f"{settings.API_V1_STR}/bookings",
    tags=["bookings"]
)

# 지점 라우터 등록
app.include_router(
    branch.router,
    prefix=f"{settings.API_V1_STR}/branches",
    tags=["branches"]
)

# 직원 라우터 등록
app.include_router(
    staff.router,
    prefix=f"{settings.API_V1_STR}/staff",
    tags=["staff"]
)

# CAPTCHA 라우터 등록
app.include_router(
    captcha.router,
    prefix=f"{settings.API_V1_STR}/captcha",
    tags=["captcha"]
)

# 리뷰 라우터 등록
app.include_router(
    review.router,
    prefix=f"{settings.API_V1_STR}/reviews",
    tags=["reviews"]
)

# 즐겨찾기 라우터 등록
app.include_router(
    favorite.router,
    prefix=f"{settings.API_V1_STR}/favorites",
    tags=["favorites"]
)

# 알림 라우터 등록
app.include_router(
    notification.router,
    prefix=f"{settings.API_V1_STR}/notifications",
    tags=["notifications"]
)

# 재고 라우터 등록
app.include_router(
    inventory.router,
    prefix=f"{settings.API_V1_STR}/inventory",
    tags=["inventory"]
)

# 관리자 예약 관리 라우터 등록
app.include_router(
    admin_booking.router,
    prefix=f"{settings.API_V1_STR}/admin/bookings",
    tags=["admin"]
)

# 문의 라우터 등록
app.include_router(
    inquiry.router,
    prefix=f"{settings.API_V1_STR}/inquiries",
    tags=["inquiries"]
)

# 게시판 라우터 등록
app.include_router(
    board.router,
    prefix=f"{settings.API_V1_STR}/boards",
    tags=["boards"]
)


# Error handlers
@app.exception_handler(404)
async def not_found_handler(request, exc):
    """
    404 에러 핸들러 - 요청한 리소스를 찾을 수 없을 때

    Args:
        request: FastAPI Request 객체
        exc: HTTPException 예외 객체

    Returns:
        dict: 에러 정보를 포함한 응답

    Note:
        - 존재하지 않는 엔드포인트 접근 시 자동 호출
        - 사용자 친화적인 에러 메시지 반환
    """
    return {
        "error": "Not Found",
        "message": f"The requested URL {request.url.path} was not found on this server.",
        "status_code": 404
    }


@app.exception_handler(500)
async def internal_error_handler(request, exc):
    """
    500 에러 핸들러 - 서버 내부 오류 발생 시

    Args:
        request: FastAPI Request 객체
        exc: Exception 예외 객체

    Returns:
        dict: 에러 정보를 포함한 응답

    Note:
        - 예상치 못한 서버 오류 발생 시 자동 호출
        - 상세 에러 내용은 로그에만 기록하고 클라이언트에는 일반 메시지 반환
        - 보안을 위해 내부 에러 상세 정보는 노출하지 않음
    """
    # 에러 로깅 (운영팀 모니터링용)
    logger.error(f"Internal server error: {exc}")

    # 클라이언트에게는 일반적인 에러 메시지만 반환
    return {
        "error": "Internal Server Error",
        "message": "An internal server error occurred. Please try again later.",
        "status_code": 500
    }


if __name__ == "__main__":
    """
    개발 환경에서 직접 실행 시 Uvicorn 서버 구동

    개발: python main.py (자동 리로드 활성화)
    운영: gunicorn 또는 uvicorn 명령어 사용 권장
    """
    import uvicorn

    # Uvicorn ASGI 서버 실행
    uvicorn.run(
        "main:app",  # 모듈:애플리케이션 객체
        host=settings.HOST,  # 바인딩 호스트 (0.0.0.0 또는 127.0.0.1)
        port=settings.PORT,  # 포트 번호 (기본: 8000)
        reload=settings.DEBUG,  # 개발 모드에서만 자동 리로드 활성화
        workers=1 if settings.DEBUG else settings.WORKERS  # 워커 프로세스 수
    )
