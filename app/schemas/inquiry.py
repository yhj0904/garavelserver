"""
Inquiry (QnA) Schemas

문의 관련 Pydantic 스키마를 정의합니다.

Schemas:
    InquiryCreate: 문의 작성 요청
    InquiryUpdate: 문의 수정 요청
    AdminReplyCreate: 관리자 답변 작성 요청
    InquiryResponse: 문의 응답
    InquiryListResponse: 문의 목록 응답

Features:
    - 문의 작성/수정/삭제
    - 관리자 답변 시스템
    - 카테고리별 분류
    - 첨부파일 지원
"""
from typing import List, Optional
from datetime import datetime
from uuid import UUID
from pydantic import BaseModel, Field

from app.models.inquiry import InquiryStatus, InquiryCategory


class InquiryCreate(BaseModel):
    """
    문의 작성 요청 스키마

    고객이 새로운 문의를 작성합니다.
    """
    category: InquiryCategory = Field(..., description="문의 카테고리")
    title: str = Field(..., min_length=5, max_length=200, description="문의 제목")
    content: str = Field(..., min_length=10, max_length=2000, description="문의 내용")
    branch_id: Optional[UUID] = Field(None, description="관련 지점 ID")
    booking_id: Optional[UUID] = Field(None, description="관련 예약 ID")
    attachments: Optional[List[str]] = Field(
        default_factory=list,
        description="첨부파일 URL 리스트",
        max_length=5
    )

    class Config:
        json_schema_extra = {
            "example": {
                "category": "booking",
                "title": "예약 취소 문의드립니다",
                "content": "다음 주 월요일 예약을 취소하고 싶은데 어떻게 하나요?",
                "branch_id": "550e8400-e29b-41d4-a716-446655440000",
                "booking_id": "660e8400-e29b-41d4-a716-446655440000",
                "attachments": ["https://s3.../inquiry/attachment1.jpg"]
            }
        }


class InquiryUpdate(BaseModel):
    """
    문의 수정 요청 스키마

    작성자가 자신의 문의를 수정합니다.
    """
    title: Optional[str] = Field(None, min_length=5, max_length=200, description="문의 제목")
    content: Optional[str] = Field(None, min_length=10, max_length=2000, description="문의 내용")
    category: Optional[InquiryCategory] = Field(None, description="문의 카테고리")
    attachments: Optional[List[str]] = Field(None, description="첨부파일 URL 리스트")

    class Config:
        json_schema_extra = {
            "example": {
                "title": "예약 취소 및 환불 문의드립니다",
                "content": "다음 주 월요일 예약을 취소하고 환불받고 싶습니다."
            }
        }


class AdminReplyCreate(BaseModel):
    """
    관리자 답변 작성 요청 스키마

    관리자가 문의에 답변을 작성합니다.
    """
    admin_reply: str = Field(..., min_length=10, max_length=2000, description="답변 내용")
    status: Optional[InquiryStatus] = Field(
        InquiryStatus.ANSWERED,
        description="답변 후 상태 (기본: ANSWERED)"
    )

    class Config:
        json_schema_extra = {
            "example": {
                "admin_reply": "안녕하세요. 예약 취소는 마이페이지 > 예약 내역에서 가능합니다. 예약일 24시간 전까지 취소 시 100% 환불됩니다.",
                "status": "answered"
            }
        }


class InquiryResponse(BaseModel):
    """
    문의 응답 스키마

    문의 정보를 클라이언트에 반환합니다.
    """
    id: UUID
    inquiry_number: str
    user_id: UUID
    branch_id: Optional[UUID] = None
    booking_id: Optional[UUID] = None
    category: InquiryCategory
    status: InquiryStatus
    title: str
    content: str
    attachments: List[str]
    admin_reply: Optional[str] = None
    admin_reply_by: Optional[UUID] = None
    replied_at: Optional[datetime] = None
    is_public: bool
    views: int
    created_at: datetime
    updated_at: datetime

    # 추가 정보 (서비스 레이어에서 채움)
    user_name: Optional[str] = None
    branch_name: Optional[str] = None
    booking_number: Optional[str] = None
    admin_name: Optional[str] = None

    class Config:
        from_attributes = True
        json_schema_extra = {
            "example": {
                "id": "550e8400-e29b-41d4-a716-446655440000",
                "inquiry_number": "I20250126001",
                "user_id": "660e8400-e29b-41d4-a716-446655440000",
                "branch_id": "770e8400-e29b-41d4-a716-446655440000",
                "booking_id": None,
                "category": "booking",
                "status": "answered",
                "title": "예약 취소 문의드립니다",
                "content": "다음 주 월요일 예약을 취소하고 싶습니다.",
                "attachments": [],
                "admin_reply": "안녕하세요. 예약 취소는 마이페이지에서 가능합니다.",
                "admin_reply_by": "880e8400-e29b-41d4-a716-446655440000",
                "replied_at": "2025-01-26T15:30:00Z",
                "is_public": False,
                "views": 5,
                "created_at": "2025-01-26T10:00:00Z",
                "updated_at": "2025-01-26T15:30:00Z",
                "user_name": "김고객",
                "branch_name": "강남점",
                "booking_number": None,
                "admin_name": "박관리자"
            }
        }


class InquiryListResponse(BaseModel):
    """
    문의 목록 응답 스키마

    페이지네이션된 문의 목록을 반환합니다.
    """
    total: int = Field(..., description="전체 문의 개수")
    page: int = Field(..., description="현재 페이지")
    size: int = Field(..., description="페이지 크기")
    items: List[InquiryResponse] = Field(..., description="문의 목록")

    class Config:
        json_schema_extra = {
            "example": {
                "total": 150,
                "page": 1,
                "size": 20,
                "items": []
            }
        }
