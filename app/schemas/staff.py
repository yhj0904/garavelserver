"""
Staff Schemas

직원 관련 Pydantic 스키마를 정의합니다.

Schemas:
    StaffCreate: 직원 생성 요청
    StaffUpdate: 직원 수정 요청
    StaffScheduleUpdate: 직원 스케줄 수정 요청
    StaffResponse: 직원 응답
    StaffListResponse: 직원 목록 응답

Features:
    - 직원 기본 정보 관리
    - 스케줄 관리
    - 전문 분야 관리
    - 권한 검증
"""
from typing import List, Optional, Dict, Any
from datetime import datetime
from uuid import UUID
from pydantic import BaseModel, Field, field_validator


class StaffCreate(BaseModel):
    """
    직원 생성 요청 스키마

    관리자가 새로운 직원을 등록합니다.
    """
    branch_id: UUID = Field(..., description="소속 지점 ID")
    name: str = Field(..., min_length=2, max_length=100, description="직원 이름")
    nickname: Optional[str] = Field(None, max_length=50, description="닉네임")
    phone: str = Field(..., description="연락처")
    email: Optional[str] = Field(None, description="이메일")
    position: str = Field(..., description="직급 (예: 실장, 디자이너, 스타일리스트)")
    experience_years: int = Field(default=0, ge=0, description="경력 (년)")
    specialties: Optional[List[str]] = Field(
        default_factory=list,
        description="전문 분야 리스트",
        examples=[["젤네일", "아트", "페디큐어"]]
    )
    bio: Optional[str] = Field(None, max_length=500, description="소개")
    profile_image: Optional[str] = Field(None, description="프로필 이미지 URL")
    working_schedule: Optional[Dict[str, Any]] = Field(
        default_factory=dict,
        description="근무 스케줄 (요일별)",
        examples=[{
            "monday": {"start": "09:00", "end": "18:00", "is_working": True},
            "tuesday": {"start": "09:00", "end": "18:00", "is_working": True}
        }]
    )
    is_active: bool = Field(default=True, description="활성 상태")

    @field_validator('specialties')
    @classmethod
    def validate_specialties(cls, v):
        """전문 분야 개수 검증"""
        if v and len(v) > 10:
            raise ValueError("전문 분야는 최대 10개까지 가능합니다")
        return v

    class Config:
        json_schema_extra = {
            "example": {
                "branch_id": "550e8400-e29b-41d4-a716-446655440000",
                "name": "김네일",
                "nickname": "Kelly",
                "phone": "010-1234-5678",
                "email": "kelly@example.com",
                "position": "수석 네일리스트",
                "experience_years": 5,
                "specialties": ["젤네일", "아트", "페디큐어"],
                "bio": "10년 경력의 네일 전문가입니다.",
                "profile_image": "https://s3.../staff/kelly.jpg",
                "working_schedule": {
                    "monday": {"start": "09:00", "end": "18:00", "is_working": True},
                    "tuesday": {"start": "09:00", "end": "18:00", "is_working": True},
                    "wednesday": {"start": "09:00", "end": "18:00", "is_working": True},
                    "thursday": {"start": "09:00", "end": "18:00", "is_working": True},
                    "friday": {"start": "09:00", "end": "18:00", "is_working": True},
                    "saturday": {"start": "10:00", "end": "17:00", "is_working": True},
                    "sunday": {"is_working": False}
                },
                "is_active": True
            }
        }


class StaffUpdate(BaseModel):
    """
    직원 수정 요청 스키마

    직원 정보를 수정합니다. 모든 필드가 선택적입니다.
    """
    name: Optional[str] = Field(None, min_length=2, max_length=100, description="직원 이름")
    nickname: Optional[str] = Field(None, max_length=50, description="닉네임")
    phone: Optional[str] = Field(None, description="연락처")
    email: Optional[str] = Field(None, description="이메일")
    position: Optional[str] = Field(None, description="직급")
    experience_years: Optional[int] = Field(None, ge=0, description="경력 (년)")
    specialties: Optional[List[str]] = Field(None, description="전문 분야 리스트")
    bio: Optional[str] = Field(None, max_length=500, description="소개")
    profile_image: Optional[str] = Field(None, description="프로필 이미지 URL")
    is_active: Optional[bool] = Field(None, description="활성 상태")

    class Config:
        json_schema_extra = {
            "example": {
                "position": "수석 디자이너",
                "experience_years": 6,
                "bio": "업데이트된 소개입니다."
            }
        }


class StaffScheduleUpdate(BaseModel):
    """
    직원 스케줄 수정 요청 스키마

    근무 스케줄을 수정합니다.
    """
    working_schedule: Dict[str, Any] = Field(
        ...,
        description="근무 스케줄 (요일별)"
    )

    class Config:
        json_schema_extra = {
            "example": {
                "working_schedule": {
                    "monday": {"start": "10:00", "end": "19:00", "is_working": True},
                    "tuesday": {"start": "10:00", "end": "19:00", "is_working": True},
                    "wednesday": {"is_working": False},
                    "thursday": {"start": "10:00", "end": "19:00", "is_working": True},
                    "friday": {"start": "10:00", "end": "19:00", "is_working": True},
                    "saturday": {"start": "11:00", "end": "18:00", "is_working": True},
                    "sunday": {"is_working": False}
                }
            }
        }


class StaffResponse(BaseModel):
    """
    직원 응답 스키마

    직원 정보를 클라이언트에 반환합니다.
    """
    id: UUID
    branch_id: UUID
    branch_name: Optional[str] = Field(None, description="지점 이름")
    name: str
    nickname: Optional[str] = None
    phone: str
    email: Optional[str] = None
    position: str
    experience_years: int
    specialties: List[str]
    bio: Optional[str] = None
    profile_image: Optional[str] = None
    rating: float = Field(default=0.0, description="평점 (0-5)")
    working_schedule: Dict[str, Any]
    is_active: bool
    created_at: datetime
    updated_at: datetime

    class Config:
        from_attributes = True
        json_schema_extra = {
            "example": {
                "id": "550e8400-e29b-41d4-a716-446655440000",
                "branch_id": "660e8400-e29b-41d4-a716-446655440000",
                "branch_name": "강남점",
                "name": "김네일",
                "nickname": "Kelly",
                "phone": "010-1234-5678",
                "email": "kelly@example.com",
                "position": "수석 네일리스트",
                "experience_years": 5,
                "specialties": ["젤네일", "아트", "페디큐어"],
                "bio": "10년 경력의 네일 전문가입니다.",
                "profile_image": "https://s3.../staff/kelly.jpg",
                "rating": 4.8,
                "working_schedule": {
                    "monday": {"start": "09:00", "end": "18:00", "is_working": True}
                },
                "is_active": True,
                "created_at": "2025-01-20T10:00:00Z",
                "updated_at": "2025-01-20T10:00:00Z"
            }
        }


class StaffListResponse(BaseModel):
    """
    직원 목록 응답 스키마

    페이지네이션된 직원 목록을 반환합니다.
    """
    total: int = Field(..., description="전체 직원 개수")
    page: int = Field(..., description="현재 페이지")
    size: int = Field(..., description="페이지 크기")
    items: List[StaffResponse] = Field(..., description="직원 목록")

    class Config:
        json_schema_extra = {
            "example": {
                "total": 50,
                "page": 1,
                "size": 10,
                "items": []
            }
        }
