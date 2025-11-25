"""
Booking API Router

예약 관련 REST API 엔드포인트를 제공합니다.

Features:
    - 예약 생성 (POST /bookings)
    - 예약 목록 조회 (GET /bookings)
    - 예약 상세 조회 (GET /bookings/{id})
    - 예약 수정 (PATCH /bookings/{id})
    - 예약 취소 (DELETE /bookings/{id})
    - 예약 가능 시간 확인 (GET /bookings/availability)
"""
from typing import List, Optional
from uuid import UUID
from datetime import datetime
from fastapi import APIRouter, Depends, HTTPException, status, Query
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.database import get_db
from app.core.deps import get_current_user
from app.models.user import User
from app.models.booking import BookingStatus
from app.services.booking import BookingService
from app.schemas.booking import (
    BookingCreate,
    BookingUpdate,
    BookingResponse,
    BookingListResponse
)

router = APIRouter()


def _map_booking_to_response(booking) -> BookingResponse:
    """
    Booking 모델을 BookingResponse 스키마로 변환

    Args:
        booking: Booking 모델 인스턴스

    Returns:
        BookingResponse: 변환된 응답 스키마
    """
    return BookingResponse(
        id=booking.id,
        user_id=booking.user_id,
        branch_id=booking.branch_id,
        branch_name=booking.branch.name if booking.branch else "Unknown",
        staff_id=booking.staff_id,
        staff_name=booking.staff.name if booking.staff else None,
        service_type=booking.service_type,
        scheduled_at=booking.scheduled_at,
        duration_minutes=booking.duration_minutes,
        status=booking.status,
        payment_status=booking.payment_status,
        price=booking.price,
        notes=booking.notes,
        created_at=booking.created_at,
        updated_at=booking.updated_at
    )


@router.post(
    "",
    response_model=BookingResponse,
    status_code=status.HTTP_201_CREATED,
    summary="예약 생성",
    description="""
    새로운 예약을 생성합니다.

    ## 작동 방식
    1. 지점 및 직원 존재 여부 확인
    2. 예약 가능 시간대 검증
    3. 서비스 타입 및 시간에 따른 가격 자동 계산
    4. 예약 생성 (초기 상태: PENDING)

    ## 주의사항
    - 예약 시간은 현재 시간보다 미래여야 합니다
    - 이미 예약된 시간대는 선택할 수 없습니다
    - 직원 ID는 선택사항입니다 (미선택 시 자동 배정)

    ## 권한
    - 인증된 사용자만 예약 가능
    """
)
async def create_booking(
    booking_data: BookingCreate,
    current_user: User = Depends(get_current_user),
    db: AsyncSession = Depends(get_db)
):
    """
    예약 생성 엔드포인트

    Args:
        booking_data: 예약 생성 요청 데이터
        current_user: 현재 로그인한 사용자
        db: 데이터베이스 세션

    Returns:
        BookingResponse: 생성된 예약 정보

    Raises:
        HTTPException 404: 지점/직원을 찾을 수 없음
        HTTPException 409: 해당 시간에 예약 불가능
    """
    service = BookingService(db)
    booking = await service.create_booking(current_user.id, booking_data)
    return _map_booking_to_response(booking)


@router.get(
    "",
    response_model=BookingListResponse,
    summary="예약 목록 조회",
    description="""
    현재 사용자의 예약 목록을 조회합니다.

    ## 기능
    - 페이지네이션 지원 (page, size)
    - 예약 상태별 필터링 (status)
    - 최신순 정렬

    ## 권한
    - 본인의 예약만 조회 가능
    """
)
async def get_bookings(
    page: int = Query(1, ge=1, description="페이지 번호"),
    size: int = Query(10, ge=1, le=100, description="페이지 크기"),
    status: Optional[BookingStatus] = Query(None, description="예약 상태 필터"),
    current_user: User = Depends(get_current_user),
    db: AsyncSession = Depends(get_db)
):
    """
    예약 목록 조회 엔드포인트

    Args:
        page: 페이지 번호 (1부터 시작)
        size: 페이지 크기 (1-100)
        status: 예약 상태 필터 (선택)
        current_user: 현재 로그인한 사용자
        db: 데이터베이스 세션

    Returns:
        BookingListResponse: 페이지네이션된 예약 목록
    """
    service = BookingService(db)
    skip = (page - 1) * size
    bookings, total = await service.get_user_bookings(
        user_id=current_user.id,
        skip=skip,
        limit=size,
        status=status
    )

    return BookingListResponse(
        total=total,
        page=page,
        size=size,
        items=[_map_booking_to_response(booking) for booking in bookings]
    )


@router.get(
    "/{booking_id}",
    response_model=BookingResponse,
    summary="예약 상세 조회",
    description="""
    특정 예약의 상세 정보를 조회합니다.

    ## 권한
    - 본인의 예약만 조회 가능
    """
)
async def get_booking(
    booking_id: UUID,
    current_user: User = Depends(get_current_user),
    db: AsyncSession = Depends(get_db)
):
    """
    예약 상세 조회 엔드포인트

    Args:
        booking_id: 조회할 예약 ID
        current_user: 현재 로그인한 사용자
        db: 데이터베이스 세션

    Returns:
        BookingResponse: 예약 상세 정보

    Raises:
        HTTPException 404: 예약을 찾을 수 없음
    """
    service = BookingService(db)
    booking = await service.get_booking(booking_id, current_user.id)

    if not booking:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="예약을 찾을 수 없습니다"
        )

    return _map_booking_to_response(booking)


