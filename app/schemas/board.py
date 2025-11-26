"""
Board Schemas

게시판 API의 요청/응답 스키마를 정의합니다.

Schemas:
    - BoardCreate: 게시글 작성 요청
    - BoardUpdate: 게시글 수정 요청
    - BoardResponse: 게시글 응답
    - BoardListResponse: 게시글 목록 응답
    - BoardStats: 게시판 통계
    - CommentCreate: 댓글 작성 요청
    - CommentUpdate: 댓글 수정 요청
    - CommentResponse: 댓글 응답
"""
from typing import Optional, List
from datetime import datetime
from uuid import UUID
from pydantic import BaseModel, Field, field_validator

from app.models.board import BoardCategory


class BoardCreate(BaseModel):
    """
    게시글 작성 요청 스키마

    Attributes:
        category: 게시판 카테고리
        title: 제목 (5-200자)
        content: 내용 (10자 이상)
        images: 이미지 URL 목록 (최대 10개)
        attachments: 첨부파일 정보
        tags: 태그 목록 (최대 10개)
    """
    category: BoardCategory = Field(..., description="게시판 카테고리")
    title: str = Field(
        ...,
        min_length=5,
        max_length=200,
        description="제목 (5-200자)",
        examples=["레드 네일 아트 후기"]
    )
    content: str = Field(
        ...,
        min_length=10,
        description="내용 (10자 이상)",
        examples=["오늘 네일샵에서 받은 레드 네일 아트입니다. 너무 예뻐요!"]
    )
    images: Optional[List[str]] = Field(
        default=None,
        max_length=10,
        description="이미지 URL 목록 (최대 10개)"
    )
    attachments: Optional[List[dict]] = Field(
        default=None,
        description="첨부파일 목록 (name, url, size)"
    )
    tags: Optional[List[str]] = Field(
        default=None,
        max_length=10,
        description="태그 목록 (최대 10개)"
    )

    @field_validator("tags")
    @classmethod
    def validate_tags(cls, v):
        """태그 유효성 검증"""
        if v:
            if len(v) > 10:
                raise ValueError("태그는 최대 10개까지 입력할 수 있습니다")
            for tag in v:
                if len(tag) > 20:
                    raise ValueError("각 태그는 20자를 초과할 수 없습니다")
        return v

    class Config:
        json_schema_extra = {
            "example": {
                "category": "gallery",
                "title": "레드 네일 아트 후기",
                "content": "강남점에서 받은 레드 네일 아트입니다. 디자이너님이 정말 섬세하게 작업해주셨어요!",
                "images": [
                    "https://example.com/images/nail1.jpg",
                    "https://example.com/images/nail2.jpg"
                ],
                "tags": ["레드", "네일아트", "강남점"]
            }
        }


class BoardUpdate(BaseModel):
    """
    게시글 수정 요청 스키마

    모든 필드가 선택사항입니다.
    """
    title: Optional[str] = Field(
        None,
        min_length=5,
        max_length=200,
        description="제목"
    )
    content: Optional[str] = Field(
        None,
        min_length=10,
        description="내용"
    )
    images: Optional[List[str]] = Field(
        None,
        max_length=10,
        description="이미지 URL 목록"
    )
    attachments: Optional[List[dict]] = Field(
        None,
        description="첨부파일 목록"
    )
    tags: Optional[List[str]] = Field(
        None,
        max_length=10,
        description="태그 목록"
    )


