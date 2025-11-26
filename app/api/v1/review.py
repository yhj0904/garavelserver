"""
Review API Router

리뷰 관련 REST API 엔드포인트를 제공합니다.

Features:
    - 리뷰 작성 (POST /reviews)
    - 리뷰 목록 조회 (GET /reviews)
    - 리뷰 상세 조회 (GET /reviews/{id})
    - 리뷰 수정 (PATCH /reviews/{id})
    - 리뷰 삭제 (DELETE /reviews/{id})
    - 관리자 답변 (POST /reviews/{id}/reply)
    - 리뷰 통계 (GET /reviews/stats)
    - 리뷰 좋아요 (POST /reviews/{id}/like)
"""
from typing import Optional
from uuid import UUID

from fastapi import APIRouter, Depends, HTTPException, status, Query
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.database import get_db
from app.core.deps import get_current_user
from app.models.user import User
from app.services.review import ReviewService
from app.schemas.review import (
    ReviewCreate,
    ReviewUpdate,
    ReviewResponse,
    ReviewListResponse,
    AdminReplyCreate,
    ReviewStats
)

router = APIRouter()


def _map_review_to_response(review) -> ReviewResponse:
    """
    Review 모델을 ReviewResponse 스키마로 변환

    Args:
        review: Review 모델 인스턴스

    Returns:
        ReviewResponse: 변환된 응답 스키마
    """
    return ReviewResponse(
        id=review.id,
        booking_id=review.booking_id,
        user_id=review.user_id,
        user_name=review.user.name if review.user else "익명",
        branch_id=review.branch_id,
        branch_name=review.booking.branch.name if review.booking and review.booking.branch else "Unknown",
        rating=review.rating,
        service_rating=review.service_rating or {},
        content=review.content,
        tags=review.tags or [],
        images=review.images or [],
        likes_count=review.likes_count,
        is_featured=review.is_featured,
        admin_reply=review.admin_reply,
        admin_reply_at=review.admin_reply_at,
        is_visible=review.is_visible,
        created_at=review.created_at,
        updated_at=review.updated_at
    )


@router.post(
    "",
    response_model=ReviewResponse,
    status_code=status.HTTP_201_CREATED,
    summary="리뷰 작성",
    description="""
    예약 완료 후 리뷰를 작성합니다.

    ## 작동 방식
    1. 예약 완료 여부 확인 (COMPLETED 상태)
    2. 중복 리뷰 검증 (예약당 1개의 리뷰만 작성 가능)
    3. 평점 및 리뷰 내용 검증
    4. 리뷰 생성

    ## 제약사항
    - 본인의 예약에만 리뷰 작성 가능
    - 완료된 예약에만 리뷰 작성 가능
    - 예약당 1개의 리뷰만 작성 가능
    - 리뷰 내용은 최소 10자 이상

    ## 권한
    - 인증된 사용자
    """
)
async def create_review(
    review_data: ReviewCreate,
    current_user: User = Depends(get_current_user),
    db: AsyncSession = Depends(get_db)
):
    """
    리뷰 작성 엔드포인트

    Args:
        review_data: 리뷰 작성 데이터
        current_user: 현재 로그인한 사용자
        db: 데이터베이스 세션

    Returns:
        ReviewResponse: 생성된 리뷰 정보

    Raises:
        HTTPException 404: 예약을 찾을 수 없음
        HTTPException 400: 예약이 완료되지 않음 또는 이미 리뷰 작성됨
        HTTPException 403: 본인의 예약이 아님
    """
    service = ReviewService(db)
    review = await service.create_review(current_user.id, review_data)
    return _map_review_to_response(review)


