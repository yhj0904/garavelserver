"""
Base Model Classes and Mixins

이 모듈은 모든 데이터베이스 모델에서 사용되는 기본 클래스와 믹스인을 정의합니다.

Mixins:
- TimeStampMixin: 생성/수정 시간 자동 관리
- UUIDMixin: UUID 기본 키 제공

사용 예시:
    class User(Base, UUIDMixin, TimeStampMixin):
        __tablename__ = "users"
        name = Column(String(100))
"""
from datetime import datetime
from sqlalchemy import Column, DateTime, String
from sqlalchemy.dialects.postgresql import UUID
import uuid

from app.core.database import Base


class TimeStampMixin:
    """
    타임스탬프 믹스인 - 생성 및 수정 시간 자동 관리

    모든 모델에 created_at과 updated_at 필드를 자동으로 추가합니다.
    레코드 생성 시 created_at이 자동 설정되고,
    레코드 수정 시 updated_at이 자동으로 업데이트됩니다.

    Attributes:
        created_at: 레코드 생성 시간 (UTC, timezone-aware)
        updated_at: 레코드 최종 수정 시간 (UTC, timezone-aware)

    """

    # 레코드 생성 시간 (변경 불가)
    created_at = Column(
        DateTime(timezone=True),
        nullable=False,
        default=datetime.utcnow,  # 생성 시 현재 UTC 시간 자동 설정
        comment="레코드 생성 시간 (UTC)"
    )

    # 레코드 최종 수정 시간
    updated_at = Column(
        DateTime(timezone=True),
        nullable=False,
        default=datetime.utcnow,  # 생성 시 현재 UTC 시간 설정
        onupdate=datetime.utcnow,  # 업데이트 시 자동으로 현재 시간으로 변경
        comment="레코드 최종 수정 시간 (UTC)"
    )


class UUIDMixin:
    """
    UUID 기본 키 믹스인

    UUID v4를 사용하여 전역적으로 고유한 식별자를 생성합니다.
    자동 증가 정수 대신 UUID를 사용하면 다음과 같은 장점이 있습니다:
    - 분산 시스템에서 충돌 없는 ID 생성
    - ID 추측 공격 방지
    - 데이터베이스 샤딩 시 유리

    Attributes:
        id: UUID v4 형식의 기본 키

    Example:
        class Order(Base, UUIDMixin):
            __tablename__ = "orders"
            # id 필드가 자동으로 UUID 기본 키로 추가됨

    Note:
        PostgreSQL의 UUID 타입을 사용하며, Python에서는 uuid.UUID 객체로 처리됩니다.
    """

    # UUID v4 기본 키
    id = Column(
        UUID(as_uuid=True),  # Python uuid.UUID 객체로 자동 변환
        primary_key=True,
        default=uuid.uuid4,  # 자동으로 UUID v4 생성
        index=True,  # 검색 성능을 위한 인덱스
        comment="UUID v4 기본 키"
    )