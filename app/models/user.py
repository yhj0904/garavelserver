"""
User Model and Related Enumerations

사용자 관리를 위한 데이터베이스 모델 및 관련 열거형 정의.

Classes:
    UserRole: 사용자 역할 열거형 (일반 사용자, 지점 관리자, 마스터 관리자)
    MembershipLevel: 회원 등급 열거형 (Basic ~ VIP)
    User: 사용자 정보 모델

Features:
    - JWT 기반 인증 및 OAuth 2.0 소셜 로그인 지원
    - 역할 기반 접근 제어 (RBAC)
    - 회원 등급 시스템
    - 소프트 삭제 (Soft Delete) 지원
"""
from sqlalchemy import Column, String, Boolean, Enum, DateTime, JSON
from sqlalchemy.orm import relationship
import enum

from app.core.database import Base
from app.models.base import UUIDMixin, TimeStampMixin


class UserRole(str, enum.Enum):
    """
    사용자 역할 열거형

    시스템 내 사용자의 권한 레벨을 정의합니다.

    Roles:
        USER: 일반 사용자 (예약, 리뷰 작성 가능)
        BRANCH_ADMIN: 지점 관리자 (지점 운영, 직원 관리)
        MASTER_ADMIN: 마스터 관리자 (전체 시스템 관리)

    Example:
        if user.role == UserRole.MASTER_ADMIN:
            # 마스터 관리자만 접근 가능한 기능
            pass
    """
    USER = "user"  # 일반 사용자
    BRANCH_ADMIN = "branch_admin"  # 지점 관리자
    MASTER_ADMIN = "master_admin"  # 마스터 관리자


class MembershipLevel(str, enum.Enum):
    """
    회원 등급 열거형

    사용자의 멤버십 등급을 정의합니다.
    등급에 따라 할인율, 포인트 적립률 등의 혜택이 차등 적용됩니다.

    Levels:
        BASIC: 기본 회원
        SILVER: 실버 회원 (누적 10회 이상)
        GOLD: 골드 회원 (누적 30회 이상)
        PLATINUM: 플래티넘 회원 (누적 50회 이상)
        VIP: VIP 회원 (특별 초대)

    Benefits:
        - 등급별 할인율: Basic(0%) ~ VIP(20%)
        - 포인트 적립률: Basic(1%) ~ VIP(5%)
        - 우선 예약권: Platinum 이상
    """
    BASIC = "basic"  # 기본 회원
    SILVER = "silver"  # 실버 회원
    GOLD = "gold"  # 골드 회원
    PLATINUM = "platinum"  # 플래티넘 회원
    VIP = "vip"  # VIP 회원


