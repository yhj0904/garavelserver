"""
Booking Model and Related Classes

예약 시스템의 핵심 모델로, 예약, 리뷰, 즐겨찾기, 알림, 재고 관리를 포함합니다.

Classes:
    BookingStatus: 예약 상태 열거형
    PaymentStatus: 결제 상태 열거형
    Booking: 예약 정보 모델
    Review: 리뷰 모델
    Favorite: 즐겨찾기 모델
    Notification: 알림 모델
    Inventory: 재고 관리 모델

Features:
    - 실시간 예약 상태 추적
    - 결제 상태 관리
    - 리뷰 및 평점 시스템
    - 즐겨찾기 기능
    - 푸시/SMS/카카오톡 알림
    - 지점별 재고 관리
"""
from sqlalchemy import Column, String, Boolean, Float, JSON, ForeignKey, Text, DateTime, Enum, Integer
from sqlalchemy.orm import relationship
from sqlalchemy.dialects.postgresql import UUID
import enum

from app.core.database import Base
from app.models.base import UUIDMixin, TimeStampMixin


class BookingStatus(str, enum.Enum):
    """
    예약 상태 열거형

    예약의 전체 생명주기를 추적합니다.

    States:
        PENDING: 예약 대기 (결제 대기)
        CONFIRMED: 예약 확정 (결제 완료)
        IN_PROGRESS: 서비스 진행 중
        COMPLETED: 서비스 완료
        CANCELLED: 예약 취소
        NO_SHOW: 노쇼 (고객 미방문)

    Workflow:
        PENDING -> CONFIRMED (결제 완료시)
        CONFIRMED -> IN_PROGRESS (서비스 시작시)
        IN_PROGRESS -> COMPLETED (서비스 완료시)
        PENDING/CONFIRMED -> CANCELLED (취소시)
        CONFIRMED -> NO_SHOW (예약시간 경과 미방문시)
    """
    PENDING = "pending"  # 예약 대기
    CONFIRMED = "confirmed"  # 예약 확정
    IN_PROGRESS = "in_progress"  # 서비스 진행 중
    COMPLETED = "completed"  # 서비스 완료
    CANCELLED = "cancelled"  # 예약 취소
    NO_SHOW = "no_show"  # 노쇼


class PaymentStatus(str, enum.Enum):
    """
    결제 상태 열거형

    예약에 대한 결제 처리 상태를 추적합니다.

    States:
        PENDING: 결제 대기
        PARTIAL: 부분 결제 (예약금만 결제)
        COMPLETED: 결제 완료
        REFUNDED: 환불 완료
        FAILED: 결제 실패

    Rules:
        - PENDING 상태에서만 결제 가능
        - COMPLETED 상태에서만 환불 가능
        - PARTIAL은 예약금 결제시 사용
    """
    PENDING = "pending"  # 결제 대기
    PARTIAL = "partial"  # 부분 결제
    COMPLETED = "completed"  # 결제 완료
    REFUNDED = "refunded"  # 환불 완료
    FAILED = "failed"  # 결제 실패


