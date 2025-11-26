"""
Notification Schemas

알림 관련 Pydantic 스키마를 정의합니다.

Schemas:
    NotificationCreate: 알림 생성 요청
    NotificationUpdate: 알림 수정 요청 (읽음 처리)
    NotificationResponse: 알림 응답
    NotificationListResponse: 알림 목록 응답
    NotificationStats: 알림 통계

Features:
    - 다양한 알림 타입 (booking, payment, event, system)
    - 다중 채널 지원 (push, sms, kakao, email)
    - 읽음/안읽음 관리
    - 중요 알림 표시
"""
from typing import List, Optional, Dict, Any
from datetime import datetime
from uuid import UUID
from pydantic import BaseModel, Field, field_validator


class NotificationCreate(BaseModel):
    """
    알림 생성 요청 스키마

    시스템 내부에서 알림을 생성할 때 사용합니다.
    """
    user_id: UUID = Field(..., description="알림 받을 사용자 ID")
    type: str = Field(..., description="알림 타입 (booking, payment, event, system)")
    channel: str = Field(..., description="알림 채널 (push, sms, kakao, email)")
    category: str = Field(..., description="알림 카테고리")
    title: str = Field(..., max_length=200, description="알림 제목")
    message: str = Field(..., description="알림 메시지")
    data: Optional[Dict[str, Any]] = Field(
        default_factory=dict,
        description="추가 데이터 (JSON)"
    )
    is_important: bool = Field(default=False, description="중요 알림 여부")
    action_url: Optional[str] = Field(None, description="액션 URL")
    expires_at: Optional[datetime] = Field(None, description="만료 일시")

    @field_validator('type')
    @classmethod
    def validate_type(cls, v):
        """알림 타입 검증"""
        allowed_types = ["booking", "payment", "event", "system", "promotion", "review"]
        if v not in allowed_types:
            raise ValueError(f"type은 {', '.join(allowed_types)} 중 하나여야 합니다")
        return v

    @field_validator('channel')
    @classmethod
    def validate_channel(cls, v):
        """알림 채널 검증"""
        allowed_channels = ["push", "sms", "kakao", "email", "app"]
        if v not in allowed_channels:
            raise ValueError(f"channel은 {', '.join(allowed_channels)} 중 하나여야 합니다")
        return v

    class Config:
        json_schema_extra = {
            "example": {
                "user_id": "550e8400-e29b-41d4-a716-446655440000",
                "type": "booking",
                "channel": "push",
                "category": "booking_confirmed",
                "title": "예약이 확정되었습니다",
                "message": "2025년 1월 20일 14:00 강남점 예약이 확정되었습니다.",
                "data": {
                    "booking_id": "660e8400-e29b-41d4-a716-446655440000",
                    "branch_name": "강남점"
                },
                "is_important": True,
                "action_url": "/bookings/660e8400-e29b-41d4-a716-446655440000",
                "expires_at": None
            }
        }


class NotificationUpdate(BaseModel):
    """
    알림 수정 요청 스키마

    주로 읽음 처리에 사용됩니다.
    """
    is_read: Optional[bool] = Field(None, description="읽음 여부")

    class Config:
        json_schema_extra = {
            "example": {
                "is_read": True
            }
        }


class NotificationResponse(BaseModel):
    """
    알림 응답 스키마

    알림 정보를 클라이언트에 반환합니다.
    """
    id: UUID
    user_id: UUID
    type: str
    channel: str
    category: str
    title: str
    message: str
    data: Dict[str, Any]
    is_read: bool
    is_important: bool
    read_at: Optional[datetime] = None
    expires_at: Optional[datetime] = None
    action_url: Optional[str] = None
    created_at: datetime
    updated_at: datetime

    class Config:
        from_attributes = True
        json_schema_extra = {
            "example": {
                "id": "550e8400-e29b-41d4-a716-446655440000",
                "user_id": "660e8400-e29b-41d4-a716-446655440000",
                "type": "booking",
                "channel": "push",
                "category": "booking_confirmed",
                "title": "예약이 확정되었습니다",
                "message": "2025년 1월 20일 14:00 강남점 예약이 확정되었습니다.",
                "data": {
                    "booking_id": "770e8400-e29b-41d4-a716-446655440000",
                    "branch_name": "강남점"
                },
                "is_read": False,
                "is_important": True,
                "read_at": None,
                "expires_at": None,
                "action_url": "/bookings/770e8400-e29b-41d4-a716-446655440000",
                "created_at": "2025-01-20T10:00:00Z",
                "updated_at": "2025-01-20T10:00:00Z"
            }
        }


class NotificationListResponse(BaseModel):
    """
    알림 목록 응답 스키마

    페이지네이션된 알림 목록을 반환합니다.
    """
    total: int = Field(..., description="전체 알림 개수")
    unread_count: int = Field(..., description="안읽은 알림 개수")
    page: int = Field(..., description="현재 페이지")
    size: int = Field(..., description="페이지 크기")
    items: List[NotificationResponse] = Field(..., description="알림 목록")

    class Config:
        json_schema_extra = {
            "example": {
                "total": 50,
                "unread_count": 12,
                "page": 1,
                "size": 10,
                "items": []
            }
        }


class NotificationStats(BaseModel):
    """
    알림 통계 응답 스키마

    알림 현황을 요약하여 반환합니다.
    """
    total_count: int = Field(..., description="전체 알림 개수")
    unread_count: int = Field(..., description="안읽은 알림 개수")
    important_unread_count: int = Field(..., description="안읽은 중요 알림 개수")
    by_type: Dict[str, int] = Field(
        ...,
        description="타입별 안읽은 알림 개수",
        examples=[{"booking": 5, "payment": 3, "event": 2}]
    )
    by_category: Dict[str, int] = Field(
        ...,
        description="카테고리별 안읽은 알림 개수",
        examples=[{"booking_confirmed": 3, "payment_completed": 2}]
    )

    class Config:
        json_schema_extra = {
            "example": {
                "total_count": 50,
                "unread_count": 12,
                "important_unread_count": 3,
                "by_type": {
                    "booking": 5,
                    "payment": 3,
                    "event": 2,
                    "system": 2
                },
                "by_category": {
                    "booking_confirmed": 3,
                    "booking_reminder": 2,
                    "payment_completed": 3,
                    "event_new": 2,
                    "system_update": 2
                }
            }
        }


class BulkReadRequest(BaseModel):
    """
    일괄 읽음 처리 요청 스키마

    여러 알림을 한번에 읽음 처리합니다.
    """
    notification_ids: Optional[List[UUID]] = Field(
        None,
        description="읽음 처리할 알림 ID 리스트 (None이면 전체)"
    )

    class Config:
        json_schema_extra = {
            "example": {
                "notification_ids": [
                    "550e8400-e29b-41d4-a716-446655440000",
                    "660e8400-e29b-41d4-a716-446655440000"
                ]
            }
        }
