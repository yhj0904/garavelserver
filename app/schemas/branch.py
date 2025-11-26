"""
Branch Schemas

지점 관련 Pydantic 스키마를 정의합니다.

Schemas:
    BranchCreate: 지점 생성 요청
    BranchUpdate: 지점 수정 요청
    BranchBusinessHoursUpdate: 영업시간 수정 요청
    BranchResponse: 지점 응답
    BranchListResponse: 지점 목록 응답

Features:
    - 지점 기본 정보 관리
    - 영업시간 관리
    - 위치 정보 (위도/경도)
    - 시설 정보
"""
from typing import List, Optional, Dict, Any
from datetime import datetime
from uuid import UUID
from pydantic import BaseModel, Field, field_validator


class BranchCreate(BaseModel):
    """
    지점 생성 요청 스키마

    마스터 관리자가 새로운 지점을 등록합니다.
    """
    code: str = Field(..., min_length=2, max_length=20, description="지점 코드 (고유)")
    name: str = Field(..., min_length=2, max_length=100, description="지점명")
    description: Optional[str] = Field(None, max_length=500, description="지점 설명")
    address: str = Field(..., description="주소")
    phone: str = Field(..., description="전화번호")
    email: Optional[str] = Field(None, description="이메일")
    latitude: Optional[float] = Field(None, ge=-90, le=90, description="위도")
    longitude: Optional[float] = Field(None, ge=-180, le=180, description="경도")
    business_hours: Optional[Dict[str, Any]] = Field(
        default_factory=dict,
        description="영업시간 (요일별)",
        examples=[{
            "monday": {"open": "09:00", "close": "18:00", "is_open": True},
            "tuesday": {"open": "09:00", "close": "18:00", "is_open": True}
        }]
    )
    facilities: Optional[List[str]] = Field(
        default_factory=list,
        description="시설 정보",
        examples=[["주차장", "WiFi", "휠체어 접근", "키즈존"]]
    )
    capacity: Optional[Dict[str, int]] = Field(
        default_factory=dict,
        description="수용 인원",
        examples=[{"seats": 10, "parking": 5}]
    )
    main_image: Optional[str] = Field(None, description="대표 이미지 URL")
    images: Optional[List[str]] = Field(
        default_factory=list,
        description="지점 이미지 URL 리스트"
    )
    is_active: bool = Field(default=True, description="활성 상태")

    class Config:
        json_schema_extra = {
            "example": {
                "code": "GN001",
                "name": "강남점",
                "description": "강남역 도보 5분 거리의 프리미엄 네일샵",
                "address": "서울시 강남구 테헤란로 123",
                "phone": "02-1234-5678",
                "email": "gangnam@garavel.com",
                "latitude": 37.4979,
                "longitude": 127.0276,
                "business_hours": {
                    "monday": {"open": "10:00", "close": "20:00", "is_open": True},
                    "tuesday": {"open": "10:00", "close": "20:00", "is_open": True},
                    "wednesday": {"open": "10:00", "close": "20:00", "is_open": True},
                    "thursday": {"open": "10:00", "close": "20:00", "is_open": True},
                    "friday": {"open": "10:00", "close": "21:00", "is_open": True},
                    "saturday": {"open": "11:00", "close": "21:00", "is_open": True},
                    "sunday": {"open": "11:00", "close": "19:00", "is_open": True}
                },
                "facilities": ["주차장", "WiFi", "휠체어 접근", "키즈존"],
                "capacity": {"seats": 10, "parking": 5},
                "main_image": "https://s3.../branches/gangnam-main.jpg",
                "images": [
                    "https://s3.../branches/gangnam-1.jpg",
                    "https://s3.../branches/gangnam-2.jpg"
                ],
                "is_active": True
            }
        }