class User(Base, UUIDMixin, TimeStampMixin):
    """
    사용자 모델

    시스템의 모든 사용자 정보를 관리합니다.
    일반 사용자, 지점 관리자, 마스터 관리자를 모두 포함합니다.

    Attributes:
        email: 이메일 주소 (로그인 ID, 고유값)
        phone: 전화번호 (SMS 인증, 알림용)
        password_hash: 암호화된 비밀번호 (bcrypt)
        name: 실명
        nickname: 닉네임 (리뷰 등 공개 표시용)
        role: 사용자 역할
        membership_level: 회원 등급
        oauth_provider: OAuth 제공자 (kakao, naver, google)
        is_active: 계정 활성화 상태
        is_verified: 이메일/전화번호 인증 여부

    Relationships:
        bookings: 예약 내역
        reviews: 작성한 리뷰
        favorites: 즐겨찾기 (지점, 직원, 서비스)
        notifications: 알림 메시지

    Example:
        user = User(
            email="user@example.com",
            name="홍길동",
            role=UserRole.USER
        )
    """

    __tablename__ = "users"

    # 기본 정보 (Basic Information)
    email = Column(
        String(255),
        unique=True,
        nullable=False,
        index=True,
        comment="이메일 주소 (로그인 ID)"
    )
    phone = Column(
        String(20),
        unique=True,
        nullable=True,
        index=True,
        comment="전화번호 (010-1234-5678 형식)"
    )
    password_hash = Column(
        String(255),
        nullable=True,  # OAuth 사용자는 비밀번호 없음
        comment="bcrypt 암호화된 비밀번호"
    )
    name = Column(
        String(100),
        nullable=False,
        comment="사용자 실명"
    )
    nickname = Column(
        String(50),
        nullable=True,
        comment="닉네임 (공개 표시용)"
    )

    # 프로필 정보 (Profile)
    profile_image = Column(
        String(500),
        nullable=True,
        comment="프로필 이미지 URL"
    )
    birthdate = Column(
        DateTime,
        nullable=True,
        comment="생년월일"
    )
    gender = Column(
        String(10),
        nullable=True,
        comment="성별 (M/F/Other)"
    )

    # 역할 및 상태 (Role and Status)
    role = Column(
        Enum(UserRole),
        nullable=False,
        default=UserRole.USER,
        comment="사용자 역할 (권한 레벨)"
    )
    membership_level = Column(
        Enum(MembershipLevel),
        nullable=False,
        default=MembershipLevel.BASIC,
        comment="회원 등급"
    )
    is_active = Column(
        Boolean,
        default=True,
        nullable=False,
        comment="계정 활성화 상태"
    )
    is_verified = Column(
        Boolean,
        default=False,
        nullable=False,
        comment="이메일/전화번호 인증 완료 여부"
    )
    is_deleted = Column(
        Boolean,
        default=False,
        nullable=False,
        comment="소프트 삭제 여부"
    )

    # OAuth 정보 (OAuth Information)
    oauth_provider = Column(
        String(50),
        nullable=True,
        comment="OAuth 제공자 (kakao/naver/google)"
    )
    oauth_provider_id = Column(
        String(255),
        nullable=True,
        comment="OAuth 제공자의 사용자 고유 ID"
    )

    # 사용자 설정 및 메타데이터 (Preferences and Metadata)
    preferred_branch_id = Column(
        String(36),
        nullable=True,
        comment="선호 지점 ID"
    )
    notification_settings = Column(
        JSON,
        default=dict,
        comment="알림 설정 (push, sms, email 등)"
    )
    user_metadata = Column(
        JSON,
        default=dict,
        comment="추가 메타데이터"
    )

    # 타임스탬프 (Timestamps)
    last_login_at = Column(
        DateTime(timezone=True),
        nullable=True,
        comment="마지막 로그인 시간"
    )
    email_verified_at = Column(
        DateTime(timezone=True),
        nullable=True,
        comment="이메일 인증 완료 시간"
    )
    deleted_at = Column(
        DateTime(timezone=True),
        nullable=True,
        comment="계정 삭제 시간 (소프트 삭제)"
    )

    # 관계 정의 (Relationships)
    bookings = relationship(
        "Booking",
        back_populates="user",
        lazy="dynamic"
    )
    reviews = relationship(
        "Review",
        back_populates="user",
        lazy="dynamic"
    )
    favorites = relationship(
        "Favorite",
        back_populates="user",
        lazy="dynamic"
    )
    notifications = relationship(
        "Notification",
        back_populates="user",
        lazy="dynamic"
    )
    inquiries = relationship(
        "Inquiry",
        foreign_keys="Inquiry.user_id",
        back_populates="user",
        lazy="dynamic"
    )
    boards = relationship(
        "Board",
        back_populates="user",
        lazy="dynamic"
    )
    board_comments = relationship(
        "BoardComment",
        back_populates="user",
        lazy="dynamic"
    )
    board_likes = relationship(
        "BoardLike",
        back_populates="user",
        lazy="dynamic"
    )

    def __repr__(self):
        """객체 표현 문자열"""
        return f"<User {self.email}>"

    def __str__(self):
        """사용자 문자열 표현"""
        return self.name or self.email

    @property
    def is_admin(self) -> bool:
        """관리자 여부 확인"""
        return self.role in [UserRole.BRANCH_ADMIN, UserRole.MASTER_ADMIN]

    @property
    def display_name(self) -> str:
        """표시용 이름 (닉네임 우선)"""
        return self.nickname or self.name