class BoardResponse(BaseModel):
    """
    게시글 응답 스키마

    Attributes:
        id: 게시글 ID
        category: 카테고리
        user_id: 작성자 ID
        user_name: 작성자 이름
        user_nickname: 작성자 닉네임
        title: 제목
        content: 내용
        images: 이미지 목록
        attachments: 첨부파일 목록
        tags: 태그 목록
        views: 조회수
        likes_count: 좋아요 수
        comments_count: 댓글 수
        is_pinned: 고정 여부
        is_hidden: 숨김 여부
        created_at: 작성 시간
        updated_at: 수정 시간
    """
    id: UUID
    category: BoardCategory
    user_id: UUID
    user_name: str = Field(..., description="작성자 이름")
    user_nickname: Optional[str] = Field(None, description="작성자 닉네임")
    title: str
    content: str
    images: List[str] = Field(default_factory=list)
    attachments: List[dict] = Field(default_factory=list)
    tags: List[str] = Field(default_factory=list)
    views: int
    likes_count: int
    comments_count: int
    is_pinned: bool
    is_hidden: bool
    created_at: datetime
    updated_at: datetime

    class Config:
        from_attributes = True


class BoardListResponse(BaseModel):
    """
    게시글 목록 응답 스키마

    페이지네이션을 포함한 게시글 목록을 반환합니다.
    """
    total: int = Field(..., description="전체 게시글 수")
    page: int = Field(..., description="현재 페이지 번호")
    size: int = Field(..., description="페이지 크기")
    items: List[BoardResponse] = Field(..., description="게시글 목록")


class BoardStats(BaseModel):
    """
    게시판 통계 스키마

    Attributes:
        total_posts: 전체 게시글 수
        by_category: 카테고리별 게시글 수
        total_views: 총 조회수
        total_likes: 총 좋아요 수
        total_comments: 총 댓글 수
        popular_tags: 인기 태그 Top 10
        recent_posts: 최근 게시글 (5개)
    """
    total_posts: int
    by_category: dict
    total_views: int
    total_likes: int
    total_comments: int
    popular_tags: List[dict]  # [{"tag": "네일아트", "count": 50}]
    recent_posts: List[BoardResponse]


class CommentCreate(BaseModel):
    """
    댓글 작성 요청 스키마

    Attributes:
        content: 댓글 내용 (2자 이상)
        parent_id: 부모 댓글 ID (대댓글인 경우)
    """
    content: str = Field(
        ...,
        min_length=2,
        max_length=1000,
        description="댓글 내용 (2-1000자)",
        examples=["정말 예쁘네요!"]
    )
    parent_id: Optional[UUID] = Field(
        None,
        description="부모 댓글 ID (대댓글인 경우)"
    )

    class Config:
        json_schema_extra = {
            "example": {
                "content": "정말 예쁘네요! 어느 지점에서 하셨나요?",
                "parent_id": None
            }
        }


class CommentUpdate(BaseModel):
    """
    댓글 수정 요청 스키마
    """
    content: str = Field(
        ...,
        min_length=2,
        max_length=1000,
        description="댓글 내용"
    )


class CommentResponse(BaseModel):
    """
    댓글 응답 스키마

    Attributes:
        id: 댓글 ID
        board_id: 게시글 ID
        user_id: 작성자 ID
        user_name: 작성자 이름
        user_nickname: 작성자 닉네임
        parent_id: 부모 댓글 ID
        content: 내용
        likes_count: 좋아요 수
        is_deleted: 삭제 여부
        created_at: 작성 시간
        updated_at: 수정 시간
        replies: 대댓글 목록
    """
    id: UUID
    board_id: UUID
    user_id: UUID
    user_name: str
    user_nickname: Optional[str] = None
    parent_id: Optional[UUID] = None
    content: str
    likes_count: int
    is_deleted: bool
    created_at: datetime
    updated_at: datetime
    replies: List["CommentResponse"] = Field(default_factory=list)

    class Config:
        from_attributes = True


# 순환 참조 해결을 위한 model rebuild
CommentResponse.model_rebuild()


class BoardPinRequest(BaseModel):
    """
    게시글 고정/고정 해제 요청 스키마
    """
    is_pinned: bool = Field(..., description="고정 여부")


class BoardHideRequest(BaseModel):
    """
    게시글 숨김/숨김 해제 요청 스키마
    """
    is_hidden: bool = Field(..., description="숨김 여부")
    reason: Optional[str] = Field(None, description="숨김 사유")
