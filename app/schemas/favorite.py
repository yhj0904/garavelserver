"""
Favorite Schemas

즐겨찾기 관련 Pydantic 스키마를 정의합니다.

Schemas:
    FavoriteCreate: 즐겨찾기 추가 요청
    FavoriteUpdate: 즐겨찾기 수정 요청
    FavoriteResponse: 즐겨찾기 응답
    FavoriteListResponse: 즐겨찾기 목록 응답

Features:
    - 다형성 지원 (branch, staff, service)
    - 그룹 관리
    - 사용 빈도 추적
"""
from typing import List, Optional, Dict, Any
from datetime import datetime
from uuid import UUID
from pydantic import BaseModel, Field, field_validator


class FavoriteCreate(BaseModel):
    """
    즐겨찾기 추가 요청 스키마

    지점, 직원, 서비스를 즐겨찾기에 추가합니다.
    """
    target_type: str = Field(
        ...,
        description="즐겨찾기 대상 타입 (branch, staff, service)"
    )
    target_id: str = Field(..., description="대상 ID (UUID 문자열)")
    group_name: Optional[str] = Field(
        None,
        max_length=100,
        description="그룹명 (선택)"
    )
    notes: Optional[str] = Field(
        None,
        max_length=500,
        description="메모"
    )

    @field_validator('target_type')
    @classmethod
    def validate_target_type(cls, v):
        """대상 타입 검증"""
        allowed_types = ["branch", "staff", "service"]
        if v not in allowed_types:
            raise ValueError(f"target_type은 {', '.join(allowed_types)} 중 하나여야 합니다")
        return v

    class Config:
        json_schema_extra = {
            "example": {
                "target_type": "branch",
                "target_id": "550e8400-e29b-41d4-a716-446655440000",
                "group_name": "자주 가는 지점",
                "notes": "집에서 가장 가까운 지점"
            }
        }


class FavoriteUpdate(BaseModel):
    """
    즐겨찾기 수정 요청 스키마

    그룹명, 메모를 수정합니다.
    """
    group_name: Optional[str] = Field(None, max_length=100, description="그룹명")
    notes: Optional[str] = Field(None, max_length=500, description="메모")

    class Config:
        json_schema_extra = {
            "example": {
                "group_name": "VIP 지점",
                "notes": "서비스 품질이 좋은 지점"
            }
        }


class FavoriteTargetBranch(BaseModel):
    """즐겨찾기 대상 - 지점 정보"""
    id: UUID
    name: str
    address: str
    phone: str
    rating: float
    image: Optional[str] = None
    is_open: bool = Field(..., description="현재 영업 중 여부")

    class Config:
        from_attributes = True


class FavoriteTargetStaff(BaseModel):
    """즐겨찾기 대상 - 직원 정보"""
    id: UUID
    name: str
    nickname: Optional[str] = None
    branch_id: UUID
    branch_name: str
    position: str
    rating: float
    specialties: List[str]
    profile_image: Optional[str] = None
    next_available: Optional[datetime] = Field(None, description="다음 예약 가능 시간")

    class Config:
        from_attributes = True


class FavoriteTargetService(BaseModel):
    """즐겨찾기 대상 - 서비스 정보"""
    id: str
    name: str
    category: str
    price: float
    duration: int  # minutes
    description: str
    image: Optional[str] = None

    class Config:
        from_attributes = True


class FavoriteResponse(BaseModel):
    """
    즐겨찾기 응답 스키마

    즐겨찾기 정보를 클라이언트에 반환합니다.
    """
    id: UUID
    user_id: UUID
    target_type: str
    target_id: str
    target: Optional[Dict[str, Any]] = Field(
        None,
        description="대상 객체 정보 (타입에 따라 다름)"
    )
    group_name: Optional[str] = None
    notes: Optional[str] = None
    usage_count: int
    last_used_at: Optional[datetime] = None
    created_at: datetime
    updated_at: datetime

    class Config:
        from_attributes = True
        json_schema_extra = {
            "example": {
                "id": "550e8400-e29b-41d4-a716-446655440000",
                "user_id": "660e8400-e29b-41d4-a716-446655440000",
                "target_type": "branch",
                "target_id": "770e8400-e29b-41d4-a716-446655440000",
                "target": {
                    "id": "770e8400-e29b-41d4-a716-446655440000",
                    "name": "강남점",
                    "address": "서울시 강남구 테헤란로 123",
                    "phone": "02-1234-5678",
                    "rating": 4.8,
                    "is_open": True
                },
                "group_name": "자주 가는 지점",
                "notes": "집에서 가장 가까운 지점",
                "usage_count": 15,
                "last_used_at": "2025-01-20T14:00:00Z",
                "created_at": "2024-12-01T10:00:00Z",
                "updated_at": "2025-01-20T14:00:00Z"
            }
        }


class FavoriteGroup(BaseModel):
    """즐겨찾기 그룹 정보"""
    name: str
    count: int
    color: Optional[str] = Field(None, description="그룹 표시 색상")

    class Config:
        json_schema_extra = {
            "example": {
                "name": "자주 가는 지점",
                "count": 3,
                "color": "#FF6B6B"
            }
        }


class FavoriteListResponse(BaseModel):
    """
    즐겨찾기 목록 응답 스키마

    페이지네이션된 즐겨찾기 목록 및 그룹 정보를 반환합니다.
    """
    total: int = Field(..., description="전체 즐겨찾기 개수")
    page: int = Field(..., description="현재 페이지")
    size: int = Field(..., description="페이지 크기")
    items: List[FavoriteResponse] = Field(..., description="즐겨찾기 목록")
    groups: List[FavoriteGroup] = Field(
        default_factory=list,
        description="그룹 목록"
    )

    class Config:
        json_schema_extra = {
            "example": {
                "total": 25,
                "page": 1,
                "size": 10,
                "items": [],
                "groups": [
                    {
                        "name": "자주 가는 지점",
                        "count": 5,
                        "color": "#FF6B6B"
                    },
                    {
                        "name": "좋아하는 디자인",
                        "count": 8,
                        "color": "#4ECDC4"
                    }
                ]
            }
        }
