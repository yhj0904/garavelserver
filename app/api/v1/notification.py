"""
Notification API Router

알림 관련 REST API 엔드포인트를 제공합니다.

Features:
    - 알림 목록 조회 (GET /notifications)
    - 알림 상세 조회 (GET /notifications/{id})
    - 알림 읽음 처리 (PATCH /notifications/{id})
    - 전체 읽음 처리 (POST /notifications/mark-all-read)
    - 알림 삭제 (DELETE /notifications/{id})
    - 알림 통계 (GET /notifications/stats)
"""
from typing import Optional
from uuid import UUID

from fastapi import APIRouter, Depends, HTTPException, status, Query
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.database import get_db
from app.core.deps import get_current_user
from app.models.user import User
from app.services.notification import NotificationService
from app.schemas.notification import (
    NotificationResponse,
    NotificationListResponse,
    NotificationUpdate,
    NotificationStats,
    BulkReadRequest
)

router = APIRouter()


def _map_notification_to_response(notification) -> NotificationResponse:
    """
    Notification 모델을 NotificationResponse 스키마로 변환

    Args:
        notification: Notification 모델 인스턴스

    Returns:
        NotificationResponse: 변환된 응답 스키마
    """
    return NotificationResponse(
        id=notification.id,
        user_id=notification.user_id,
        type=notification.type,
        channel=notification.channel,
        category=notification.category,
        title=notification.title,
        message=notification.message,
        data=notification.data or {},
        is_read=notification.is_read,
        is_important=notification.is_important,
        read_at=notification.read_at,
        expires_at=notification.expires_at,
        action_url=notification.action_url,
        created_at=notification.created_at,
        updated_at=notification.updated_at
    )


@router.get(
    "",
    response_model=NotificationListResponse,
    summary="알림 목록 조회",
    description="""
    사용자의 알림 목록을 조회합니다.

    ## 기능
    - 페이지네이션 지원 (page, size)
    - 읽음/안읽음 필터링 (is_read)
    - 타입별 필터링 (type)
    - 중요 알림 필터링 (is_important)
    - 만료된 알림 자동 제외
    - 중요 알림 우선 정렬, 최신순 정렬

    ## 응답 정보
    - 전체 알림 개수
    - 안읽은 알림 개수
    - 알림 목록

    ## 정렬 순서
    1. 중요 알림 우선 (is_important = True)
    2. 최신순 (created_at DESC)
    """
)
async def get_notifications(
    page: int = Query(1, ge=1, description="페이지 번호"),
    size: int = Query(20, ge=1, le=100, description="페이지 크기"),
    is_read: Optional[bool] = Query(None, description="읽음 여부 필터"),
    type: Optional[str] = Query(None, description="알림 타입 필터 (booking, payment, event, system)"),
    is_important: Optional[bool] = Query(None, description="중요 알림 필터"),
    current_user: User = Depends(get_current_user),
    db: AsyncSession = Depends(get_db)
):
    """
    알림 목록 조회 엔드포인트

    Args:
        page: 페이지 번호
        size: 페이지 크기
        is_read: 읽음 여부 필터 (선택)
        type: 알림 타입 필터 (선택)
        is_important: 중요 알림 필터 (선택)
        current_user: 현재 로그인한 사용자
        db: 데이터베이스 세션

    Returns:
        NotificationListResponse: 페이지네이션된 알림 목록
    """
    service = NotificationService(db)
    skip = (page - 1) * size

    notifications, total, unread_count = await service.get_notifications(
        user_id=current_user.id,
        is_read=is_read,
        type=type,
        is_important=is_important,
        skip=skip,
        limit=size
    )

    return NotificationListResponse(
        total=total,
        unread_count=unread_count,
        page=page,
        size=size,
        items=[_map_notification_to_response(n) for n in notifications]
    )


@router.get(
    "/stats",
    response_model=NotificationStats,
    summary="알림 통계 조회",
    description="""
    사용자의 알림 통계를 조회합니다.

    ## 제공 정보
    - 전체 알림 개수
    - 안읽은 알림 개수
    - 안읽은 중요 알림 개수
    - 타입별 안읽은 알림 개수
    - 카테고리별 안읽은 알림 개수

    ## 사용 시나리오
    - 알림 뱃지 표시
    - 알림 센터 헤더 정보
    - 푸시 알림 설정 화면
    """
)
async def get_notification_stats(
    current_user: User = Depends(get_current_user),
    db: AsyncSession = Depends(get_db)
):
    """
    알림 통계 조회 엔드포인트

    Args:
        current_user: 현재 로그인한 사용자
        db: 데이터베이스 세션

    Returns:
        NotificationStats: 알림 통계 정보
    """
    service = NotificationService(db)
    stats = await service.get_stats(current_user.id)
    return NotificationStats(**stats)


