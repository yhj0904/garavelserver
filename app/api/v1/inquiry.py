"""
Inquiry (QnA) API Router

문의 관련 REST API 엔드포인트를 제공합니다.

Features:
    - 문의 작성/조회/수정/삭제 (CRUD)
    - 관리자 답변 작성
    - 카테고리별 필터링
    - 상태 관리
"""
from typing import Optional
from uuid import UUID
from fastapi import APIRouter, Depends, HTTPException, status, Query
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.database import get_db
from app.core.deps import get_current_user
from app.models.user import User
from app.models.inquiry import InquiryStatus, InquiryCategory
from app.services.inquiry import InquiryService
from app.schemas.inquiry import (
    InquiryCreate,
    InquiryUpdate,
    AdminReplyCreate,
    InquiryResponse
)

router = APIRouter()


@router.post(
    "",
    response_model=InquiryResponse,
    status_code=status.HTTP_201_CREATED,
    summary="문의 작성",
    description="""
    새로운 문의를 작성합니다.

    ## 기능
    - 자동 문의 번호 생성 (I + YYYYMMDD + 순번)
    - 카테고리별 분류
    - 예약/지점 연결 지원
    - 첨부파일 지원 (최대 5개)

    ## 권한
    - 인증된 사용자만 가능
    """
)
async def create_inquiry(
    inquiry_data: InquiryCreate,
    current_user: User = Depends(get_current_user),
    db: AsyncSession = Depends(get_db)
):
    """
    문의 작성 엔드포인트

    Args:
        inquiry_data: 문의 작성 데이터
        current_user: 현재 인증된 사용자
        db: 데이터베이스 세션

    Returns:
        InquiryResponse: 생성된 문의 정보
    """
    service = InquiryService(db)
    inquiry = await service.create_inquiry(
        user_id=current_user.id,
        inquiry_data=inquiry_data.model_dump()
    )

    return InquiryResponse(
        id=inquiry.id,
        inquiry_number=inquiry.inquiry_number,
        user_id=inquiry.user_id,
        branch_id=inquiry.branch_id,
        booking_id=inquiry.booking_id,
        category=inquiry.category,
        status=inquiry.status,
        title=inquiry.title,
        content=inquiry.content,
        attachments=inquiry.attachments or [],
        admin_reply=inquiry.admin_reply,
        admin_reply_by=inquiry.admin_reply_by,
        replied_at=inquiry.replied_at,
        is_public=inquiry.is_public,
        views=inquiry.views,
        created_at=inquiry.created_at,
        updated_at=inquiry.updated_at,
        user_name=current_user.name
    )


@router.get(
    "",
    response_model=dict,
    summary="문의 목록 조회",
    description="""
    문의 목록을 조회합니다.

    ## 기능
    - 페이지네이션 지원
    - 카테고리별 필터링
    - 상태별 필터링
    - 검색 기능 (제목, 내용, 문의번호)
    - 본인 문의만 조회 또는 공개 문의 조회

    ## 권한
    - 인증 불필요 (공개 문의만 조회)
    - 인증 시 본인 문의 포함 조회
    """
)
async def get_inquiries(
    page: int = Query(1, ge=1, description="페이지 번호"),
    size: int = Query(20, ge=1, le=100, description="페이지 크기"),
    category: Optional[InquiryCategory] = Query(None, description="카테고리 필터"),
    status: Optional[InquiryStatus] = Query(None, description="상태 필터"),
    search: Optional[str] = Query(None, description="검색어"),
    my_inquiries: bool = Query(False, description="내 문의만 조회"),
    current_user: Optional[User] = Depends(get_current_user),
    db: AsyncSession = Depends(get_db)
):
    """
    문의 목록 조회 엔드포인트

    Args:
        page: 페이지 번호
        size: 페이지 크기
        category: 카테고리 필터
        status: 상태 필터
        search: 검색어
        my_inquiries: 내 문의만 조회 여부
        current_user: 현재 인증된 사용자 (선택)
        db: 데이터베이스 세션

    Returns:
        dict: 페이지네이션된 문의 목록
    """
    service = InquiryService(db)
    skip = (page - 1) * size

    # 내 문의만 조회 시 인증 확인
    user_id = None
    is_public = None

    if my_inquiries:
        if not current_user:
            raise HTTPException(
                status_code=status.HTTP_401_UNAUTHORIZED,
                detail="내 문의 조회는 로그인이 필요합니다"
            )
        user_id = current_user.id
    else:
        # 비로그인 사용자는 공개 문의만 조회
        if not current_user:
            is_public = True

    inquiries, total = await service.get_inquiries(
        skip=skip,
        limit=size,
        user_id=user_id,
        category=category,
        status=status,
        search=search,
        is_public=is_public
    )

    return {
        "total": total,
        "page": page,
        "size": size,
        "items": [
            InquiryResponse(
                id=inquiry.id,
                inquiry_number=inquiry.inquiry_number,
                user_id=inquiry.user_id,
                branch_id=inquiry.branch_id,
                booking_id=inquiry.booking_id,
                category=inquiry.category,
                status=inquiry.status,
                title=inquiry.title,
                content=inquiry.content,
                attachments=inquiry.attachments or [],
                admin_reply=inquiry.admin_reply,
                admin_reply_by=inquiry.admin_reply_by,
                replied_at=inquiry.replied_at,
                is_public=inquiry.is_public,
                views=inquiry.views,
                created_at=inquiry.created_at,
                updated_at=inquiry.updated_at,
                user_name=inquiry.user.name if inquiry.user else None,
                branch_name=inquiry.branch.name if inquiry.branch else None,
                booking_number=inquiry.booking.booking_number if inquiry.booking else None,
                admin_name=inquiry.admin.name if inquiry.admin else None
            )
            for inquiry in inquiries
        ]
    }


