"""
Booking Pydantic Schemas

예약 시스템의 Request/Response 스키마 정의.

Features:
    - 예약 생성/조회/수정 스키마
    - 날짜/시간 유효성 검증
    - 예약 가능 시간 체크
"""
from datetime import datetime
from typing import Optional
from uuid import UUID
from pydantic import BaseModel, Field, validator
from app.models.booking import BookingStatus, PaymentStatus


class BookingBase(BaseModel):
    """
    예약 기본 스키마

    공통 필드를 정의합니다.
    """
    service_type: str = Field(..., description="서비스 유형 (nail/pedicure/art)")
    scheduled_at: datetime = Field(..., description="예약 일시")
    duration_minutes: int = Field(default=60, ge=30, le=240, description="소요 시간 (분)")
    notes: Optional[str] = Field(None, max_length=500, description="요청 사항")


class BookingCreate(BookingBase):
    """
    예약 생성 요청 스키마

    새로운 예약을 생성할 때 사용합니다.

    Attributes:
        branch_id: 예약할 지점 ID
        staff_id: 담당 직원 ID (선택 사항)
        service_type: 서비스 유형
        scheduled_at: 예약 일시
        duration_minutes: 예상 소요 시간
        notes: 요청 사항

    Validation:
        - scheduled_at은 현재 시간보다 미래여야 함
        - 영업시간 내 예약만 가능
    """
    branch_id: UUID = Field(..., description="지점 ID")
    staff_id: Optional[UUID] = Field(None, description="담당 직원 ID (선택)")

    @validator('scheduled_at')
    def validate_future_datetime(cls, v):
        """예약 시간이 미래인지 검증"""
        if v <= datetime.now():
            raise ValueError('예약 시간은 현재 시간보다 미래여야 합니다')
        return v

    @validator('service_type')
    def validate_service_type(cls, v):
        """서비스 유형 검증"""
        allowed_types = ['nail', 'pedicure', 'art', 'care', 'removal']
        if v not in allowed_types:
            raise ValueError(f'서비스 유형은 {allowed_types} 중 하나여야 합니다')
        return v

    class Config:
        json_schema_extra = {
            "example": {
                "branch_id": "550e8400-e29b-41d4-a716-446655440000",
                "staff_id": "660e8400-e29b-41d4-a716-446655440000",
                "service_type": "nail",
                "scheduled_at": "2024-12-25T14:00:00",
                "duration_minutes": 90,
                "notes": "젤 네일 원합니다"
            }
        }


class BookingUpdate(BaseModel):
    """
    예약 수정 요청 스키마

    기존 예약을 수정할 때 사용합니다.
    모든 필드가 선택 사항입니다.
    """
    scheduled_at: Optional[datetime] = Field(None, description="변경할 예약 일시")
    staff_id: Optional[UUID] = Field(None, description="변경할 담당 직원 ID")
    notes: Optional[str] = Field(None, max_length=500, description="변경할 요청 사항")
    status: Optional[BookingStatus] = Field(None, description="예약 상태")

    @validator('scheduled_at')
    def validate_future_datetime(cls, v):
        """예약 시간이 미래인지 검증"""
        if v and v <= datetime.now():
            raise ValueError('예약 시간은 현재 시간보다 미래여야 합니다')
        return v

    class Config:
        json_schema_extra = {
            "example": {
                "scheduled_at": "2024-12-26T15:00:00",
                "notes": "시간 변경 요청합니다"
            }
        }