class BranchUpdate(BaseModel):
    """
    지점 수정 요청 스키마

    지점 정보를 수정합니다. 모든 필드가 선택적입니다.
    """
    name: Optional[str] = Field(None, min_length=2, max_length=100, description="지점명")
    description: Optional[str] = Field(None, max_length=500, description="지점 설명")
    address: Optional[str] = Field(None, description="주소")
    phone: Optional[str] = Field(None, description="전화번호")
    email: Optional[str] = Field(None, description="이메일")
    latitude: Optional[float] = Field(None, ge=-90, le=90, description="위도")
    longitude: Optional[float] = Field(None, ge=-180, le=180, description="경도")
    facilities: Optional[List[str]] = Field(None, description="시설 정보")
    capacity: Optional[Dict[str, int]] = Field(None, description="수용 인원")
    main_image: Optional[str] = Field(None, description="대표 이미지 URL")
    images: Optional[List[str]] = Field(None, description="지점 이미지 URL 리스트")
    is_active: Optional[bool] = Field(None, description="활성 상태")

    class Config:
        json_schema_extra = {
            "example": {
                "name": "강남 프리미엄점",
                "description": "리뉴얼 오픈! 더욱 넓어진 공간",
                "phone": "02-1234-9999"
            }
        }


class BranchBusinessHoursUpdate(BaseModel):
    """
    지점 영업시간 수정 요청 스키마

    영업시간을 수정합니다.
    """
    business_hours: Dict[str, Any] = Field(
        ...,
        description="영업시간 (요일별)"
    )

    class Config:
        json_schema_extra = {
            "example": {
                "business_hours": {
                    "monday": {"open": "10:00", "close": "20:00", "is_open": True},
                    "tuesday": {"open": "10:00", "close": "20:00", "is_open": True},
                    "wednesday": {"is_open": False},
                    "thursday": {"open": "10:00", "close": "20:00", "is_open": True},
                    "friday": {"open": "10:00", "close": "21:00", "is_open": True},
                    "saturday": {"open": "11:00", "close": "21:00", "is_open": True},
                    "sunday": {"open": "11:00", "close": "19:00", "is_open": True}
                }
            }
        }


class BranchResponse(BaseModel):
    """
    지점 응답 스키마

    지점 정보를 클라이언트에 반환합니다.
    """
    id: UUID
    code: str
    name: str
    description: Optional[str] = None
    address: str
    phone: str
    email: Optional[str] = None
    latitude: Optional[float] = None
    longitude: Optional[float] = None
    business_hours: Dict[str, Any]
    facilities: List[str]
    capacity: Dict[str, int]
    main_image: Optional[str] = None
    images: List[str]
    rating: float = Field(default=0.0, description="평점 (0-5)")
    is_active: bool
    created_at: datetime
    updated_at: datetime

    class Config:
        from_attributes = True
        json_schema_extra = {
            "example": {
                "id": "550e8400-e29b-41d4-a716-446655440000",
                "code": "GN001",
                "name": "강남점",
                "description": "강남역 도보 5분 거리의 프리미엄 네일샵",
                "address": "서울시 강남구 테헤란로 123",
                "phone": "02-1234-5678",
                "email": "gangnam@garavel.com",
                "latitude": 37.4979,
                "longitude": 127.0276,
                "business_hours": {
                    "monday": {"open": "10:00", "close": "20:00", "is_open": True}
                },
                "facilities": ["주차장", "WiFi", "휠체어 접근"],
                "capacity": {"seats": 10, "parking": 5},
                "main_image": "https://s3.../branches/gangnam-main.jpg",
                "images": ["https://s3.../branches/gangnam-1.jpg"],
                "rating": 4.8,
                "is_active": True,
                "created_at": "2025-01-20T10:00:00Z",
                "updated_at": "2025-01-20T10:00:00Z"
            }
        }


class BranchListResponse(BaseModel):
    """
    지점 목록 응답 스키마

    페이지네이션된 지점 목록을 반환합니다.
    """
    total: int = Field(..., description="전체 지점 개수")
    page: int = Field(..., description="현재 페이지")
    size: int = Field(..., description="페이지 크기")
    items: List[BranchResponse] = Field(..., description="지점 목록")

    class Config:
        json_schema_extra = {
            "example": {
                "total": 25,
                "page": 1,
                "size": 10,
                "items": []
            }
        }
