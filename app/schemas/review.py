"""
Review Schemas

리뷰 관련 Pydantic 스키마를 정의합니다.

Schemas:
    ReviewCreate: 리뷰 생성 요청
    ReviewUpdate: 리뷰 수정 요청
    ReviewResponse: 리뷰 응답
    ReviewListResponse: 리뷰 목록 응답
    AdminReplyCreate: 관리자 답변 작성

Features:
    - 평점 검증 (1-5)
    - 리뷰 내용 최소/최대 길이 제한
    - 이미지 URL 검증
    - 태그 관리
"""
from typing import List, Optional, Dict, Any
from datetime import datetime
from uuid import UUID
from pydantic import BaseModel, Field, validator, field_validator


class ReviewCreate(BaseModel):
    """
    리뷰 생성 요청 스키마

    리뷰 작성 시 필요한 데이터를 정의합니다.
    """
    booking_id: UUID = Field(..., description="예약 ID")
    rating: int = Field(..., ge=1, le=5, description="전체 평점 (1-5)")
    service_rating: Optional[Dict[str, int]] = Field(
        None,
        description="세부 평점 (quality, cleanliness, professionalism 등)",
        examples=[{"quality": 5, "cleanliness": 5, "professionalism": 4}]
    )
    content: str = Field(
        ...,
        min_length=10,
        max_length=1000,
        description="리뷰 내용"
    )
    tags: Optional[List[str]] = Field(
        default_factory=list,
        description="리뷰 태그",
        examples=[["친절한직원", "깔끔한시설", "실력좋음"]]
    )
    images: Optional[List[str]] = Field(
        default_factory=list,
        description="리뷰 이미지 URL 리스트"
    )

    @field_validator('service_rating')
    @classmethod
    def validate_service_rating(cls, v):
        """세부 평점 검증 (각 항목은 1-5 사이여야 함)"""
        if v:
            for key, value in v.items():
                if not isinstance(value, int) or value < 1 or value > 5:
                    raise ValueError(f"서비스 평점 '{key}'는 1-5 사이의 정수여야 합니다")
        return v

    @field_validator('tags')
    @classmethod
    def validate_tags(cls, v):
        """태그 개수 및 길이 검증"""
        if v:
            if len(v) > 10:
                raise ValueError("태그는 최대 10개까지 가능합니다")
            for tag in v:
                if len(tag) > 20:
                    raise ValueError("각 태그는 최대 20자까지 가능합니다")
        return v

    @field_validator('images')
    @classmethod
    def validate_images(cls, v):
        """이미지 개수 검증"""
        if v and len(v) > 10:
            raise ValueError("이미지는 최대 10개까지 업로드 가능합니다")
        return v

    class Config:
        json_schema_extra = {
            "example": {
                "booking_id": "550e8400-e29b-41d4-a716-446655440000",
                "rating": 5,
                "service_rating": {
                    "quality": 5,
                    "cleanliness": 5,
                    "professionalism": 5,
                    "punctuality": 4
                },
                "content": "정말 만족스러운 서비스였습니다! 직원분도 친절하시고 실력도 좋으시네요.",
                "tags": ["친절한직원", "깔끔한시설", "실력좋음"],
                "images": [
                    "https://s3.amazonaws.com/garavel/reviews/img1.jpg",
                    "https://s3.amazonaws.com/garavel/reviews/img2.jpg"
                ]
            }
        }


class ReviewUpdate(BaseModel):
    """
    리뷰 수정 요청 스키마

    기존 리뷰를 수정할 때 사용합니다.
    모든 필드가 선택적입니다.
    """
    rating: Optional[int] = Field(None, ge=1, le=5, description="전체 평점 (1-5)")
    service_rating: Optional[Dict[str, int]] = Field(None, description="세부 평점")
    content: Optional[str] = Field(
        None,
        min_length=10,
        max_length=1000,
        description="리뷰 내용"
    )
    tags: Optional[List[str]] = Field(None, description="리뷰 태그")
    images: Optional[List[str]] = Field(None, description="리뷰 이미지 URL 리스트")

    @field_validator('service_rating')
    @classmethod
    def validate_service_rating(cls, v):
        """세부 평점 검증"""
        if v:
            for key, value in v.items():
                if not isinstance(value, int) or value < 1 or value > 5:
                    raise ValueError(f"서비스 평점 '{key}'는 1-5 사이의 정수여야 합니다")
        return v

    class Config:
        json_schema_extra = {
            "example": {
                "rating": 4,
                "content": "수정된 리뷰 내용입니다."
            }
        }


