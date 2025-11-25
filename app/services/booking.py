"""
Booking Service Layer

예약 관련 비즈니스 로직을 처리합니다.

Features:
    - 예약 생성/조회/수정/취소
    - 예약 가능 시간 확인
    - 예약 충돌 검사
    - 예약 통계
"""
from datetime import datetime, timedelta
from typing import List, Optional
from uuid import UUID
from sqlalchemy.ext.asyncio import AsyncSession
from sqlalchemy import select, and_, or_, func
from sqlalchemy.orm import joinedload
from fastapi import HTTPException, status

from app.models.booking import Booking, BookingStatus, PaymentStatus
from app.models.branch import Branch
from app.models.staff import Staff
from app.schemas.booking import BookingCreate, BookingUpdate


class BookingService:
    """
    예약 서비스

    예약 관련 비즈니스 로직을 처리합니다.
    """

    def __init__(self, db: AsyncSession):
        """
        서비스 초기화

        Args:
            db: 데이터베이스 세션
        """
        self.db = db

    async def create_booking(
        self,
        user_id: UUID,
        booking_data: BookingCreate
    ) -> Booking:
        """
        예약 생성

        새로운 예약을 생성합니다.
        예약 가능 여부를 확인하고 예약을 등록합니다.

        Args:
            user_id: 사용자 ID
            booking_data: 예약 생성 데이터

        Returns:
            Booking: 생성된 예약

        Raises:
            HTTPException: 지점/직원이 존재하지 않거나 예약 불가능한 경우
        """
        # 1. 지점 존재 여부 확인
        branch = await self._get_branch(booking_data.branch_id)
        if not branch:
            raise HTTPException(
                status_code=status.HTTP_404_NOT_FOUND,
                detail="지점을 찾을 수 없습니다"
            )

        # 2. 직원 존재 여부 확인 (선택사항)
        if booking_data.staff_id:
            staff = await self._get_staff(booking_data.staff_id)
            if not staff:
                raise HTTPException(
                    status_code=status.HTTP_404_NOT_FOUND,
                    detail="직원을 찾을 수 없습니다"
                )
            if staff.branch_id != booking_data.branch_id:
                raise HTTPException(
                    status_code=status.HTTP_400_BAD_REQUEST,
                    detail="해당 직원은 선택한 지점에 소속되어 있지 않습니다"
                )

        # 3. 예약 가능 여부 확인
        is_available = await self.check_availability(
            branch_id=booking_data.branch_id,
            staff_id=booking_data.staff_id,
            scheduled_at=booking_data.scheduled_at,
            duration_minutes=booking_data.duration_minutes
        )

        if not is_available:
            raise HTTPException(
                status_code=status.HTTP_409_CONFLICT,
                detail="해당 시간에 예약이 불가능합니다"
            )

        # 4. 가격 계산 (실제로는 서비스 타입에 따라 계산)
        price = self._calculate_price(
            booking_data.service_type,
            booking_data.duration_minutes
        )

        # 5. 예약 생성
        booking = Booking(
            user_id=user_id,
            branch_id=booking_data.branch_id,
            staff_id=booking_data.staff_id,
            service_type=booking_data.service_type,
            scheduled_at=booking_data.scheduled_at,
            duration_minutes=booking_data.duration_minutes,
            price=price,
            notes=booking_data.notes,
            status=BookingStatus.PENDING,
            payment_status=PaymentStatus.PENDING,
            booking_metadata={}
        )

        self.db.add(booking)
        await self.db.commit()
        await self.db.refresh(booking)

        return booking

    async def get_booking(self, booking_id: UUID, user_id: UUID) -> Optional[Booking]:
        """
        예약 조회

        예약 ID로 예약을 조회합니다.
        사용자 본인의 예약만 조회 가능합니다.

        Args:
            booking_id: 예약 ID
            user_id: 사용자 ID

        Returns:
            Optional[Booking]: 조회된 예약 (없으면 None)
        """
        query = select(Booking).options(
            joinedload(Booking.branch),
            joinedload(Booking.staff)
        ).where(
            and_(
                Booking.id == booking_id,
                Booking.user_id == user_id,
                Booking.is_deleted == False
            )
        )

        result = await self.db.execute(query)
        return result.scalar_one_or_none()

    async def get_user_bookings(
        self,
        user_id: UUID,
        skip: int = 0,
        limit: int = 10,
        status: Optional[BookingStatus] = None
    ) -> tuple[List[Booking], int]:
        """
        사용자 예약 목록 조회

        사용자의 모든 예약을 조회합니다.

        Args:
            user_id: 사용자 ID
            skip: 건너뛸 개수
            limit: 조회할 개수
            status: 예약 상태 필터 (선택)

        Returns:
            tuple[List[Booking], int]: (예약 목록, 전체 개수)
        """
        # Base query
        query = select(Booking).options(
            joinedload(Booking.branch),
            joinedload(Booking.staff)
        ).where(
            and_(
                Booking.user_id == user_id,
                Booking.is_deleted == False
            )
        )

        # Status filter
        if status:
            query = query.where(Booking.status == status)

        # Count query
        count_query = select(func.count()).select_from(Booking).where(
            and_(
                Booking.user_id == user_id,
                Booking.is_deleted == False,
                Booking.status == status if status else True
            )
        )

        # Execute queries
        total_result = await self.db.execute(count_query)
        total = total_result.scalar()

        query = query.order_by(Booking.scheduled_at.desc()).offset(skip).limit(limit)
        result = await self.db.execute(query)
        bookings = result.scalars().all()

        return list(bookings), total

    async def update_booking(
        self,
        booking_id: UUID,
        user_id: UUID,
        update_data: BookingUpdate
    ) -> Optional[Booking]:
        """
        예약 수정

        기존 예약을 수정합니다.

        Args:
            booking_id: 예약 ID
            user_id: 사용자 ID
            update_data: 수정 데이터

        Returns:
            Optional[Booking]: 수정된 예약

        Raises:
            HTTPException: 예약을 찾을 수 없거나 수정 불가능한 경우
        """
        booking = await self.get_booking(booking_id, user_id)

        if not booking:
            raise HTTPException(
                status_code=status.HTTP_404_NOT_FOUND,
                detail="예약을 찾을 수 없습니다"
            )

        # 취소/완료된 예약은 수정 불가
        if booking.status in [BookingStatus.CANCELLED, BookingStatus.COMPLETED]:
            raise HTTPException(
                status_code=status.HTTP_400_BAD_REQUEST,
                detail="취소되거나 완료된 예약은 수정할 수 없습니다"
            )

        # 예약 시간 변경 시 가능 여부 확인
        if update_data.scheduled_at and update_data.scheduled_at != booking.scheduled_at:
            is_available = await self.check_availability(
                branch_id=booking.branch_id,
                staff_id=booking.staff_id or update_data.staff_id,
                scheduled_at=update_data.scheduled_at,
                duration_minutes=booking.duration_minutes,
                exclude_booking_id=booking_id
            )

            if not is_available:
                raise HTTPException(
                    status_code=status.HTTP_409_CONFLICT,
                    detail="해당 시간에 예약이 불가능합니다"
                )

        # 필드 업데이트
        update_dict = update_data.dict(exclude_unset=True)
        for field, value in update_dict.items():
            setattr(booking, field, value)

        await self.db.commit()
        await self.db.refresh(booking)

        return booking

    async def cancel_booking(
        self,
        booking_id: UUID,
        user_id: UUID
    ) -> Booking:
        """
        예약 취소

        예약을 취소합니다.

        Args:
            booking_id: 예약 ID
            user_id: 사용자 ID

        Returns:
            Booking: 취소된 예약

        Raises:
            HTTPException: 예약을 찾을 수 없거나 취소 불가능한 경우
        """
        booking = await self.get_booking(booking_id, user_id)

        if not booking:
            raise HTTPException(
                status_code=status.HTTP_404_NOT_FOUND,
                detail="예약을 찾을 수 없습니다"
            )

        if booking.status == BookingStatus.CANCELLED:
            raise HTTPException(
                status_code=status.HTTP_400_BAD_REQUEST,
                detail="이미 취소된 예약입니다"
            )

        if booking.status == BookingStatus.COMPLETED:
            raise HTTPException(
                status_code=status.HTTP_400_BAD_REQUEST,
                detail="완료된 예약은 취소할 수 없습니다"
            )

        # 예약 취소
        booking.status = BookingStatus.CANCELLED
        await self.db.commit()
        await self.db.refresh(booking)

        return booking

    async def check_availability(
        self,
        branch_id: UUID,
        scheduled_at: datetime,
        duration_minutes: int,
        staff_id: Optional[UUID] = None,
        exclude_booking_id: Optional[UUID] = None
    ) -> bool:
        """
        예약 가능 여부 확인

        해당 시간대에 예약이 가능한지 확인합니다.

        Args:
            branch_id: 지점 ID
            scheduled_at: 예약 시작 시간
            duration_minutes: 소요 시간
            staff_id: 직원 ID (선택)
            exclude_booking_id: 제외할 예약 ID (수정 시 사용)

        Returns:
            bool: 예약 가능 여부
        """
        end_time = scheduled_at + timedelta(minutes=duration_minutes)

        # 겹치는 예약 찾기
        query = select(Booking).where(
            and_(
                Booking.branch_id == branch_id,
                Booking.status.in_([BookingStatus.PENDING, BookingStatus.CONFIRMED]),
                or_(
                    # 새 예약 시작 시간이 기존 예약 시간 내에 있는 경우
                    and_(
                        Booking.scheduled_at <= scheduled_at,
                        Booking.scheduled_at + timedelta(minutes=Booking.duration_minutes) > scheduled_at
                    ),
                    # 새 예약 종료 시간이 기존 예약 시간 내에 있는 경우
                    and_(
                        Booking.scheduled_at < end_time,
                        Booking.scheduled_at + timedelta(minutes=Booking.duration_minutes) >= end_time
                    ),
                    # 새 예약이 기존 예약을 완전히 포함하는 경우
                    and_(
                        Booking.scheduled_at >= scheduled_at,
                        Booking.scheduled_at + timedelta(minutes=Booking.duration_minutes) <= end_time
                    )
                )
            )
        )

        # 직원 지정 시 해당 직원의 예약만 확인
        if staff_id:
            query = query.where(Booking.staff_id == staff_id)

        # 수정 시 자기 자신의 예약은 제외
        if exclude_booking_id:
            query = query.where(Booking.id != exclude_booking_id)

        result = await self.db.execute(query)
        conflicting_bookings = result.scalars().all()

        return len(conflicting_bookings) == 0

    async def _get_branch(self, branch_id: UUID) -> Optional[Branch]:
        """지점 조회"""
        query = select(Branch).where(
            and_(
                Branch.id == branch_id,
                Branch.is_active == True,
                Branch.is_deleted == False
            )
        )
        result = await self.db.execute(query)
        return result.scalar_one_or_none()

    async def _get_staff(self, staff_id: UUID) -> Optional[Staff]:
        """직원 조회"""
        query = select(Staff).where(
            and_(
                Staff.id == staff_id,
                Staff.is_active == True,
                Staff.is_deleted == False
            )
        )
        result = await self.db.execute(query)
        return result.scalar_one_or_none()

    def _calculate_price(self, service_type: str, duration_minutes: int) -> float:
        """
        가격 계산

        서비스 유형과 소요 시간에 따라 가격을 계산합니다.
        (실제로는 더 복잡한 로직이 필요합니다)

        Args:
            service_type: 서비스 유형
            duration_minutes: 소요 시간

        Returns:
            float: 계산된 가격
        """
        base_prices = {
            'nail': 50000,
            'pedicure': 60000,
            'art': 80000,
            'care': 40000,
            'removal': 20000
        }

        base_price = base_prices.get(service_type, 50000)

        # 기본 60분 기준, 추가 30분당 20000원 추가
        if duration_minutes > 60:
            extra_time = duration_minutes - 60
            extra_charge = (extra_time // 30) * 20000
            return base_price + extra_charge

        return base_price
