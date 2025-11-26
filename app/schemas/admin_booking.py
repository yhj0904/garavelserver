"""
Admin Booking Management Schemas

관리자용 예약 관리 Pydantic 스키마를 정의합니다.

Schemas:
    BookingApprovalRequest: 예약 승인 요청
    BookingRejectionRequest: 예약 거절 요청
    BookingStatusUpdateRequest: 예약 상태 변경 요청
    AdminBookingListResponse: 관리자용 예약 목록 응답
    BookingCalendarResponse: 달력 뷰 예약 응답
    BookingStatsResponse: 예약 통계 응답

Features:
    - 예약 승인/거절 관리
    - 예약 상태 일괄 변경
    - 달력 뷰 지원
    - 통계 데이터 제공
"""
from typing import List, Optional, Dict, Any
from datetime import date, datetime
from uuid import UUID
from pydantic import BaseModel, Field

from app.models.booking import BookingStatus, PaymentStatus


class BookingApprovalRequest(BaseModel):
    """
    예약 승인 요청 스키마

    관리자가 PENDING 상태의 예약을 승인합니다.
    """
    notes: Optional[str] = Field(None, max_length=500, description="승인 메모")
    send_notification: bool = Field(default=True, description="고객에게 알림 발송 여부")

    class Config:
        json_schema_extra = {
            "example": {
                "notes": "예약이 승인되었습니다",
                "send_notification": True
            }
        }


class BookingRejectionRequest(BaseModel):
    """
    예약 거절 요청 스키마

    관리자가 PENDING 상태의 예약을 거절합니다.
    """
    reason: str = Field(..., min_length=10, max_length=500, description="거절 사유 (필수)")
    send_notification: bool = Field(default=True, description="고객에게 알림 발송 여부")

    class Config:
        json_schema_extra = {
            "example": {
                "reason": "해당 시간대에 직원 일정이 이미 예약되어 있습니다",
                "send_notification": True
            }
        }


class BookingStatusUpdateRequest(BaseModel):
    """
    예약 상태 변경 요청 스키마

    관리자가 예약의 상태를 변경합니다.
    """
    status: BookingStatus = Field(..., description="변경할 상태")
    notes: Optional[str] = Field(None, max_length=500, description="상태 변경 메모")

    class Config:
        json_schema_extra = {
            "example": {
                "status": "in_progress",
                "notes": "고객이 도착하여 서비스 시작"
            }
        }


class AdminBookingFilter(BaseModel):
    """
    관리자용 예약 필터 스키마

    다양한 조건으로 예약을 필터링합니다.
    """
    branch_id: Optional[UUID] = Field(None, description="지점 ID")
    staff_id: Optional[UUID] = Field(None, description="직원 ID")
    status: Optional[BookingStatus] = Field(None, description="예약 상태")
    payment_status: Optional[PaymentStatus] = Field(None, description="결제 상태")
    start_date: Optional[date] = Field(None, description="시작 날짜")
    end_date: Optional[date] = Field(None, description="종료 날짜")
    search: Optional[str] = Field(None, description="검색어 (예약번호, 고객명, 전화번호)")


class BookingCalendarEvent(BaseModel):
    """
    달력 이벤트 스키마

    달력 뷰에 표시될 예약 이벤트 정보
    """
    id: UUID
    booking_number: str
    title: str = Field(..., description="이벤트 제목 (서비스명 + 고객명)")
    start: datetime = Field(..., description="시작 시간")
    end: datetime = Field(..., description="종료 시간")
    customer_name: str
    customer_phone: str
    staff_name: Optional[str] = None
    service_type: str
    status: BookingStatus
    payment_status: PaymentStatus
    color: str = Field(..., description="달력 표시 색상 (상태별)")

    class Config:
        from_attributes = True
        json_schema_extra = {
            "example": {
                "id": "550e8400-e29b-41d4-a716-446655440000",
                "booking_number": "B20250115001",
                "title": "젤네일 - 김고객",
                "start": "2025-01-20T14:00:00Z",
                "end": "2025-01-20T15:30:00Z",
                "customer_name": "김고객",
                "customer_phone": "010-1234-5678",
                "staff_name": "박디자이너",
                "service_type": "젤네일",
                "status": "confirmed",
                "payment_status": "completed",
                "color": "#4CAF50"
            }
        }


class BookingCalendarResponse(BaseModel):
    """
    달력 뷰 응답 스키마

    특정 기간의 예약을 달력 형식으로 반환합니다.
    """
    start_date: date
    end_date: date
    events: List[BookingCalendarEvent]
    total_count: int = Field(..., description="전체 예약 개수")

    class Config:
        json_schema_extra = {
            "example": {
                "start_date": "2025-01-01",
                "end_date": "2025-01-31",
                "events": [],
                "total_count": 125
            }
        }


class BookingStatsResponse(BaseModel):
    """
    예약 통계 응답 스키마

    기간별 예약 통계를 반환합니다.
    """
    period_start: date
    period_end: date
    total_bookings: int = Field(..., description="전체 예약 수")
    status_breakdown: Dict[str, int] = Field(
        ...,
        description="상태별 예약 수",
        examples=[{
            "pending": 10,
            "confirmed": 50,
            "in_progress": 5,
            "completed": 80,
            "cancelled": 15,
            "no_show": 3
        }]
    )
    payment_breakdown: Dict[str, int] = Field(
        ...,
        description="결제 상태별 예약 수",
        examples=[{
            "pending": 10,
            "partial": 5,
            "completed": 130,
            "refunded": 15,
            "failed": 3
        }]
    )
    service_type_breakdown: Dict[str, int] = Field(
        ...,
        description="서비스 타입별 예약 수",
        examples=[{
            "젤네일": 50,
            "아트네일": 30,
            "페디큐어": 20,
            "매니큐어": 25
        }]
    )
    total_revenue: float = Field(..., description="총 매출액")
    average_booking_value: float = Field(..., description="평균 예약 금액")
    no_show_rate: float = Field(..., description="노쇼율 (%)")
    cancellation_rate: float = Field(..., description="취소율 (%)")

    class Config:
        json_schema_extra = {
            "example": {
                "period_start": "2025-01-01",
                "period_end": "2025-01-31",
                "total_bookings": 163,
                "status_breakdown": {
                    "pending": 10,
                    "confirmed": 50,
                    "completed": 80,
                    "cancelled": 15,
                    "no_show": 3
                },
                "payment_breakdown": {
                    "completed": 130,
                    "pending": 10,
                    "refunded": 15
                },
                "service_type_breakdown": {
                    "젤네일": 50,
                    "아트네일": 30,
                    "페디큐어": 20
                },
                "total_revenue": 8150000.0,
                "average_booking_value": 50000.0,
                "no_show_rate": 1.84,
                "cancellation_rate": 9.2
            }
        }