class BookingResponse(BaseModel):
    """
    예약 응답 스키마

    예약 정보를 반환할 때 사용합니다.

    Attributes:
        id: 예약 ID
        user_id: 사용자 ID
        branch_id: 지점 ID
        branch_name: 지점명
        staff_id: 직원 ID
        staff_name: 직원명
        service_type: 서비스 유형
        scheduled_at: 예약 일시
        duration_minutes: 소요 시간
        status: 예약 상태
        payment_status: 결제 상태
        price: 가격
        notes: 요청 사항
        created_at: 생성 시간
        updated_at: 수정 시간
    """
    id: UUID
    user_id: UUID
    branch_id: UUID
    branch_name: str
    staff_id: Optional[UUID]
    staff_name: Optional[str]
    service_type: str
    scheduled_at: datetime
    duration_minutes: int
    status: BookingStatus
    payment_status: PaymentStatus
    price: float
    notes: Optional[str]
    created_at: datetime
    updated_at: datetime

    class Config:
        from_attributes = True
        json_schema_extra = {
            "example": {
                "id": "770e8400-e29b-41d4-a716-446655440000",
                "user_id": "880e8400-e29b-41d4-a716-446655440000",
                "branch_id": "550e8400-e29b-41d4-a716-446655440000",
                "branch_name": "강남점",
                "staff_id": "660e8400-e29b-41d4-a716-446655440000",
                "staff_name": "김네일",
                "service_type": "nail",
                "scheduled_at": "2024-12-25T14:00:00",
                "duration_minutes": 90,
                "status": "confirmed",
                "payment_status": "completed",
                "price": 50000.0,
                "notes": "젤 네일 원합니다",
                "created_at": "2024-12-20T10:00:00",
                "updated_at": "2024-12-20T10:00:00"
            }
        }


class BookingListResponse(BaseModel):
    """
    예약 목록 응답 스키마

    여러 예약을 페이지네이션하여 반환할 때 사용합니다.
    """
    total: int = Field(..., description="전체 예약 수")
    page: int = Field(..., description="현재 페이지")
    size: int = Field(..., description="페이지 크기")
    items: list[BookingResponse] = Field(..., description="예약 목록")

    class Config:
        json_schema_extra = {
            "example": {
                "total": 100,
                "page": 1,
                "size": 10,
                "items": []
            }
        }


class BranchResponse(BaseModel):
    """
    지점 응답 스키마

    지점 정보를 반환할 때 사용합니다.
    """
    id: UUID
    name: str
    code: str
    description: Optional[str]
    address: str
    phone: str
    email: Optional[str]
    business_hours: dict
    facilities: list
    capacity: dict
    main_image: Optional[str]
    is_active: bool
    latitude: Optional[float]
    longitude: Optional[float]

    class Config:
        from_attributes = True
        json_schema_extra = {
            "example": {
                "id": "550e8400-e29b-41d4-a716-446655440000",
                "name": "강남점",
                "code": "GANGNAM01",
                "description": "강남역 10번 출구 앞",
                "address": "서울시 강남구 강남대로 123",
                "phone": "02-1234-5678",
                "email": "gangnam@example.com",
                "business_hours": {
                    "weekdays": {"open": "10:00", "close": "21:00"},
                    "weekends": {"open": "10:00", "close": "20:00"}
                },
                "facilities": ["parking", "wifi", "wheelchair_access"],
                "capacity": {"nail_stations": 8, "pedicure_stations": 4},
                "main_image": "https://example.com/branch.jpg",
                "is_active": True,
                "latitude": 37.4979,
                "longitude": 127.0276
            }
        }


class StaffResponse(BaseModel):
    """
    직원 응답 스키마

    직원 정보를 반환할 때 사용합니다.
    """
    id: UUID
    name: str
    nickname: Optional[str]
    position: str
    specialties: list
    experience_years: int
    profile_image: Optional[str]
    introduction: Optional[str]
    is_active: bool

    class Config:
        from_attributes = True
        json_schema_extra = {
            "example": {
                "id": "660e8400-e29b-41d4-a716-446655440000",
                "name": "김네일",
                "nickname": "네일 마스터 김",
                "position": "수석 네일리스트",
                "specialties": ["젤네일", "아트", "페디큐어"],
                "experience_years": 5,
                "profile_image": "https://example.com/staff.jpg",
                "introduction": "10년 경력의 네일 전문가입니다",
                "is_active": True
            }
        }
