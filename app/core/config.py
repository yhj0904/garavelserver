"""
Application Configuration Module

Pydantic Settings를 사용한 환경 변수 및 설정 관리.
.env 파일에서 설정을 자동으로 로드하고 타입 검증을 수행합니다.

Features:
    - 환경별 설정 관리 (개발/스테이징/운영)
    - 자동 타입 검증 및 변환
    - 기본값 설정
    - 환경 변수 우선순위

Usage:
    from app.core.config import settings

    if settings.DEBUG:
        # 개발 모드 로직
        pass
"""
from typing import List, Optional
from pydantic_settings import BaseSettings
from pydantic import Field, validator
import secrets


class Settings(BaseSettings):
    """
    애플리케이션 설정 클래스

    환경 변수와 .env 파일에서 설정을 로드합니다.
    모든 설정은 타입 힌트와 검증이 적용됩니다.

    Sections:
        - Application: 앱 기본 설정
        - Server: 서버 실행 설정
        - Database: PostgreSQL 연결 설정
        - Redis: 캐시 및 세션 스토어
        - JWT: 인증 토큰 설정
        - OAuth: 소셜 로그인 설정
        - OpenAI: AI 서비스 설정
        - MinIO: 파일 스토리지
        - CORS: Cross-Origin 설정
        - Rate Limiting: API 요청 제한
        - CAPTCHA: 보안 인증
    """

    # Application
    APP_NAME: str = Field(default="Garavel Server")
    ENV: str = Field(default="development")
    DEBUG: bool = Field(default=True)
    API_V1_STR: str = Field(default="/api/v1")
    SECRET_KEY: str = Field(default_factory=lambda: secrets.token_urlsafe(32))

    # Server
    HOST: str = Field(default="0.0.0.0")
    PORT: int = Field(default=8000)
    WORKERS: int = Field(default=4)

    # Database
    DATABASE_URL: str = Field(
        default="postgresql+asyncpg://garavel:garavel@localhost:5432/garavel_db"
    )
    DATABASE_POOL_SIZE: int = Field(default=20)
    DATABASE_MAX_OVERFLOW: int = Field(default=10)

    # Redis
    REDIS_URL: str = Field(default="redis://localhost:6379/0")
    REDIS_CACHE_DB: int = Field(default=1)
    REDIS_SESSION_DB: int = Field(default=2)

    # Celery
    CELERY_BROKER_URL: str = Field(default="redis://localhost:6379/3")
    CELERY_RESULT_BACKEND: str = Field(default="redis://localhost:6379/4")

    # JWT
    ACCESS_TOKEN_EXPIRE_MINUTES: int = Field(default=30)
    REFRESH_TOKEN_EXPIRE_DAYS: int = Field(default=7)
    ALGORITHM: str = Field(default="HS256")

    # OAuth
    KAKAO_CLIENT_ID: Optional[str] = Field(default=None)
    KAKAO_CLIENT_SECRET: Optional[str] = Field(default=None)
    KAKAO_REDIRECT_URI: Optional[str] = Field(default=None)

    NAVER_CLIENT_ID: Optional[str] = Field(default=None)
    NAVER_CLIENT_SECRET: Optional[str] = Field(default=None)
    NAVER_REDIRECT_URI: Optional[str] = Field(default=None)

    GOOGLE_CLIENT_ID: Optional[str] = Field(default=None)
    GOOGLE_CLIENT_SECRET: Optional[str] = Field(default=None)
    GOOGLE_REDIRECT_URI: Optional[str] = Field(default=None)

    # OpenAI
    OPENAI_API_KEY: Optional[str] = Field(default=None)
    OPENAI_MODEL: str = Field(default="gpt-4o-mini")
    OPENAI_EMBEDDING_MODEL: str = Field(default="text-embedding-3-small")

    # MinIO/S3
    MINIO_ENDPOINT: str = Field(default="localhost:9000")
    MINIO_ACCESS_KEY: str = Field(default="minioadmin")
    MINIO_SECRET_KEY: str = Field(default="minioadmin")
    MINIO_BUCKET_NAME: str = Field(default="garavel-uploads")
    MINIO_USE_SSL: bool = Field(default=False)

    # CORS
    CORS_ORIGINS: List[str] = Field(
        default=["http://localhost:3000", "http://localhost:5173", "http://localhost:8080"]
    )

    # Rate Limiting
    RATE_LIMIT_PER_MINUTE: int = Field(default=60)
    RATE_LIMIT_PER_HOUR: int = Field(default=1000)

    # CAPTCHA
    CAPTCHA_DIFFICULTY: str = Field(default="medium")
    CAPTCHA_EXPIRY_SECONDS: int = Field(default=300)
    CAPTCHA_MAX_ATTEMPTS: int = Field(default=3)

    @validator("CORS_ORIGINS", pre=True)
    def parse_cors_origins(cls, v):
        if isinstance(v, str):
            return [origin.strip() for origin in v.split(",")]
        return v

    class Config:
        env_file = ".env"
        case_sensitive = True
        extra = "ignore"  # .env 파일의 추가 변수들 무시

    @property
    def is_production(self) -> bool:
        return self.ENV == "production"

    @property
    def is_development(self) -> bool:
        return self.ENV == "development"

settings = Settings()