@router.get(
    "/{inquiry_id}",
    response_model=InquiryResponse,
    summary="문의 상세 조회",
    description="""
    특정 문의의 상세 정보를 조회합니다.

    ## 기능
    - 조회수 자동 증가
    - 작성자 정보 포함
    - 관련 예약/지점 정보 포함

    ## 권한
    - 공개 문의: 인증 불필요
    - 비공개 문의: 작성자 또는 관리자만 조회 가능
    """
)
async def get_inquiry(
    inquiry_id: UUID,
    current_user: Optional[User] = Depends(get_current_user),
    db: AsyncSession = Depends(get_db)
):
    """
    문의 상세 조회 엔드포인트

    Args:
        inquiry_id: 문의 ID
        current_user: 현재 인증된 사용자 (선택)
        db: 데이터베이스 세션

    Returns:
        InquiryResponse: 문의 상세 정보

    Raises:
        HTTPException 403: 권한 없음
        HTTPException 404: 문의를 찾을 수 없음
    """
    service = InquiryService(db)
    inquiry = await service.get_inquiry(inquiry_id, increment_views=True)

    if not inquiry:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="문의를 찾을 수 없습니다"
        )

    # 비공개 문의는 작성자 또는 관리자만 조회 가능
    if not inquiry.is_public:
        if not current_user:
            raise HTTPException(
                status_code=status.HTTP_403_FORBIDDEN,
                detail="비공개 문의는 로그인이 필요합니다"
            )

        is_owner = inquiry.user_id == current_user.id
        is_admin = current_user.role in ["branch_manager", "master"]

        if not (is_owner or is_admin):
            raise HTTPException(
                status_code=status.HTTP_403_FORBIDDEN,
                detail="본인이 작성한 문의만 조회할 수 있습니다"
            )

    return InquiryResponse(
        id=inquiry.id,
        inquiry_number=inquiry.inquiry_number,
        user_id=inquiry.user_id,
        branch_id=inquiry.branch_id,
        booking_id=inquiry.booking_id,
        category=inquiry.category,
        status=inquiry.status,
        title=inquiry.title,
        content=inquiry.content,
        attachments=inquiry.attachments or [],
        admin_reply=inquiry.admin_reply,
        admin_reply_by=inquiry.admin_reply_by,
        replied_at=inquiry.replied_at,
        is_public=inquiry.is_public,
        views=inquiry.views,
        created_at=inquiry.created_at,
        updated_at=inquiry.updated_at,
        user_name=inquiry.user.name if inquiry.user else None,
        branch_name=inquiry.branch.name if inquiry.branch else None,
        booking_number=inquiry.booking.booking_number if inquiry.booking else None,
        admin_name=inquiry.admin.name if inquiry.admin else None
    )


