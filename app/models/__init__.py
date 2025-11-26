"""
Database models

현재 구현된 모델만 import합니다.
관계가 설정된 모델들은 나중에 추가됩니다.
"""
from app.models.base import Base, TimeStampMixin, UUIDMixin
from app.models.user import User, UserRole, MembershipLevel
from app.models.branch import Branch
from app.models.staff import Staff
from app.models.booking import (
    Booking,
    BookingStatus,
    PaymentStatus,
    Review,
    Favorite,
    Notification,
    Inventory
)
from app.models.inquiry import Inquiry, InquiryStatus, InquiryCategory
from app.models.board import Board, BoardCategory, BoardComment, BoardLike

__all__ = [
    # Base
    "Base",
    "TimeStampMixin",
    "UUIDMixin",
    # User
    "User",
    "UserRole",
    "MembershipLevel",
    # Branch
    "Branch",
    # Staff
    "Staff",
    # Booking and related
    "Booking",
    "BookingStatus",
    "PaymentStatus",
    "Review",
    "Favorite",
    "Notification",
    "Inventory",
    # Inquiry
    "Inquiry",
    "InquiryStatus",
    "InquiryCategory",
    # Board
    "Board",
    "BoardCategory",
    "BoardComment",
    "BoardLike",
]