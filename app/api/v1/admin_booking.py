"""
Admin Booking Management API Router

관리자용 예약 관리 REST API 엔드포인트를 제공합니다.

Features:
    - 예약 승인/거절 (POST /admin/bookings/{id}/approve, POST /admin/bookings/{id}/reject)
    - 예약 상태 변경 (PATCH /admin/bookings/{id}/status)
    - 관리자용 예약 목록 (GET /admin/bookings)
    - 달력 뷰 (GET /admin/bookings/calendar)
    - 예약 통계 (GET /admin/bookings/stats)
"""
from typing import Optional
from datetime import date, datetime, timedelta
from uuid import UUID
from fastapi import APIRouter, Depends, HTTPException, status, Query
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.database import get_db
from app.core.deps import get_current_user
from app.models.user import User
from app.models.booking import BookingStatus, PaymentStatus
from app.services.booking import BookingService
from app.schemas.booking import BookingResponse
from app.schemas.admin_booking import (
    BookingApprovalRequest,
    BookingRejectionRequest,
    BookingStatusUpdateRequest,
    BookingCalendarEvent,
    BookingCalendarResponse,
    BookingStatsResponse
)

router = APIRouter()

# 상태별 색상 매핑
STATUS_COLORS = {
    BookingStatus.PENDING: "#FFA726",  # Orange
    BookingStatus.CONFIRMED: "#4CAF50",  # Green
    BookingStatus.IN_PROGRESS: "#29B6F6",  # Light Blue
    BookingStatus.COMPLETED: "#66BB6A",  # Success Green
    BookingStatus.CANCELLED: "#EF5350",  # Red
    BookingStatus.NO_SHOW: "#BDBDBD"  # Grey
}


@router.post(
    "/{booking_id}/approve",
    response_model=BookingResponse,
    summary="예약 승인",
    description="""
    PENDING 상태의 예약을 승인합니다.

    ## 기능
    - PENDING → CONFIRMED 상태 변경
    - 승인 메모 기록
    - 고객 알림 발송 (옵션)

    ## 권한
    - 마스터 관리자 또는 해당 지점 관리자 (master, branch_manager)
    """
)
async def approve_booking(
    booking_id: UUID,
    approval_data: BookingApprovalRequest,
    current_user: User = Depends(get_current_user),
    db: AsyncSession = Depends(get_db)
):
    """
    예약 승인 엔드포인트

    Args:
        booking_id: 예약 ID
        approval_data: 승인 요청 데이터
        current_user: 현재 인증된 사용자
        db: 데이터베이스 세션

    Returns:
        BookingResponse: 승인된 예약 정보

    Raises:
        HTTPException 403: 관리자 권한 없음
        HTTPException 404: 예약을 찾을 수 없음
        HTTPException 400: 승인 불가능한 상태
    """
    service = BookingService(db)
    booking = await service.approve_booking(
        booking_id=booking_id,
        admin_user_id=current_user.id,
        notes=approval_data.notes,
        send_notification=approval_data.send_notification
    )

    return BookingResponse(
        id=booking.id,
        booking_number=booking.booking_number,
        user_id=booking.user_id,
        branch_id=booking.branch_id,
        staff_id=booking.staff_id,
        service_type=booking.service_type,
        scheduled_at=booking.scheduled_at,
        duration_minutes=booking.duration_minutes,
        price=booking.price,
        status=booking.status,
        payment_status=booking.payment_status,
        customer_requests=booking.customer_requests,
        admin_notes=booking.admin_notes,
        cancellation_reason=booking.cancellation_reason,
        created_at=booking.created_at,
        updated_at=booking.updated_at
    )


@router.post(
    "/{booking_id}/reject",
    response_model=BookingResponse,
    summary="예약 거절",
    description="""
    PENDING 상태의 예약을 거절합니다.

    ## 기능
    - PENDING → CANCELLED 상태 변경
    - 거절 사유 기록
    - 고객 알림 발송 (옵션)
    - 환불 처리 (결제 완료 시)

    ## 권한
    - 마스터 관리자 또는 해당 지점 관리자 (master, branch_manager)
    """
)
async def reject_booking(
    booking_id: UUID,
    rejection_data: BookingRejectionRequest,
    current_user: User = Depends(get_current_user),
    db: AsyncSession = Depends(get_db)
):
    """
    예약 거절 엔드포인트

    Args:
        booking_id: 예약 ID
        rejection_data: 거절 요청 데이터
        current_user: 현재 인증된 사용자
        db: 데이터베이스 세션

    Returns:
        BookingResponse: 거절된 예약 정보

    Raises:
        HTTPException 403: 관리자 권한 없음
        HTTPException 404: 예약을 찾을 수 없음
        HTTPException 400: 거절 불가능한 상태
    """
    service = BookingService(db)
    booking = await service.reject_booking(
        booking_id=booking_id,
        admin_user_id=current_user.id,
        reason=rejection_data.reason,
        send_notification=rejection_data.send_notification
    )

    return BookingResponse(
        id=booking.id,
        booking_number=booking.booking_number,
        user_id=booking.user_id,
        branch_id=booking.branch_id,
        staff_id=booking.staff_id,
        service_type=booking.service_type,
        scheduled_at=booking.scheduled_at,
        duration_minutes=booking.duration_minutes,
        price=booking.price,
        status=booking.status,
        payment_status=booking.payment_status,
        customer_requests=booking.customer_requests,
        admin_notes=booking.admin_notes,
        cancellation_reason=booking.cancellation_reason,
        created_at=booking.created_at,
        updated_at=booking.updated_at
    )