@router.get(
    "/{notification_id}",
    response_model=NotificationResponse,
    summary="알림 상세 조회",
    description="""
    특정 알림의 상세 정보를 조회합니다.

    ## 작동 방식
    - 알림 조회 시 자동으로 읽음 처리되지 않음
    - 명시적으로 읽음 처리하려면 PATCH 엔드포인트 사용

    ## 권한
    - 본인의 알림만 조회 가능
    """
)
async def get_notification(
    notification_id: UUID,
    current_user: User = Depends(get_current_user),
    db: AsyncSession = Depends(get_db)
):
    """
    알림 상세 조회 엔드포인트

    Args:
        notification_id: 알림 ID
        current_user: 현재 로그인한 사용자
        db: 데이터베이스 세션

    Returns:
        NotificationResponse: 알림 상세 정보

    Raises:
        HTTPException 404: 알림을 찾을 수 없음
    """
    service = NotificationService(db)
    notification = await service.get_notification(notification_id, current_user.id)

    if not notification:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="알림을 찾을 수 없습니다"
        )

    return _map_notification_to_response(notification)


@router.patch(
    "/{notification_id}",
    response_model=NotificationResponse,
    summary="알림 읽음 처리",
    description="""
    알림을 읽음 상태로 변경합니다.

    ## 작동 방식
    1. is_read를 True로 변경
    2. read_at에 현재 시간 기록

    ## 제약사항
    - 본인의 알림만 수정 가능
    - 이미 읽은 알림을 다시 읽음 처리해도 무방

    ## 권한
    - 인증된 사용자 (본인만)
    """
)
async def mark_notification_as_read(
    notification_id: UUID,
    current_user: User = Depends(get_current_user),
    db: AsyncSession = Depends(get_db)
):
    """
    알림 읽음 처리 엔드포인트

    Args:
        notification_id: 알림 ID
        current_user: 현재 로그인한 사용자
        db: 데이터베이스 세션

    Returns:
        NotificationResponse: 읽음 처리된 알림 정보

    Raises:
        HTTPException 404: 알림을 찾을 수 없음
    """
    service = NotificationService(db)
    notification = await service.mark_as_read(notification_id, current_user.id)
    return _map_notification_to_response(notification)


@router.post(
    "/mark-all-read",
    response_model=dict,
    summary="전체 읽음 처리",
    description="""
    안읽은 알림을 모두 읽음 처리하거나, 선택한 알림들을 읽음 처리합니다.

    ## 작동 방식
    - notification_ids가 없으면: 모든 안읽은 알림을 읽음 처리
    - notification_ids가 있으면: 해당 알림들만 읽음 처리

    ## 응답
    - count: 읽음 처리된 알림 개수

    ## 사용 시나리오
    - "모두 읽음" 버튼 클릭 시
    - 여러 알림 선택 후 일괄 읽음 처리

    ## 권한
    - 인증된 사용자
    """
)
async def mark_all_as_read(
    request: BulkReadRequest = BulkReadRequest(),
    current_user: User = Depends(get_current_user),
    db: AsyncSession = Depends(get_db)
):
    """
    전체 읽음 처리 엔드포인트

    Args:
        request: 읽음 처리할 알림 ID 리스트 (선택)
        current_user: 현재 로그인한 사용자
        db: 데이터베이스 세션

    Returns:
        dict: 읽음 처리된 알림 개수
    """
    service = NotificationService(db)
    count = await service.mark_all_as_read(
        user_id=current_user.id,
        notification_ids=request.notification_ids
    )

    return {
        "success": True,
        "count": count,
        "message": f"{count}개의 알림을 읽음 처리했습니다."
    }


@router.delete(
    "/{notification_id}",
    response_model=NotificationResponse,
    summary="알림 삭제",
    description="""
    알림을 삭제합니다.

    ## 작동 방식
    - 하드 삭제 (데이터베이스에서 완전히 제거)
    - 삭제 후 복구 불가

    ## 제약사항
    - 본인의 알림만 삭제 가능

    ## 사용 시나리오
    - 더 이상 필요 없는 알림 제거
    - 알림 센터 정리

    ## 권한
    - 인증된 사용자 (본인만)
    """
)
async def delete_notification(
    notification_id: UUID,
    current_user: User = Depends(get_current_user),
    db: AsyncSession = Depends(get_db)
):
    """
    알림 삭제 엔드포인트

    Args:
        notification_id: 알림 ID
        current_user: 현재 로그인한 사용자
        db: 데이터베이스 세션

    Returns:
        NotificationResponse: 삭제된 알림 정보

    Raises:
        HTTPException 404: 알림을 찾을 수 없음
    """
    service = NotificationService(db)
    notification = await service.delete_notification(notification_id, current_user.id)
    return _map_notification_to_response(notification)