class Booking(Base, UUIDMixin, TimeStampMixin):
    """
    예약 모델

    고객의 서비스 예약 정보를 관리합니다.
    예약 생성부터 서비스 완료까지의 전체 프로세스를 추적합니다.

    Attributes:
        booking_number: 예약 번호 (사람이 읽기 쉬운 형식)
        user_id: 예약 고객
        branch_id: 예약 지점
        staff_id: 담당 직원
        service_type: 서비스 유형
        scheduled_at: 예약 일시
        status: 예약 상태
        payment_status: 결제 상태

    Example:
        booking = Booking(
            booking_number="B202501200001",
            user_id=user.id,
            branch_id=branch.id,
            service_type="gel_nail"
        )
    """

    __tablename__ = "bookings"

    # 예약 번호 (Booking Number)
    booking_number = Column(
        String(20),
        unique=True,
        nullable=False,
        index=True,
        comment="예약 번호 (B202501200001 형식)"
    )

    # 관계 키 (Foreign Keys)
    user_id = Column(
        UUID(as_uuid=True),
        ForeignKey("users.id"),
        nullable=False,
        comment="예약 고객 ID"
    )
    branch_id = Column(
        UUID(as_uuid=True),
        ForeignKey("branches.id"),
        nullable=False,
        comment="예약 지점 ID"
    )
    staff_id = Column(
        UUID(as_uuid=True),
        ForeignKey("staff.id"),
        nullable=True,  # 직원 미지정 가능
        comment="담당 직원 ID"
    )

    # 서비스 상세 (Service Details)
    service_type = Column(
        String(50),
        nullable=False,
        comment="서비스 유형 (nail_art, gel_nail, pedicure 등)"
    )
    service_name = Column(
        String(200),
        nullable=False,
        comment="서비스명"
    )
    service_options = Column(
        JSON,
        default=dict,
        comment="추가 옵션 (색상, 디자인 등)"
    )

    # 일정 정보 (Schedule)
    scheduled_date = Column(
        String(10),
        nullable=False,
        comment="예약 날짜 (YYYY-MM-DD)"
    )
    scheduled_time = Column(
        String(5),
        nullable=False,
        comment="예약 시간 (HH:MM)"
    )
    duration_minutes = Column(
        Integer,
        default=60,
        comment="서비스 소요 시간 (분)"
    )
    scheduled_at = Column(
        DateTime(timezone=True),
        nullable=False,
        comment="예약 일시 (날짜+시간 조합)"
    )
    end_at = Column(
        DateTime(timezone=True),
        nullable=False,
        comment="예상 종료 시간"
    )

    # Status
    status = Column(
        Enum(BookingStatus),
        nullable=False,
        default=BookingStatus.PENDING
    )
    payment_status = Column(
        Enum(PaymentStatus),
        nullable=False,
        default=PaymentStatus.PENDING
    )

    # Pricing
    original_price = Column(Float, nullable=False)
    discount_amount = Column(Float, default=0)
    final_price = Column(Float, nullable=False)
    currency = Column(String(3), default="KRW")

    # Payment information
    payment_method = Column(String(50), nullable=True)  # "card", "cash", "transfer"
    paid_amount = Column(Float, default=0)
    paid_at = Column(DateTime(timezone=True), nullable=True)

    # Customer requests and notes
    customer_requests = Column(Text, nullable=True)
    internal_notes = Column(Text, nullable=True)

    # Cancellation
    cancelled_at = Column(DateTime(timezone=True), nullable=True)
    cancellation_reason = Column(Text, nullable=True)
    cancelled_by = Column(String(50), nullable=True)  # "customer", "staff", "system"

    # Service completion
    started_at = Column(DateTime(timezone=True), nullable=True)
    completed_at = Column(DateTime(timezone=True), nullable=True)

    # Metadata
    booking_metadata = Column(JSON, default=dict, comment="예약 메타데이터")

    # Relationships
    user = relationship("User", back_populates="bookings")
    branch = relationship("Branch", back_populates="bookings")
    staff = relationship("Staff", back_populates="bookings")
    review = relationship("Review", back_populates="booking", uselist=False)
    inquiries = relationship("Inquiry", back_populates="booking", lazy="dynamic")

    def __repr__(self):
        return f"<Booking {self.booking_number}>"


class Review(Base, UUIDMixin, TimeStampMixin):
    """Review model"""

    __tablename__ = "reviews"

    # Foreign keys
    booking_id = Column(UUID(as_uuid=True), ForeignKey("bookings.id"), unique=True, nullable=False)
    user_id = Column(UUID(as_uuid=True), ForeignKey("users.id"), nullable=False)
    branch_id = Column(UUID(as_uuid=True), ForeignKey("branches.id"), nullable=False)

    # Rating
    rating = Column(Integer, nullable=False)  # 1-5
    service_rating = Column(JSON, default=dict)  # {"quality": 5, "cleanliness": 5, ...}

    # Content
    content = Column(Text, nullable=False)
    tags = Column(JSON, default=list)  # ["친절한직원", "깔끔한시설"]
    images = Column(JSON, default=list)  # list of image URLs

    # Interaction
    likes_count = Column(Integer, default=0)
    is_featured = Column(Boolean, default=False)

    # Admin reply
    admin_reply = Column(Text, nullable=True)
    admin_reply_at = Column(DateTime(timezone=True), nullable=True)

    # Status
    is_visible = Column(Boolean, default=True)
    is_deleted = Column(Boolean, default=False)

    # Metadata
    review_metadata = Column(JSON, default=dict, comment="리뷰 메타데이터")

    # Relationships
    booking = relationship("Booking", back_populates="review")
    user = relationship("User", back_populates="reviews")

    def __repr__(self):
        return f"<Review for booking {self.booking_id}>"