@router.patch(
    "/{booking_id}/status",
    response_model=BookingResponse,
    summary="예약 상태 변경",
    description="""
    예약의 상태를 변경합니다.

    ## 가능한 상태 전환
    - PENDING → CONFIRMED (승인)
    - CONFIRMED → IN_PROGRESS (서비스 시작)
    - IN_PROGRESS → COMPLETED (서비스 완료)
    - ANY → CANCELLED (취소)
    - CONFIRMED → NO_SHOW (노쇼 처리)

    ## 권한
    - 마스터 관리자 또는 해당 지점 관리자 (master, branch_manager)
    """
)
async def update_booking_status(
    booking_id: UUID,
    status_data: BookingStatusUpdateRequest,
    current_user: User = Depends(get_current_user),
    db: AsyncSession = Depends(get_db)
):
    """
    예약 상태 변경 엔드포인트

    Args:
        booking_id: 예약 ID
        status_data: 상태 변경 요청 데이터
        current_user: 현재 인증된 사용자
        db: 데이터베이스 세션

    Returns:
        BookingResponse: 상태가 변경된 예약 정보

    Raises:
        HTTPException 403: 관리자 권한 없음
        HTTPException 404: 예약을 찾을 수 없음
    """
    service = BookingService(db)
    booking = await service.update_booking_status(
        booking_id=booking_id,
        admin_user_id=current_user.id,
        new_status=status_data.status,
        notes=status_data.notes
    )

    return BookingResponse(
        id=booking.id,
        booking_number=booking.booking_number,
        user_id=booking.user_id,
        branch_id=booking.branch_id,
        staff_id=booking.staff_id,
        service_type=booking.service_type,
        scheduled_at=booking.scheduled_at,
        duration_minutes=booking.duration_minutes,
        price=booking.price,
        status=booking.status,
        payment_status=booking.payment_status,
        customer_requests=booking.customer_requests,
        admin_notes=booking.admin_notes,
        cancellation_reason=booking.cancellation_reason,
        created_at=booking.created_at,
        updated_at=booking.updated_at
    )


@router.get(
    "",
    response_model=dict,
    summary="관리자용 예약 목록 조회",
    description="""
    관리자가 모든 예약을 조회합니다.

    ## 기능
    - 다양한 필터 옵션 (지점, 직원, 상태, 결제상태, 날짜범위)
    - 검색 기능 (예약번호, 고객명, 전화번호)
    - 페이지네이션

    ## 권한
    - 마스터 관리자: 모든 지점 조회 가능
    - 지점 관리자: 자신의 지점만 조회 가능
    """
)
async def get_admin_bookings(
    page: int = Query(1, ge=1, description="페이지 번호"),
    size: int = Query(20, ge=1, le=100, description="페이지 크기"),
    branch_id: Optional[UUID] = Query(None, description="지점 ID 필터"),
    staff_id: Optional[UUID] = Query(None, description="직원 ID 필터"),
    status: Optional[BookingStatus] = Query(None, description="예약 상태 필터"),
    payment_status: Optional[PaymentStatus] = Query(None, description="결제 상태 필터"),
    start_date: Optional[date] = Query(None, description="시작 날짜"),
    end_date: Optional[date] = Query(None, description="종료 날짜"),
    search: Optional[str] = Query(None, description="검색어 (예약번호, 고객명, 전화번호)"),
    current_user: User = Depends(get_current_user),
    db: AsyncSession = Depends(get_db)
):
    """
    관리자용 예약 목록 조회 엔드포인트

    Args:
        page: 페이지 번호
        size: 페이지 크기
        branch_id: 지점 ID 필터
        staff_id: 직원 ID 필터
        status: 예약 상태 필터
        payment_status: 결제 상태 필터
        start_date: 시작 날짜
        end_date: 종료 날짜
        search: 검색어
        current_user: 현재 인증된 사용자
        db: 데이터베이스 세션

    Returns:
        dict: 페이지네이션된 예약 목록

    Raises:
        HTTPException 403: 관리자 권한 없음
    """
    service = BookingService(db)
    skip = (page - 1) * size

    bookings, total = await service.get_admin_bookings(
        admin_user_id=current_user.id,
        skip=skip,
        limit=size,
        branch_id=branch_id,
        staff_id=staff_id,
        status=status,
        payment_status=payment_status,
        start_date=start_date,
        end_date=end_date,
        search=search
    )

    return {
        "total": total,
        "page": page,
        "size": size,
        "items": [
            BookingResponse(
                id=booking.id,
                booking_number=booking.booking_number,
                user_id=booking.user_id,
                branch_id=booking.branch_id,
                staff_id=booking.staff_id,
                service_type=booking.service_type,
                scheduled_at=booking.scheduled_at,
                duration_minutes=booking.duration_minutes,
                price=booking.price,
                status=booking.status,
                payment_status=booking.payment_status,
                customer_requests=booking.customer_requests,
                admin_notes=booking.admin_notes,
                cancellation_reason=booking.cancellation_reason,
                created_at=booking.created_at,
                updated_at=booking.updated_at
            )
            for booking in bookings
        ]
    }


