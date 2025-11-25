"""
Staff model
"""
from sqlalchemy import Column, String, Boolean, Float, JSON, ForeignKey, Text, Integer
from sqlalchemy.orm import relationship
from sqlalchemy.dialects.postgresql import UUID

from app.core.database import Base
from app.models.base import UUIDMixin, TimeStampMixin


class Staff(Base, UUIDMixin, TimeStampMixin):
    """Staff (employee) model"""

    __tablename__ = "staff"

    # 기본 정보
    employee_number = Column(String(20), unique=True, nullable=False)
    name = Column(String(100), nullable=False)
    nickname = Column(String(50), nullable=True)
    phone = Column(String(20), nullable=False)
    email = Column(String(255), nullable=True)

    # Branch assignment
    branch_id = Column(UUID(as_uuid=True), ForeignKey("branches.id"), nullable=False)

    # Position and department
    position = Column(String(100), nullable=False)  # "수석 네일리스트", "주니어 네일리스트"
    department = Column(String(100), nullable=True)

    # Skills and specialties
    specialties = Column(JSON, default=list)  # ["젤네일", "아트", "페디큐어"]
    skills = Column(JSON, default=list)  # detailed skills with proficiency levels
    certifications = Column(JSON, default=list)  # professional certifications

    # Experience
    experience_years = Column(Integer, default=0)
    hire_date = Column(String(10), nullable=False)  # "2020-01-15"

    # Profile
    profile_image = Column(String(500), nullable=True)
    introduction = Column(Text, nullable=True)
    portfolio = Column(JSON, default=list)  # list of portfolio images/works

    # Working schedule (JSON format)
    # Example: {"monday": {"start": "09:00", "end": "18:00"}, ...}
    working_schedule = Column(JSON, default=dict)
    break_times = Column(JSON, default=list)  # regular break times

    # Performance metrics
    rating = Column(Float, default=0.0)
    review_count = Column(Integer, default=0)
    monthly_bookings = Column(Integer, default=0)
    repeat_customer_rate = Column(Float, default=0.0)

    # Status
    is_active = Column(Boolean, default=True, nullable=False)
    is_bookable = Column(Boolean, default=True, nullable=False)
    is_deleted = Column(Boolean, default=False, nullable=False)

    # Metadata
    staff_metadata = Column(JSON, default=dict, comment="직원 메타데이터")

    # Relationships
    branch = relationship("Branch", back_populates="staff")
    bookings = relationship("Booking", back_populates="staff", lazy="dynamic")

    def __repr__(self):
        return f"<Staff {self.name} at {self.branch_id}>"