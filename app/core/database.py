"""
Database Configuration and Session Management

SQLAlchemy 2.0 비동기 데이터베이스 설정 및 세션 관리.
PostgreSQL with pgvector extension을 사용합니다.

Features:
    - 비동기 데이터베이스 연결
    - 커넥션 풀링
    - 자동 세션 관리
    - 트랜잭션 관리

Usage:
    async def get_users():
        async with AsyncSessionLocal() as session:
            result = await session.execute(select(User))
            return result.scalars().all()
"""
from typing import AsyncGenerator
from sqlalchemy.ext.asyncio import AsyncSession, create_async_engine, async_sessionmaker
from sqlalchemy.orm import declarative_base
from sqlalchemy.pool import NullPool

from app.core.config import settings

# 비동기 엔진 생성
# PostgreSQL과의 비동기 연결을 관리하는 엔진
if settings.is_development:
    # 개발 환경: NullPool 사용 (커넥션 이슈 방지)
    engine = create_async_engine(
        settings.DATABASE_URL,
        echo=settings.DEBUG,
        poolclass=NullPool,
    )
else:
    # 운영 환경: 표준 풀 사용
    engine = create_async_engine(
        settings.DATABASE_URL,
        echo=settings.DEBUG,
        pool_size=settings.DATABASE_POOL_SIZE,
        max_overflow=settings.DATABASE_MAX_OVERFLOW,
        pool_pre_ping=True,
    )

# 비동기 세션 팩토리 생성
# 데이터베이스 세션을 생성하는 팩토리
AsyncSessionLocal = async_sessionmaker(
    engine,
    class_=AsyncSession,
    expire_on_commit=False,  # 커밋 후에도 객체 속성 접근 가능
    autocommit=False,  # 수동 커밋 (명시적 트랜잭션 관리)
    autoflush=False,  # 수동 플러시 (성능 최적화)
)

# 선언적 베이스 클래스
# 모든 모델이 상속받는 기본 클래스
Base = declarative_base()


async def get_db() -> AsyncGenerator[AsyncSession, None]:
    """
    데이터베이스 세션 의존성 주입 함수

    FastAPI 라우터에서 Depends(get_db)로 사용합니다.
    자동으로 세션을 생성하고 트랜잭션을 관리합니다.

    Yields:
        AsyncSession: 비동기 데이터베이스 세션
    Note:
        - 성공 시 자동 커밋
        - 예외 발생 시 자동 롤백
        - 세션 자동 종료
    """
    async with AsyncSessionLocal() as session:
        try:
            yield session
            await session.commit()  # 성공 시 커밋
        except Exception:
            await session.rollback()  # 실패 시 롤백
            raise
        finally:
            await session.close()  # 세션 종료


async def init_db():
    """
    데이터베이스 초기화 함수

    모든 테이블을 생성합니다.
    개발 환경에서 애플리케이션 시작 시 실행됩니다.

    Note:
        운영 환경에서는 Alembic 마이그레이션을 사용해야 합니다.
    """
    async with engine.begin() as conn:
        # 모든 모델 import (테이블 등록을 위해)
        from app.models import user, booking, branch, staff

        # 테이블 생성 (이미 존재하면 무시)
        await conn.run_sync(Base.metadata.create_all)