class AdminReplyCreate(BaseModel):
    """
    관리자 답변 작성 요청 스키마

    리뷰에 대한 관리자(지점 매니저) 답변을 작성합니다.
    """
    reply: str = Field(
        ...,
        min_length=5,
        max_length=500,
        description="관리자 답변 내용"
    )

    class Config:
        json_schema_extra = {
            "example": {
                "reply": "소중한 리뷰 감사합니다! 앞으로도 더 나은 서비스로 보답하겠습니다."
            }
        }


class ReviewResponse(BaseModel):
    """
    리뷰 응답 스키마

    리뷰 정보를 클라이언트에 반환할 때 사용합니다.
    """
    id: UUID
    booking_id: UUID
    user_id: UUID
    user_name: str = Field(..., description="작성자 이름 (익명 처리 가능)")
    branch_id: UUID
    branch_name: str

    # 평점
    rating: int
    service_rating: Dict[str, int]

    # 내용
    content: str
    tags: List[str]
    images: List[str]

    # 상호작용
    likes_count: int
    is_featured: bool

    # 관리자 답변
    admin_reply: Optional[str] = None
    admin_reply_at: Optional[datetime] = None

    # 상태
    is_visible: bool

    # 타임스탬프
    created_at: datetime
    updated_at: datetime

    class Config:
        from_attributes = True
        json_schema_extra = {
            "example": {
                "id": "550e8400-e29b-41d4-a716-446655440000",
                "booking_id": "660e8400-e29b-41d4-a716-446655440000",
                "user_id": "770e8400-e29b-41d4-a716-446655440000",
                "user_name": "홍길동",
                "branch_id": "880e8400-e29b-41d4-a716-446655440000",
                "branch_name": "강남점",
                "rating": 5,
                "service_rating": {
                    "quality": 5,
                    "cleanliness": 5,
                    "professionalism": 5
                },
                "content": "매우 만족스러운 서비스였습니다!",
                "tags": ["친절한직원", "깔끔한시설"],
                "images": ["https://s3.../img1.jpg"],
                "likes_count": 12,
                "is_featured": True,
                "admin_reply": "감사합니다!",
                "admin_reply_at": "2025-01-20T15:00:00Z",
                "is_visible": True,
                "created_at": "2025-01-20T14:00:00Z",
                "updated_at": "2025-01-20T14:30:00Z"
            }
        }


class ReviewListResponse(BaseModel):
    """
    리뷰 목록 응답 스키마

    페이지네이션된 리뷰 목록을 반환합니다.
    """
    total: int = Field(..., description="전체 리뷰 개수")
    page: int = Field(..., description="현재 페이지")
    size: int = Field(..., description="페이지 크기")
    items: List[ReviewResponse] = Field(..., description="리뷰 목록")

    # 통계 정보
    average_rating: Optional[float] = Field(None, description="평균 평점")
    rating_distribution: Optional[Dict[str, int]] = Field(
        None,
        description="평점 분포",
        examples=[{"5": 50, "4": 30, "3": 15, "2": 3, "1": 2}]
    )

    class Config:
        json_schema_extra = {
            "example": {
                "total": 100,
                "page": 1,
                "size": 10,
                "items": [],
                "average_rating": 4.5,
                "rating_distribution": {
                    "5": 50,
                    "4": 30,
                    "3": 15,
                    "2": 3,
                    "1": 2
                }
            }
        }


class ReviewStats(BaseModel):
    """
    리뷰 통계 응답 스키마

    특정 지점/직원의 리뷰 통계를 반환합니다.
    """
    total_reviews: int
    average_rating: float
    rating_distribution: Dict[str, int]
    service_ratings: Dict[str, float]  # 세부 항목별 평균
    recent_reviews: List[ReviewResponse]
    top_tags: List[Dict[str, Any]]  # [{"tag": "친절", "count": 50}]

    class Config:
        json_schema_extra = {
            "example": {
                "total_reviews": 100,
                "average_rating": 4.5,
                "rating_distribution": {
                    "5": 50,
                    "4": 30,
                    "3": 15,
                    "2": 3,
                    "1": 2
                },
                "service_ratings": {
                    "quality": 4.6,
                    "cleanliness": 4.7,
                    "professionalism": 4.5
                },
                "recent_reviews": [],
                "top_tags": [
                    {"tag": "친절한직원", "count": 50},
                    {"tag": "깔끔한시설", "count": 45},
                    {"tag": "실력좋음", "count": 40}
                ]
            }
        }
