"""
Branch model
"""
from sqlalchemy import Column, String, Boolean, Float, JSON, ForeignKey, Text
from sqlalchemy.orm import relationship
from sqlalchemy.dialects.postgresql import UUID

from app.core.database import Base
from app.models.base import UUIDMixin, TimeStampMixin


class Branch(Base, UUIDMixin, TimeStampMixin):
    """Branch (store location) model"""

    __tablename__ = "branches"

    # Basic information
    name = Column(String(100), nullable=False)
    code = Column(String(20), unique=True, nullable=False)  # unique branch code
    description = Column(Text, nullable=True)

    # Address
    address = Column(String(500), nullable=False)
    address_detail = Column(String(200), nullable=True)
    postal_code = Column(String(10), nullable=True)
    latitude = Column(Float, nullable=True)
    longitude = Column(Float, nullable=True)

    # Contact
    phone = Column(String(20), nullable=False)
    email = Column(String(255), nullable=True)
    kakao_channel = Column(String(100), nullable=True)

    # Business hours (JSON format)
    # Example: {"weekdays": {"open": "09:00", "close": "20:00"}, "saturday": {...}, "sunday": {...}}
    business_hours = Column(JSON, nullable=False, default=dict)
    holiday_schedule = Column(JSON, nullable=True)  # special holiday hours

    # Facilities and capacity
    facilities = Column(JSON, default=list)  # ["parking", "wifi", "wheelchair_access"]
    capacity = Column(JSON, default=dict)  # {"nail_stations": 8, "pedicure_stations": 4}

    # Images
    main_image = Column(String(500), nullable=True)
    images = Column(JSON, default=list)  # list of image URLs

    # Status
    is_active = Column(Boolean, default=True, nullable=False)
    is_deleted = Column(Boolean, default=False, nullable=False)

    # Manager
    manager_id = Column(UUID(as_uuid=True), ForeignKey("users.id"), nullable=True)

    # Metadata
    branch_metadata = Column(JSON, default=dict, comment="지점 메타데이터")

    # Relationships
    manager = relationship("User", foreign_keys=[manager_id])
    staff = relationship("Staff", back_populates="branch", lazy="dynamic")
    bookings = relationship("Booking", back_populates="branch", lazy="dynamic")
    inventory = relationship("Inventory", back_populates="branch", lazy="dynamic")
    inquiries = relationship("Inquiry", back_populates="branch", lazy="dynamic")

    def __repr__(self):
        return f"<Branch {self.name}>"