@router.get(
    "",
    response_model=ReviewListResponse,
    summary="리뷰 목록 조회",
    description="""
    리뷰 목록을 조회합니다.

    ## 기능
    - 페이지네이션 지원 (page, size)
    - 지점별 필터링 (branch_id)
    - 사용자별 필터링 (user_id)
    - 평점별 필터링 (rating)
    - 정렬 (최신순, 평점순, 좋아요순)
    - 평균 평점 및 평점 분포 제공

    ## 정렬 옵션
    - created_at: 최신순 (기본값)
    - rating: 평점 높은 순
    - likes_count: 좋아요 많은 순
    """
)
async def get_reviews(
    page: int = Query(1, ge=1, description="페이지 번호"),
    size: int = Query(10, ge=1, le=100, description="페이지 크기"),
    branch_id: Optional[UUID] = Query(None, description="지점 ID 필터"),
    user_id: Optional[UUID] = Query(None, description="사용자 ID 필터"),
    rating: Optional[int] = Query(None, ge=1, le=5, description="평점 필터"),
    sort_by: str = Query("created_at", description="정렬 기준 (created_at, rating, likes_count)"),
    db: AsyncSession = Depends(get_db)
):
    """
    리뷰 목록 조회 엔드포인트

    Args:
        page: 페이지 번호
        size: 페이지 크기
        branch_id: 지점 ID 필터 (선택)
        user_id: 사용자 ID 필터 (선택)
        rating: 평점 필터 (선택)
        sort_by: 정렬 기준
        db: 데이터베이스 세션

    Returns:
        ReviewListResponse: 페이지네이션된 리뷰 목록 및 통계
    """
    service = ReviewService(db)
    skip = (page - 1) * size

    reviews, total = await service.get_reviews(
        branch_id=branch_id,
        user_id=user_id,
        rating=rating,
        skip=skip,
        limit=size,
        sort_by=sort_by
    )

    # 통계 정보 계산 (해당 필터 조건에서)
    stats = await service.get_review_stats(branch_id=branch_id)

    return ReviewListResponse(
        total=total,
        page=page,
        size=size,
        items=[_map_review_to_response(review) for review in reviews],
        average_rating=stats.get("average_rating"),
        rating_distribution=stats.get("rating_distribution")
    )


@router.get(
    "/stats",
    response_model=ReviewStats,
    summary="리뷰 통계 조회",
    description="""
    특정 지점 또는 전체 리뷰의 통계를 조회합니다.

    ## 제공 정보
    - 전체 리뷰 개수
    - 평균 평점
    - 평점 분포 (1-5점별 개수)
    - 세부 항목별 평균 평점 (quality, cleanliness 등)
    - 최근 리뷰 (최대 5개)
    - 인기 태그 Top 10
    """
)
async def get_review_stats(
    branch_id: Optional[UUID] = Query(None, description="지점 ID (전체 통계는 생략)"),
    db: AsyncSession = Depends(get_db)
):
    """
    리뷰 통계 조회 엔드포인트

    Args:
        branch_id: 지점 ID (선택)
        db: 데이터베이스 세션

    Returns:
        ReviewStats: 리뷰 통계 정보
    """
    service = ReviewService(db)
    stats = await service.get_review_stats(branch_id=branch_id)

    # 최근 리뷰 5개 가져오기
    recent_reviews, _ = await service.get_reviews(
        branch_id=branch_id,
        skip=0,
        limit=5,
        sort_by="created_at"
    )

    return ReviewStats(
        total_reviews=stats["total_reviews"],
        average_rating=stats["average_rating"],
        rating_distribution=stats["rating_distribution"],
        service_ratings=stats["service_ratings"],
        recent_reviews=[_map_review_to_response(r) for r in recent_reviews],
        top_tags=stats["top_tags"]
    )


@router.get(
    "/{review_id}",
    response_model=ReviewResponse,
    summary="리뷰 상세 조회",
    description="""
    특정 리뷰의 상세 정보를 조회합니다.

    ## 제공 정보
    - 리뷰 전체 내용
    - 작성자 정보
    - 평점 (전체 및 세부)
    - 태그 및 이미지
    - 좋아요 수
    - 관리자 답변 (있는 경우)
    """
)
async def get_review(
    review_id: UUID,
    db: AsyncSession = Depends(get_db)
):
    """
    리뷰 상세 조회 엔드포인트

    Args:
        review_id: 리뷰 ID
        db: 데이터베이스 세션

    Returns:
        ReviewResponse: 리뷰 상세 정보

    Raises:
        HTTPException 404: 리뷰를 찾을 수 없음
    """
    service = ReviewService(db)
    review = await service.get_review(review_id)

    if not review:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="리뷰를 찾을 수 없습니다"
        )

    return _map_review_to_response(review)


