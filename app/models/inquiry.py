"""
Inquiry (QnA) Model

고객 문의 및 답변 시스템 모델입니다.

Classes:
    InquiryStatus: 문의 상태 열거형
    InquiryCategory: 문의 카테고리 열거형
    Inquiry: 문의 모델

Features:
    - 고객 문의 관리
    - 관리자 답변 시스템
    - 상태 추적 (PENDING, IN_PROGRESS, ANSWERED, CLOSED)
    - 카테고리별 분류
    - 첨부파일 지원
"""
from sqlalchemy import Column, String, Boolean, Text, ForeignKey, Enum, DateTime, Integer
from sqlalchemy.orm import relationship
from sqlalchemy.dialects.postgresql import UUID, ARRAY
import enum
import uuid

from app.core.database import Base
from app.models.base import UUIDMixin, TimeStampMixin


class InquiryStatus(str, enum.Enum):
    """
    문의 상태 열거형

    States:
        PENDING: 답변 대기 (문의 등록 직후)
        IN_PROGRESS: 답변 진행 중 (관리자가 확인함)
        ANSWERED: 답변 완료
        CLOSED: 종료 (고객이 만족하여 종료)

    Workflow:
        PENDING -> IN_PROGRESS (관리자 확인 시)
        IN_PROGRESS -> ANSWERED (답변 작성 시)
        ANSWERED -> CLOSED (고객이 만족 시)
    """
    PENDING = "pending"  # 답변 대기
    IN_PROGRESS = "in_progress"  # 답변 진행 중
    ANSWERED = "answered"  # 답변 완료
    CLOSED = "closed"  # 종료


class InquiryCategory(str, enum.Enum):
    """
    문의 카테고리 열거형

    Categories:
        BOOKING: 예약 관련 문의
        SERVICE: 서비스 관련 문의
        PAYMENT: 결제/환불 관련 문의
        ACCOUNT: 계정 관련 문의
        COMPLAINT: 불만/건의사항
        OTHER: 기타
    """
    BOOKING = "booking"  # 예약 문의
    SERVICE = "service"  # 서비스 문의
    PAYMENT = "payment"  # 결제/환불 문의
    ACCOUNT = "account"  # 계정 문의
    COMPLAINT = "complaint"  # 불만/건의
    OTHER = "other"  # 기타


class Inquiry(Base, UUIDMixin, TimeStampMixin):
    """
    문의 모델

    고객의 문의사항과 관리자 답변을 관리합니다.

    Attributes:
        inquiry_number: 문의 번호 (고유 식별자)
        user_id: 문의 작성자 ID
        branch_id: 관련 지점 ID (선택)
        booking_id: 관련 예약 ID (선택)
        category: 문의 카테고리
        status: 문의 상태
        title: 제목
        content: 문의 내용
        attachments: 첨부파일 URL 리스트
        admin_reply: 관리자 답변 내용
        admin_reply_by: 답변 작성 관리자 ID
        replied_at: 답변 작성 시각
        is_public: 공개 여부 (FAQ 전환 시 사용)
        views: 조회수
        is_deleted: 소프트 삭제 여부
    """
    __tablename__ = "inquiries"

    # 문의 번호 (I + YYYYMMDD + 순번)
    inquiry_number = Column(String(20), unique=True, nullable=False, index=True)

    # 관계
    user_id = Column(UUID(as_uuid=True), ForeignKey("users.id"), nullable=False)
    branch_id = Column(UUID(as_uuid=True), ForeignKey("branches.id"), nullable=True)
    booking_id = Column(UUID(as_uuid=True), ForeignKey("bookings.id"), nullable=True)

    # 문의 정보
    category = Column(Enum(InquiryCategory), nullable=False, default=InquiryCategory.OTHER)
    status = Column(Enum(InquiryStatus), nullable=False, default=InquiryStatus.PENDING)
    title = Column(String(200), nullable=False)
    content = Column(Text, nullable=False)
    attachments = Column(ARRAY(String), nullable=True)  # 첨부파일 URL 배열

    # 답변 정보
    admin_reply = Column(Text, nullable=True)
    admin_reply_by = Column(UUID(as_uuid=True), ForeignKey("users.id"), nullable=True)
    replied_at = Column(DateTime, nullable=True)

    # 메타 정보
    is_public = Column(Boolean, default=False, nullable=False)  # FAQ로 전환 시 True
    views = Column(Integer, default=0, nullable=False)
    is_deleted = Column(Boolean, default=False, nullable=False)

    # Relationships
    user = relationship("User", foreign_keys=[user_id], back_populates="inquiries")
    admin = relationship("User", foreign_keys=[admin_reply_by])
    branch = relationship("Branch", back_populates="inquiries")
    booking = relationship("Booking", back_populates="inquiries")

    def __repr__(self):
        return f"<Inquiry {self.inquiry_number} - {self.title[:30]}>"
