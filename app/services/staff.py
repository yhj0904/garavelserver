"""
Staff Service Layer

직원 관련 비즈니스 로직을 처리합니다.

Features:
    - 직원 목록 조회 (필터링, 페이지네이션)
    - 직원 상세 조회
    - 전문 분야별 직원 검색
    - 직원 스케줄 조회
"""
from typing import List, Optional, Tuple
from uuid import UUID
from datetime import datetime
from sqlalchemy.ext.asyncio import AsyncSession
from sqlalchemy import select, and_, or_, func
from fastapi import HTTPException, status

from app.models.staff import Staff
from app.models.branch import Branch
from app.models.user import User


class StaffService:
    """
    직원 서비스

    직원 관련 비즈니스 로직을 처리합니다.
    """

    def __init__(self, db: AsyncSession):
        """
        서비스 초기화

        Args:
            db: 데이터베이스 세션
        """
        self.db = db

    async def get_staff_list(
        self,
        skip: int = 0,
        limit: int = 10,
        branch_id: Optional[UUID] = None,
        is_active: Optional[bool] = True,
        specialty: Optional[str] = None,
        search: Optional[str] = None
    ) -> Tuple[List[Staff], int]:
        """
        직원 목록 조회

        직원 목록을 페이지네이션하여 조회합니다.

        Args:
            skip: 건너뛸 개수
            limit: 조회할 개수
            branch_id: 지점 ID 필터
            is_active: 활성 상태 필터
            specialty: 전문 분야 필터
            search: 검색어 (이름, 닉네임)

        Returns:
            Tuple[List[Staff], int]: (직원 목록, 전체 개수)
        """
        # Base query
        query = select(Staff).where(Staff.is_deleted == False)

        # Branch filter
        if branch_id:
            query = query.where(Staff.branch_id == branch_id)

        # Active filter
        if is_active is not None:
            query = query.where(Staff.is_active == is_active)

        # Specialty filter (전문 분야는 JSON 배열이므로 contains 사용)
        if specialty:
            query = query.where(Staff.specialties.contains([specialty]))

        # Search filter
        if search:
            search_pattern = f"%{search}%"
            query = query.where(
                or_(
                    Staff.name.ilike(search_pattern),
                    Staff.nickname.ilike(search_pattern)
                )
            )

        # Count query
        count_conditions = [Staff.is_deleted == False]
        if branch_id:
            count_conditions.append(Staff.branch_id == branch_id)
        if is_active is not None:
            count_conditions.append(Staff.is_active == is_active)
        if specialty:
            count_conditions.append(Staff.specialties.contains([specialty]))
        if search:
            count_conditions.append(
                or_(
                    Staff.name.ilike(f"%{search}%"),
                    Staff.nickname.ilike(f"%{search}%")
                )
            )

        count_query = select(func.count()).select_from(Staff).where(and_(*count_conditions))

        # Execute queries
        total_result = await self.db.execute(count_query)
        total = total_result.scalar()

        query = query.order_by(
            Staff.position.desc(),
            Staff.experience_years.desc(),
            Staff.name
        ).offset(skip).limit(limit)

        result = await self.db.execute(query)
        staff_list = result.scalars().all()

        return list(staff_list), total

    async def get_staff(self, staff_id: UUID) -> Optional[Staff]:
        """
        직원 상세 조회

        직원 ID로 직원을 조회합니다.

        Args:
            staff_id: 직원 ID

        Returns:
            Optional[Staff]: 조회된 직원 (없으면 None)
        """
        query = select(Staff).where(
            and_(
                Staff.id == staff_id,
                Staff.is_deleted == False
            )
        )

        result = await self.db.execute(query)
        return result.scalar_one_or_none()

    async def get_staff_with_branch(self, staff_id: UUID) -> Optional[dict]:
        """
        직원 및 소속 지점 정보 조회

        직원 정보와 함께 소속 지점 정보를 조회합니다.

        Args:
            staff_id: 직원 ID

        Returns:
            Optional[dict]: 직원 및 지점 정보

        Raises:
            HTTPException: 직원을 찾을 수 없음
        """
        staff = await self.get_staff(staff_id)
        if not staff:
            raise HTTPException(
                status_code=status.HTTP_404_NOT_FOUND,
                detail="직원을 찾을 수 없습니다"
            )

        # 소속 지점 조회
        branch_query = select(Branch).where(
            and_(
                Branch.id == staff.branch_id,
                Branch.is_deleted == False
            )
        )
        branch_result = await self.db.execute(branch_query)
        branch = branch_result.scalar_one_or_none()

        return {
            "staff": staff,
            "branch": branch
        }

    async def get_staff_schedule(
        self,
        staff_id: UUID,
        date: Optional[datetime] = None
    ) -> dict:
        """
        직원 스케줄 조회

        특정 직원의 근무 스케줄을 조회합니다.

        Args:
            staff_id: 직원 ID
            date: 조회할 날짜 (None이면 전체 스케줄)

        Returns:
            dict: 스케줄 정보

        Raises:
            HTTPException: 직원을 찾을 수 없음
        """
        staff = await self.get_staff(staff_id)
        if not staff:
            raise HTTPException(
                status_code=status.HTTP_404_NOT_FOUND,
                detail="직원을 찾을 수 없습니다"
            )

        working_schedule = staff.working_schedule or {}

        if date:
            # 특정 날짜의 스케줄 반환
            day_of_week = date.strftime("%A").lower()  # monday, tuesday, etc.
            return {
                "staff_id": str(staff_id),
                "staff_name": staff.name,
                "date": date.strftime("%Y-%m-%d"),
                "day_of_week": day_of_week,
                "schedule": working_schedule.get(day_of_week, {})
            }

        return {
            "staff_id": str(staff_id),
            "staff_name": staff.name,
            "working_schedule": working_schedule
        }

    async def search_by_specialty(
        self,
        specialty: str,
        branch_id: Optional[UUID] = None,
        limit: int = 10
    ) -> List[Staff]:
        """
        전문 분야별 직원 검색

        특정 전문 분야를 가진 직원을 검색합니다.

        Args:
            specialty: 전문 분야 (예: "젤네일", "아트", "페디큐어")
            branch_id: 지점 ID 필터 (선택)
            limit: 조회할 개수

        Returns:
            List[Staff]: 직원 목록
        """
        query = select(Staff).where(
            and_(
                Staff.is_active == True,
                Staff.is_deleted == False,
                Staff.specialties.contains([specialty])
            )
        )

        if branch_id:
            query = query.where(Staff.branch_id == branch_id)

        query = query.order_by(
            Staff.experience_years.desc(),
            Staff.position.desc()
        ).limit(limit)

        result = await self.db.execute(query)
        return list(result.scalars().all())

    async def get_top_rated_staff(
        self,
        branch_id: Optional[UUID] = None,
        limit: int = 10
    ) -> List[Staff]:
        """
        평점 높은 직원 조회

        평점이 높은 직원을 조회합니다.
        (현재는 경력순으로 정렬, 추후 리뷰 시스템 연동 예정)

        Args:
            branch_id: 지점 ID 필터 (선택)
            limit: 조회할 개수

        Returns:
            List[Staff]: 직원 목록
        """
        query = select(Staff).where(
            and_(
                Staff.is_active == True,
                Staff.is_deleted == False
            )
        )

        if branch_id:
            query = query.where(Staff.branch_id == branch_id)

        # TODO: 리뷰 평점 기반 정렬로 변경
        # 현재는 경력과 직급 기준으로 정렬
        query = query.order_by(
            Staff.experience_years.desc(),
            Staff.position.desc()
        ).limit(limit)

        result = await self.db.execute(query)
        return list(result.scalars().all())

    async def _verify_admin(self, user_id: UUID):
        """
        관리자 권한 확인

        Args:
            user_id: 사용자 ID

        Raises:
            HTTPException 403: 관리자 권한 없음
        """
        user_query = select(User).where(User.id == user_id)
        user_result = await self.db.execute(user_query)
        user = user_result.scalar_one_or_none()

        if not user or user.role not in ["branch_manager", "master"]:
            raise HTTPException(
                status_code=status.HTTP_403_FORBIDDEN,
                detail="관리자만 직원을 관리할 수 있습니다"
            )

    async def create_staff(
        self,
        admin_user_id: UUID,
        staff_data: dict
    ) -> Staff:
        """
        직원 생성

        Args:
            admin_user_id: 관리자 ID
            staff_data: 직원 생성 데이터

        Returns:
            Staff: 생성된 직원 객체

        Raises:
            HTTPException 403: 관리자 권한 없음
            HTTPException 404: 지점을 찾을 수 없음
        """
        # 관리자 권한 확인
        await self._verify_admin(admin_user_id)

        # 지점 존재 여부 확인
        branch_query = select(Branch).where(Branch.id == staff_data["branch_id"])
        branch_result = await self.db.execute(branch_query)
        branch = branch_result.scalar_one_or_none()

        if not branch:
            raise HTTPException(
                status_code=status.HTTP_404_NOT_FOUND,
                detail="지점을 찾을 수 없습니다"
            )

        # 직원 생성
        staff = Staff(**staff_data)

        self.db.add(staff)
        await self.db.commit()
        await self.db.refresh(staff)

        return staff

    async def update_staff(
        self,
        staff_id: UUID,
        admin_user_id: UUID,
        update_data: dict
    ) -> Optional[Staff]:
        """
        직원 정보 수정

        Args:
            staff_id: 직원 ID
            admin_user_id: 관리자 ID
            update_data: 수정할 데이터

        Returns:
            Optional[Staff]: 수정된 직원 객체

        Raises:
            HTTPException 403: 관리자 권한 없음
            HTTPException 404: 직원을 찾을 수 없음
        """
        # 관리자 권한 확인
        await self._verify_admin(admin_user_id)

        # 직원 조회
        staff = await self.get_staff(staff_id)

        if not staff:
            raise HTTPException(
                status_code=status.HTTP_404_NOT_FOUND,
                detail="직원을 찾을 수 없습니다"
            )

        # 수정
        for field, value in update_data.items():
            if hasattr(staff, field):
                setattr(staff, field, value)

        await self.db.commit()
        await self.db.refresh(staff)

        return staff

    async def delete_staff(
        self,
        staff_id: UUID,
        admin_user_id: UUID
    ) -> Staff:
        """
        직원 삭제 (소프트 삭제)

        Args:
            staff_id: 직원 ID
            admin_user_id: 관리자 ID

        Returns:
            Staff: 삭제된 직원 객체

        Raises:
            HTTPException 403: 관리자 권한 없음
            HTTPException 404: 직원을 찾을 수 없음
        """
        # 관리자 권한 확인
        await self._verify_admin(admin_user_id)

        # 직원 조회
        staff = await self.get_staff(staff_id)

        if not staff:
            raise HTTPException(
                status_code=status.HTTP_404_NOT_FOUND,
                detail="직원을 찾을 수 없습니다"
            )

        # 소프트 삭제
        staff.is_deleted = True
        staff.is_active = False

        await self.db.commit()
        await self.db.refresh(staff)

        return staff

    async def update_staff_schedule(
        self,
        staff_id: UUID,
        admin_user_id: UUID,
        schedule_data: dict
    ) -> Staff:
        """
        직원 스케줄 수정

        Args:
            staff_id: 직원 ID
            admin_user_id: 관리자 ID
            schedule_data: 스케줄 데이터

        Returns:
            Staff: 수정된 직원 객체

        Raises:
            HTTPException 403: 관리자 권한 없음
            HTTPException 404: 직원을 찾을 수 없음
        """
        # 관리자 권한 확인
        await self._verify_admin(admin_user_id)

        # 직원 조회
        staff = await self.get_staff(staff_id)

        if not staff:
            raise HTTPException(
                status_code=status.HTTP_404_NOT_FOUND,
                detail="직원을 찾을 수 없습니다"
            )

        # 스케줄 업데이트
        staff.working_schedule = schedule_data

        await self.db.commit()
        await self.db.refresh(staff)

        return staff