@router.patch(
    "/{review_id}",
    response_model=ReviewResponse,
    summary="리뷰 수정",
    description="""
    작성한 리뷰를 수정합니다.

    ## 수정 가능 항목
    - 평점 (rating)
    - 세부 평점 (service_rating)
    - 리뷰 내용 (content)
    - 태그 (tags)
    - 이미지 (images)

    ## 제약사항
    - 본인이 작성한 리뷰만 수정 가능
    - 삭제된 리뷰는 수정 불가

    ## 권한
    - 인증된 사용자 (본인만)
    """
)
async def update_review(
    review_id: UUID,
    update_data: ReviewUpdate,
    current_user: User = Depends(get_current_user),
    db: AsyncSession = Depends(get_db)
):
    """
    리뷰 수정 엔드포인트

    Args:
        review_id: 리뷰 ID
        update_data: 수정할 데이터
        current_user: 현재 로그인한 사용자
        db: 데이터베이스 세션

    Returns:
        ReviewResponse: 수정된 리뷰 정보

    Raises:
        HTTPException 404: 리뷰를 찾을 수 없음
        HTTPException 403: 본인의 리뷰가 아님
    """
    service = ReviewService(db)
    review = await service.update_review(review_id, current_user.id, update_data)

    if not review:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="리뷰를 찾을 수 없습니다"
        )

    return _map_review_to_response(review)


@router.delete(
    "/{review_id}",
    response_model=ReviewResponse,
    summary="리뷰 삭제",
    description="""
    작성한 리뷰를 삭제합니다.

    ## 작동 방식
    - 소프트 삭제 (실제 데이터는 유지)
    - is_deleted = True, is_visible = False로 변경
    - 목록 조회에서 제외됨

    ## 제약사항
    - 본인이 작성한 리뷰만 삭제 가능

    ## 권한
    - 인증된 사용자 (본인만)
    """
)
async def delete_review(
    review_id: UUID,
    current_user: User = Depends(get_current_user),
    db: AsyncSession = Depends(get_db)
):
    """
    리뷰 삭제 엔드포인트

    Args:
        review_id: 리뷰 ID
        current_user: 현재 로그인한 사용자
        db: 데이터베이스 세션

    Returns:
        ReviewResponse: 삭제된 리뷰 정보

    Raises:
        HTTPException 404: 리뷰를 찾을 수 없음
        HTTPException 403: 본인의 리뷰가 아님
    """
    service = ReviewService(db)
    review = await service.delete_review(review_id, current_user.id)
    return _map_review_to_response(review)


@router.post(
    "/{review_id}/reply",
    response_model=ReviewResponse,
    summary="관리자 답변 작성",
    description="""
    리뷰에 관리자 답변을 작성합니다.

    ## 작동 방식
    1. 관리자 권한 확인 (branch_manager 또는 master)
    2. 답변 내용 저장
    3. 답변 작성 시간 기록

    ## 권한
    - 지점 관리자 (branch_manager)
    - 마스터 관리자 (master)
    """
)
async def add_admin_reply(
    review_id: UUID,
    reply_data: AdminReplyCreate,
    current_user: User = Depends(get_current_user),
    db: AsyncSession = Depends(get_db)
):
    """
    관리자 답변 작성 엔드포인트

    Args:
        review_id: 리뷰 ID
        reply_data: 답변 데이터
        current_user: 현재 로그인한 관리자
        db: 데이터베이스 세션

    Returns:
        ReviewResponse: 답변이 추가된 리뷰 정보

    Raises:
        HTTPException 404: 리뷰를 찾을 수 없음
        HTTPException 403: 관리자 권한 없음
    """
    service = ReviewService(db)
    review = await service.add_admin_reply(review_id, current_user.id, reply_data)
    return _map_review_to_response(review)


@router.post(
    "/{review_id}/like",
    response_model=ReviewResponse,
    summary="리뷰 좋아요",
    description="""
    리뷰에 좋아요를 추가합니다.

    ## 작동 방식
    - 리뷰의 likes_count를 1 증가
    - 중복 체크는 향후 구현 예정 (현재는 단순 카운트)

    ## 권한
    - 인증된 사용자
    """
)
async def like_review(
    review_id: UUID,
    current_user: User = Depends(get_current_user),
    db: AsyncSession = Depends(get_db)
):
    """
    리뷰 좋아요 엔드포인트

    Args:
        review_id: 리뷰 ID
        current_user: 현재 로그인한 사용자
        db: 데이터베이스 세션

    Returns:
        ReviewResponse: 좋아요가 추가된 리뷰 정보

    Raises:
        HTTPException 404: 리뷰를 찾을 수 없음
    """
    service = ReviewService(db)
    review = await service.like_review(review_id, current_user.id)
    return _map_review_to_response(review)