@router.patch(
    "/{inquiry_id}",
    response_model=InquiryResponse,
    summary="문의 수정",
    description="""
    문의를 수정합니다.

    ## 제한사항
    - 작성자만 수정 가능
    - 답변 완료된 문의는 수정 불가

    ## 권한
    - 작성자만 가능
    """
)
async def update_inquiry(
    inquiry_id: UUID,
    inquiry_data: InquiryUpdate,
    current_user: User = Depends(get_current_user),
    db: AsyncSession = Depends(get_db)
):
    """
    문의 수정 엔드포인트

    Args:
        inquiry_id: 문의 ID
        inquiry_data: 수정 데이터
        current_user: 현재 인증된 사용자
        db: 데이터베이스 세션

    Returns:
        InquiryResponse: 수정된 문의 정보

    Raises:
        HTTPException 403: 권한 없음
        HTTPException 404: 문의를 찾을 수 없음
        HTTPException 400: 수정 불가능한 상태
    """
    service = InquiryService(db)
    update_data = inquiry_data.model_dump(exclude_unset=True)

    inquiry = await service.update_inquiry(
        inquiry_id=inquiry_id,
        user_id=current_user.id,
        update_data=update_data
    )

    return InquiryResponse(
        id=inquiry.id,
        inquiry_number=inquiry.inquiry_number,
        user_id=inquiry.user_id,
        branch_id=inquiry.branch_id,
        booking_id=inquiry.booking_id,
        category=inquiry.category,
        status=inquiry.status,
        title=inquiry.title,
        content=inquiry.content,
        attachments=inquiry.attachments or [],
        admin_reply=inquiry.admin_reply,
        admin_reply_by=inquiry.admin_reply_by,
        replied_at=inquiry.replied_at,
        is_public=inquiry.is_public,
        views=inquiry.views,
        created_at=inquiry.created_at,
        updated_at=inquiry.updated_at,
        user_name=current_user.name
    )


@router.delete(
    "/{inquiry_id}",
    response_model=dict,
    summary="문의 삭제",
    description="""
    문의를 삭제합니다 (소프트 삭제).

    ## 권한
    - 작성자 또는 관리자만 가능
    """
)
async def delete_inquiry(
    inquiry_id: UUID,
    current_user: User = Depends(get_current_user),
    db: AsyncSession = Depends(get_db)
):
    """
    문의 삭제 엔드포인트

    Args:
        inquiry_id: 문의 ID
        current_user: 현재 인증된 사용자
        db: 데이터베이스 세션

    Returns:
        dict: 삭제 성공 메시지

    Raises:
        HTTPException 403: 권한 없음
        HTTPException 404: 문의를 찾을 수 없음
    """
    service = InquiryService(db)
    is_admin = current_user.role in ["branch_manager", "master"]

    await service.delete_inquiry(
        inquiry_id=inquiry_id,
        user_id=current_user.id,
        is_admin=is_admin
    )

    return {
        "message": "문의가 삭제되었습니다",
        "inquiry_id": str(inquiry_id)
    }


@router.post(
    "/{inquiry_id}/reply",
    response_model=InquiryResponse,
    summary="관리자 답변 작성",
    description="""
    문의에 대한 관리자 답변을 작성합니다.

    ## 기능
    - 답변 작성
    - 상태 자동 변경 (ANSWERED)
    - 답변 시각 기록
    - 고객 알림 발송

    ## 권한
    - 관리자만 가능 (branch_manager, master)
    """
)
async def add_admin_reply(
    inquiry_id: UUID,
    reply_data: AdminReplyCreate,
    current_user: User = Depends(get_current_user),
    db: AsyncSession = Depends(get_db)
):
    """
    관리자 답변 작성 엔드포인트

    Args:
        inquiry_id: 문의 ID
        reply_data: 답변 데이터
        current_user: 현재 인증된 사용자
        db: 데이터베이스 세션

    Returns:
        InquiryResponse: 답변이 작성된 문의 정보

    Raises:
        HTTPException 403: 관리자 권한 없음
        HTTPException 404: 문의를 찾을 수 없음
    """
    service = InquiryService(db)
    inquiry = await service.add_admin_reply(
        inquiry_id=inquiry_id,
        admin_user_id=current_user.id,
        admin_reply=reply_data.admin_reply,
        new_status=reply_data.status
    )

    return InquiryResponse(
        id=inquiry.id,
        inquiry_number=inquiry.inquiry_number,
        user_id=inquiry.user_id,
        branch_id=inquiry.branch_id,
        booking_id=inquiry.booking_id,
        category=inquiry.category,
        status=inquiry.status,
        title=inquiry.title,
        content=inquiry.content,
        attachments=inquiry.attachments or [],
        admin_reply=inquiry.admin_reply,
        admin_reply_by=inquiry.admin_reply_by,
        replied_at=inquiry.replied_at,
        is_public=inquiry.is_public,
        views=inquiry.views,
        created_at=inquiry.created_at,
        updated_at=inquiry.updated_at,
        user_name=inquiry.user.name if inquiry.user else None,
        branch_name=inquiry.branch.name if inquiry.branch else None,
        booking_number=inquiry.booking.booking_number if inquiry.booking else None,
        admin_name=current_user.name
    )