class Favorite(Base, UUIDMixin, TimeStampMixin):
    """Favorite model"""

    __tablename__ = "favorites"

    # Foreign key
    user_id = Column(UUID(as_uuid=True), ForeignKey("users.id"), nullable=False)

    # Target (polymorphic - can be branch, staff, or service)
    target_type = Column(String(50), nullable=False)  # "branch", "staff", "service"
    target_id = Column(String(36), nullable=False)

    # Group
    group_name = Column(String(100), nullable=True)

    # Notes
    notes = Column(Text, nullable=True)

    # Usage tracking
    usage_count = Column(Integer, default=0)
    last_used_at = Column(DateTime(timezone=True), nullable=True)

    # Metadata
    favorite_metadata = Column(JSON, default=dict, comment="즐겨찾기 메타데이터")

    # Relationships
    user = relationship("User", back_populates="favorites")

    def __repr__(self):
        return f"<Favorite {self.target_type}:{self.target_id} by {self.user_id}>"


class Notification(Base, UUIDMixin, TimeStampMixin):
    """Notification model"""

    __tablename__ = "notifications"

    # Foreign key
    user_id = Column(UUID(as_uuid=True), ForeignKey("users.id"), nullable=False)

    # Notification details
    type = Column(String(50), nullable=False)  # "booking", "payment", "event", "system"
    channel = Column(String(50), nullable=False)  # "push", "sms", "kakao", "email"
    category = Column(String(50), nullable=False)

    # Content
    title = Column(String(200), nullable=False)
    message = Column(Text, nullable=False)
    data = Column(JSON, default=dict)

    # Status
    is_read = Column(Boolean, default=False)
    is_important = Column(Boolean, default=False)

    # Timestamps
    read_at = Column(DateTime(timezone=True), nullable=True)
    expires_at = Column(DateTime(timezone=True), nullable=True)

    # Action
    action_url = Column(String(500), nullable=True)

    # Metadata
    notification_metadata = Column(JSON, default=dict, comment="알림 메타데이터")

    # Relationships
    user = relationship("User", back_populates="notifications")

    def __repr__(self):
        return f"<Notification {self.type} for {self.user_id}>"


class Inventory(Base, UUIDMixin, TimeStampMixin):
    """Inventory model"""

    __tablename__ = "inventory"

    # Foreign key
    branch_id = Column(UUID(as_uuid=True), ForeignKey("branches.id"), nullable=False)

    # Item details
    category = Column(String(50), nullable=False)  # "nail_polish", "equipment", "vehicle"
    name = Column(String(200), nullable=False)
    sku = Column(String(50), unique=True, nullable=False)
    description = Column(Text, nullable=True)

    # Quantity
    unit = Column(String(20), nullable=False)  # "개", "병", "대"
    quantity = Column(Integer, default=0)
    min_quantity = Column(Integer, default=0)
    max_quantity = Column(Integer, nullable=True)

    # Pricing
    cost_price = Column(Float, nullable=True)
    selling_price = Column(Float, nullable=True)

    # Status
    status = Column(String(20), default="available")  # "available", "low_stock", "out_of_stock"
    is_active = Column(Boolean, default=True)

    # Images
    images = Column(JSON, default=list)

    # Metadata
    inventory_metadata = Column(JSON, default=dict, comment="재고 메타데이터")

    # Relationships
    branch = relationship("Branch", back_populates="inventory")

    def __repr__(self):
        return f"<Inventory {self.sku} at {self.branch_id}>"