@router.patch(
    "/{booking_id}",
    response_model=BookingResponse,
    summary="예약 수정",
    description="""
    기존 예약을 수정합니다.

    ## 수정 가능 항목
    - 예약 일시 (scheduled_at)
    - 담당 직원 (staff_id)
    - 요청 사항 (notes)
    - 예약 상태 (status) - 관리자만 가능

    ## 제약사항
    - 취소/완료된 예약은 수정 불가
    - 예약 시간 변경 시 가능 여부 재확인

    ## 권한
    - 본인의 예약만 수정 가능
    """
)
async def update_booking(
    booking_id: UUID,
    update_data: BookingUpdate,
    current_user: User = Depends(get_current_user),
    db: AsyncSession = Depends(get_db)
):
    """
    예약 수정 엔드포인트

    Args:
        booking_id: 수정할 예약 ID
        update_data: 수정할 데이터
        current_user: 현재 로그인한 사용자
        db: 데이터베이스 세션

    Returns:
        BookingResponse: 수정된 예약 정보

    Raises:
        HTTPException 404: 예약을 찾을 수 없음
        HTTPException 400: 취소/완료된 예약은 수정 불가
        HTTPException 409: 변경하려는 시간에 예약 불가능
    """
    service = BookingService(db)
    booking = await service.update_booking(booking_id, current_user.id, update_data)

    if not booking:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="예약을 찾을 수 없습니다"
        )

    return _map_booking_to_response(booking)


@router.delete(
    "/{booking_id}",
    response_model=BookingResponse,
    summary="예약 취소",
    description="""
    예약을 취소합니다.

    ## 작동 방식
    - 예약 상태를 CANCELLED로 변경
    - 실제 데이터는 삭제하지 않음 (소프트 삭제)

    ## 제약사항
    - 이미 취소된 예약은 다시 취소 불가
    - 완료된 예약은 취소 불가

    ## 권한
    - 본인의 예약만 취소 가능
    """
)
async def cancel_booking(
    booking_id: UUID,
    current_user: User = Depends(get_current_user),
    db: AsyncSession = Depends(get_db)
):
    """
    예약 취소 엔드포인트

    Args:
        booking_id: 취소할 예약 ID
        current_user: 현재 로그인한 사용자
        db: 데이터베이스 세션

    Returns:
        BookingResponse: 취소된 예약 정보

    Raises:
        HTTPException 404: 예약을 찾을 수 없음
        HTTPException 400: 이미 취소되었거나 완료된 예약
    """
    service = BookingService(db)
    booking = await service.cancel_booking(booking_id, current_user.id)
    return _map_booking_to_response(booking)


@router.get(
    "/availability/check",
    response_model=dict,
    summary="예약 가능 여부 확인",
    description="""
    특정 시간대에 예약이 가능한지 확인합니다.

    ## 사용 시나리오
    - 예약 생성 전 미리 가능 여부 확인
    - 실시간 예약 가능 시간대 표시

    ## 검사 항목
    - 지점의 해당 시간대 예약 현황
    - 직원 지정 시 해당 직원의 스케줄
    - 시간 중복 여부
    """
)
async def check_availability(
    branch_id: UUID = Query(..., description="지점 ID"),
    scheduled_at: datetime = Query(..., description="예약 시작 시간"),
    duration_minutes: int = Query(60, ge=30, le=240, description="소요 시간 (분)"),
    staff_id: Optional[UUID] = Query(None, description="담당 직원 ID (선택)"),
    current_user: User = Depends(get_current_user),
    db: AsyncSession = Depends(get_db)
):
    """
    예약 가능 여부 확인 엔드포인트

    Args:
        branch_id: 지점 ID
        scheduled_at: 예약 시작 시간
        duration_minutes: 소요 시간 (분)
        staff_id: 담당 직원 ID (선택)
        current_user: 현재 로그인한 사용자
        db: 데이터베이스 세션

    Returns:
        dict: 예약 가능 여부 정보

    Example Response:
        {
            "available": true,
            "branch_id": "550e8400-e29b-41d4-a716-446655440000",
            "scheduled_at": "2024-12-25T14:00:00",
            "duration_minutes": 90,
            "staff_id": "660e8400-e29b-41d4-a716-446655440000"
        }
    """
    service = BookingService(db)
    is_available = await service.check_availability(
        branch_id=branch_id,
        scheduled_at=scheduled_at,
        duration_minutes=duration_minutes,
        staff_id=staff_id
    )

    return {
        "available": is_available,
        "branch_id": str(branch_id),
        "scheduled_at": scheduled_at.isoformat(),
        "duration_minutes": duration_minutes,
        "staff_id": str(staff_id) if staff_id else None
    }
