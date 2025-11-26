"""
Branch Service Layer

지점 관련 비즈니스 로직을 처리합니다.

Features:
    - 지점 목록 조회 (필터링, 페이지네이션)
    - 지점 상세 조회
    - 거리 기반 검색 (위도/경도)
    - 지점별 직원 목록 조회
"""
from typing import List, Optional, Tuple
from uuid import UUID
from sqlalchemy.ext.asyncio import AsyncSession
from sqlalchemy import select, and_, or_, func
from sqlalchemy.orm import joinedload
from fastapi import HTTPException, status

from app.models.branch import Branch
from app.models.staff import Staff
from app.models.user import User


class BranchService:
    """
    지점 서비스

    지점 관련 비즈니스 로직을 처리합니다.
    """

    def __init__(self, db: AsyncSession):
        """
        서비스 초기화

        Args:
            db: 데이터베이스 세션
        """
        self.db = db

    async def get_branches(
        self,
        skip: int = 0,
        limit: int = 10,
        is_active: Optional[bool] = True,
        search: Optional[str] = None
    ) -> Tuple[List[Branch], int]:
        """
        지점 목록 조회

        지점 목록을 페이지네이션하여 조회합니다.

        Args:
            skip: 건너뛸 개수
            limit: 조회할 개수
            is_active: 활성 상태 필터 (None이면 전체)
            search: 검색어 (지점명, 주소)

        Returns:
            Tuple[List[Branch], int]: (지점 목록, 전체 개수)
        """
        # Base query
        query = select(Branch).where(Branch.is_deleted == False)

        # Active filter
        if is_active is not None:
            query = query.where(Branch.is_active == is_active)

        # Search filter
        if search:
            search_pattern = f"%{search}%"
            query = query.where(
                or_(
                    Branch.name.ilike(search_pattern),
                    Branch.address.ilike(search_pattern),
                    Branch.description.ilike(search_pattern)
                )
            )

        # Count query
        count_query = select(func.count()).select_from(Branch).where(
            and_(
                Branch.is_deleted == False,
                Branch.is_active == is_active if is_active is not None else True,
                or_(
                    Branch.name.ilike(f"%{search}%"),
                    Branch.address.ilike(f"%{search}%"),
                    Branch.description.ilike(f"%{search}%")
                ) if search else True
            )
        )

        # Execute queries
        total_result = await self.db.execute(count_query)
        total = total_result.scalar()

        query = query.order_by(Branch.created_at.desc()).offset(skip).limit(limit)
        result = await self.db.execute(query)
        branches = result.scalars().all()

        return list(branches), total

    async def get_branch(self, branch_id: UUID) -> Optional[Branch]:
        """
        지점 상세 조회

        지점 ID로 지점을 조회합니다.

        Args:
            branch_id: 지점 ID

        Returns:
            Optional[Branch]: 조회된 지점 (없으면 None)
        """
        query = select(Branch).where(
            and_(
                Branch.id == branch_id,
                Branch.is_deleted == False
            )
        )

        result = await self.db.execute(query)
        return result.scalar_one_or_none()

    async def get_branch_staff(
        self,
        branch_id: UUID,
        is_active: Optional[bool] = True
    ) -> List[Staff]:
        """
        지점별 직원 목록 조회

        특정 지점에 소속된 직원 목록을 조회합니다.

        Args:
            branch_id: 지점 ID
            is_active: 활성 상태 필터

        Returns:
            List[Staff]: 직원 목록

        Raises:
            HTTPException: 지점을 찾을 수 없음
        """
        # 지점 존재 여부 확인
        branch = await self.get_branch(branch_id)
        if not branch:
            raise HTTPException(
                status_code=status.HTTP_404_NOT_FOUND,
                detail="지점을 찾을 수 없습니다"
            )

        # 직원 조회
        query = select(Staff).where(
            and_(
                Staff.branch_id == branch_id,
                Staff.is_deleted == False
            )
        )

        if is_active is not None:
            query = query.where(Staff.is_active == is_active)

        query = query.order_by(Staff.position.desc(), Staff.name)
        result = await self.db.execute(query)
        staff_list = result.scalars().all()

        return list(staff_list)

    async def search_nearby_branches(
        self,
        latitude: float,
        longitude: float,
        radius_km: float = 5.0,
        limit: int = 10
    ) -> List[Branch]:
        """
        주변 지점 검색

        현재 위치 기준으로 반경 내 지점을 검색합니다.
        Haversine 공식을 사용하여 거리를 계산합니다.

        Args:
            latitude: 현재 위도
            longitude: 현재 경도
            radius_km: 검색 반경 (km)
            limit: 조회할 개수

        Returns:
            List[Branch]: 거리순으로 정렬된 지점 목록
        """
        # Haversine 공식을 사용한 거리 계산
        # 6371km = 지구 반경
        distance_formula = func.acos(
            func.cos(func.radians(latitude))
            * func.cos(func.radians(Branch.latitude))
            * func.cos(func.radians(Branch.longitude) - func.radians(longitude))
            + func.sin(func.radians(latitude))
            * func.sin(func.radians(Branch.latitude))
        ) * 6371

        query = select(
            Branch,
            distance_formula.label('distance')
        ).where(
            and_(
                Branch.is_active == True,
                Branch.is_deleted == False,
                Branch.latitude.isnot(None),
                Branch.longitude.isnot(None)
            )
        ).having(
            distance_formula <= radius_km
        ).order_by(
            distance_formula
        ).limit(limit)

        result = await self.db.execute(query)
        rows = result.all()

        # Branch 객체만 반환 (distance는 제외)
        return [row[0] for row in rows]

    async def get_branch_business_hours(
        self,
        branch_id: UUID,
        day_of_week: Optional[str] = None
    ) -> dict:
        """
        지점 영업시간 조회

        특정 지점의 영업시간을 조회합니다.

        Args:
            branch_id: 지점 ID
            day_of_week: 요일 (monday, tuesday, etc.) - None이면 전체

        Returns:
            dict: 영업시간 정보

        Raises:
            HTTPException: 지점을 찾을 수 없음
        """
        branch = await self.get_branch(branch_id)
        if not branch:
            raise HTTPException(
                status_code=status.HTTP_404_NOT_FOUND,
                detail="지점을 찾을 수 없습니다"
            )

        business_hours = branch.business_hours or {}

        if day_of_week:
            return {
                "branch_id": str(branch_id),
                "branch_name": branch.name,
                "day": day_of_week,
                "hours": business_hours.get(day_of_week, {})
            }

        return {
            "branch_id": str(branch_id),
            "branch_name": branch.name,
            "business_hours": business_hours
        }

    async def _verify_master_admin(self, user_id: UUID):
        """
        마스터 관리자 권한 확인 (지점 관리는 마스터만 가능)

        Args:
            user_id: 사용자 ID

        Raises:
            HTTPException 403: 마스터 관리자 권한 없음
        """
        user_query = select(User).where(User.id == user_id)
        user_result = await self.db.execute(user_query)
        user = user_result.scalar_one_or_none()

        if not user or user.role != "master":
            raise HTTPException(
                status_code=status.HTTP_403_FORBIDDEN,
                detail="마스터 관리자만 지점을 관리할 수 있습니다"
            )

    async def create_branch(
        self,
        admin_user_id: UUID,
        branch_data: dict
    ) -> Branch:
        """
        지점 생성

        Args:
            admin_user_id: 마스터 관리자 ID
            branch_data: 지점 생성 데이터

        Returns:
            Branch: 생성된 지점 객체

        Raises:
            HTTPException 403: 마스터 관리자 권한 없음
            HTTPException 400: 지점 코드 중복
        """
        # 마스터 관리자 권한 확인
        await self._verify_master_admin(admin_user_id)

        # 지점 코드 중복 확인
        if "code" in branch_data:
            existing_query = select(Branch).where(Branch.code == branch_data["code"])
            existing_result = await self.db.execute(existing_query)
            existing_branch = existing_result.scalar_one_or_none()

            if existing_branch:
                raise HTTPException(
                    status_code=status.HTTP_400_BAD_REQUEST,
                    detail=f"지점 코드 '{branch_data['code']}'가 이미 존재합니다"
                )

        # 지점 생성
        branch = Branch(**branch_data)

        self.db.add(branch)
        await self.db.commit()
        await self.db.refresh(branch)

        return branch

    async def update_branch(
        self,
        branch_id: UUID,
        admin_user_id: UUID,
        update_data: dict
    ) -> Optional[Branch]:
        """
        지점 정보 수정

        Args:
            branch_id: 지점 ID
            admin_user_id: 관리자 ID (마스터 또는 해당 지점 관리자)
            update_data: 수정할 데이터

        Returns:
            Optional[Branch]: 수정된 지점 객체

        Raises:
            HTTPException 403: 권한 없음
            HTTPException 404: 지점을 찾을 수 없음
        """
        # 사용자 조회
        user_query = select(User).where(User.id == admin_user_id)
        user_result = await self.db.execute(user_query)
        user = user_result.scalar_one_or_none()

        if not user or user.role not in ["branch_manager", "master"]:
            raise HTTPException(
                status_code=status.HTTP_403_FORBIDDEN,
                detail="관리자만 지점 정보를 수정할 수 있습니다"
            )

        # 지점 조회
        branch = await self.get_branch(branch_id)

        if not branch:
            raise HTTPException(
                status_code=status.HTTP_404_NOT_FOUND,
                detail="지점을 찾을 수 없습니다"
            )

        # 수정
        for field, value in update_data.items():
            if hasattr(branch, field):
                setattr(branch, field, value)

        await self.db.commit()
        await self.db.refresh(branch)

        return branch

    async def delete_branch(
        self,
        branch_id: UUID,
        admin_user_id: UUID
    ) -> Branch:
        """
        지점 삭제 (소프트 삭제)

        Args:
            branch_id: 지점 ID
            admin_user_id: 마스터 관리자 ID

        Returns:
            Branch: 삭제된 지점 객체

        Raises:
            HTTPException 403: 마스터 관리자 권한 없음
            HTTPException 404: 지점을 찾을 수 없음
        """
        # 마스터 관리자 권한 확인
        await self._verify_master_admin(admin_user_id)

        # 지점 조회
        branch = await self.get_branch(branch_id)

        if not branch:
            raise HTTPException(
                status_code=status.HTTP_404_NOT_FOUND,
                detail="지점을 찾을 수 없습니다"
            )

        # 소프트 삭제
        branch.is_deleted = True
        branch.is_active = False

        await self.db.commit()
        await self.db.refresh(branch)

        return branch

    async def update_business_hours(
        self,
        branch_id: UUID,
        admin_user_id: UUID,
        hours_data: dict
    ) -> Branch:
        """
        지점 영업시간 수정

        Args:
            branch_id: 지점 ID
            admin_user_id: 관리자 ID
            hours_data: 영업시간 데이터

        Returns:
            Branch: 수정된 지점 객체

        Raises:
            HTTPException 403: 권한 없음
            HTTPException 404: 지점을 찾을 수 없음
        """
        # 권한 확인
        user_query = select(User).where(User.id == admin_user_id)
        user_result = await self.db.execute(user_query)
        user = user_result.scalar_one_or_none()

        if not user or user.role not in ["branch_manager", "master"]:
            raise HTTPException(
                status_code=status.HTTP_403_FORBIDDEN,
                detail="관리자만 영업시간을 수정할 수 있습니다"
            )

        # 지점 조회
        branch = await self.get_branch(branch_id)

        if not branch:
            raise HTTPException(
                status_code=status.HTTP_404_NOT_FOUND,
                detail="지점을 찾을 수 없습니다"
            )

        # 영업시간 업데이트
        branch.business_hours = hours_data

        await self.db.commit()
        await self.db.refresh(branch)

        return branch