@router.get(
    "/calendar",
    response_model=BookingCalendarResponse,
    summary="예약 달력 조회",
    description="""
    달력 형식으로 예약을 조회합니다.

    ## 기능
    - 특정 기간의 모든 예약 조회
    - 달력 이벤트 형식으로 반환
    - 상태별 색상 구분
    - 지점/직원별 필터링

    ## 권한
    - 마스터 관리자: 모든 지점 조회 가능
    - 지점 관리자: 자신의 지점만 조회 가능
    """
)
async def get_calendar_bookings(
    start_date: date = Query(..., description="시작 날짜"),
    end_date: date = Query(..., description="종료 날짜"),
    branch_id: Optional[UUID] = Query(None, description="지점 ID 필터"),
    staff_id: Optional[UUID] = Query(None, description="직원 ID 필터"),
    current_user: User = Depends(get_current_user),
    db: AsyncSession = Depends(get_db)
):
    """
    예약 달력 조회 엔드포인트

    Args:
        start_date: 시작 날짜
        end_date: 종료 날짜
        branch_id: 지점 ID 필터
        staff_id: 직원 ID 필터
        current_user: 현재 인증된 사용자
        db: 데이터베이스 세션

    Returns:
        BookingCalendarResponse: 달력 이벤트 목록

    Raises:
        HTTPException 403: 관리자 권한 없음
    """
    service = BookingService(db)
    bookings = await service.get_calendar_bookings(
        admin_user_id=current_user.id,
        start_date=start_date,
        end_date=end_date,
        branch_id=branch_id,
        staff_id=staff_id
    )

    # Convert bookings to calendar events
    events = []
    for booking in bookings:
        end_time = booking.scheduled_at + timedelta(minutes=booking.duration_minutes)

        events.append(
            BookingCalendarEvent(
                id=booking.id,
                booking_number=booking.booking_number,
                title=f"{booking.service_type} - {booking.user.name}",
                start=booking.scheduled_at,
                end=end_time,
                customer_name=booking.user.name,
                customer_phone=booking.user.phone,
                staff_name=booking.staff.name if booking.staff else None,
                service_type=booking.service_type,
                status=booking.status,
                payment_status=booking.payment_status,
                color=STATUS_COLORS.get(booking.status, "#9E9E9E")
            )
        )

    return BookingCalendarResponse(
        start_date=start_date,
        end_date=end_date,
        events=events,
        total_count=len(events)
    )


@router.get(
    "/stats",
    response_model=BookingStatsResponse,
    summary="예약 통계 조회",
    description="""
    특정 기간의 예약 통계를 조회합니다.

    ## 통계 항목
    - 전체 예약 수
    - 상태별 분류 (PENDING, CONFIRMED, COMPLETED, CANCELLED, NO_SHOW)
    - 결제 상태별 분류
    - 서비스 타입별 분류
    - 총 매출액
    - 평균 예약 금액
    - 노쇼율, 취소율

    ## 권한
    - 마스터 관리자: 모든 지점 통계 조회 가능
    - 지점 관리자: 자신의 지점만 조회 가능
    """
)
async def get_booking_stats(
    start_date: date = Query(..., description="시작 날짜"),
    end_date: date = Query(..., description="종료 날짜"),
    branch_id: Optional[UUID] = Query(None, description="지점 ID 필터"),
    current_user: User = Depends(get_current_user),
    db: AsyncSession = Depends(get_db)
):
    """
    예약 통계 조회 엔드포인트

    Args:
        start_date: 시작 날짜
        end_date: 종료 날짜
        branch_id: 지점 ID 필터
        current_user: 현재 인증된 사용자
        db: 데이터베이스 세션

    Returns:
        BookingStatsResponse: 예약 통계 데이터

    Raises:
        HTTPException 403: 관리자 권한 없음
    """
    service = BookingService(db)
    stats = await service.get_booking_stats(
        admin_user_id=current_user.id,
        start_date=start_date,
        end_date=end_date,
        branch_id=branch_id
    )

    return BookingStatsResponse(**stats)
