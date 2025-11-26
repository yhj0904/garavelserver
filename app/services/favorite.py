"""
Favorite Service

즐겨찾기 관련 비즈니스 로직을 처리합니다.

Functions:
    - add_favorite: 즐겨찾기 추가
    - get_favorite: 즐겨찾기 조회
    - update_favorite: 즐겨찾기 수정
    - remove_favorite: 즐겨찾기 삭제
    - get_favorites: 즐겨찾기 목록 조회
    - get_groups: 그룹 목록 조회
    - increment_usage: 사용 횟수 증가

Features:
    - 중복 즐겨찾기 방지
    - 타입별 대상 정보 로드
    - 그룹 관리
    - 사용 빈도 추적
"""
from typing import List, Optional, Dict, Any, Tuple
from uuid import UUID
from datetime import datetime
from collections import Counter

from sqlalchemy import select, func, and_, desc
from sqlalchemy.ext.asyncio import AsyncSession
from sqlalchemy.orm import selectinload
from fastapi import HTTPException, status

from app.models.booking import Favorite
from app.models.branch import Branch
from app.models.staff import Staff
from app.models.user import User
from app.schemas.favorite import FavoriteCreate, FavoriteUpdate


class FavoriteService:
    """
    즐겨찾기 서비스

    즐겨찾기 추가, 조회, 수정, 삭제 등의 비즈니스 로직을 처리합니다.
    """

    def __init__(self, db: AsyncSession):
        """
        FavoriteService 초기화

        Args:
            db: 데이터베이스 세션
        """
        self.db = db

    async def add_favorite(
        self,
        user_id: UUID,
        favorite_data: FavoriteCreate
    ) -> Favorite:
        """
        즐겨찾기 추가

        Args:
            user_id: 사용자 ID
            favorite_data: 즐겨찾기 데이터

        Returns:
            Favorite: 생성된 즐겨찾기 객체

        Raises:
            HTTPException 404: 대상을 찾을 수 없음
            HTTPException 400: 이미 즐겨찾기에 추가됨
        """
        # 1. 대상 존재 여부 확인
        await self._validate_target(favorite_data.target_type, favorite_data.target_id)

        # 2. 중복 확인
        existing_query = select(Favorite).where(
            and_(
                Favorite.user_id == user_id,
                Favorite.target_type == favorite_data.target_type,
                Favorite.target_id == favorite_data.target_id
            )
        )
        existing_result = await self.db.execute(existing_query)
        existing_favorite = existing_result.scalar_one_or_none()

        if existing_favorite:
            raise HTTPException(
                status_code=status.HTTP_400_BAD_REQUEST,
                detail="이미 즐겨찾기에 추가되어 있습니다"
            )

        # 3. 즐겨찾기 생성
        favorite = Favorite(
            user_id=user_id,
            target_type=favorite_data.target_type,
            target_id=favorite_data.target_id,
            group_name=favorite_data.group_name,
            notes=favorite_data.notes
        )

        self.db.add(favorite)
        await self.db.commit()
        await self.db.refresh(favorite)

        return favorite

    async def _validate_target(self, target_type: str, target_id: str):
        """
        즐겨찾기 대상이 존재하는지 확인

        Args:
            target_type: 대상 타입
            target_id: 대상 ID

        Raises:
            HTTPException 404: 대상을 찾을 수 없음
        """
        try:
            target_uuid = UUID(target_id)
        except ValueError:
            raise HTTPException(
                status_code=status.HTTP_400_BAD_REQUEST,
                detail="유효하지 않은 ID 형식입니다"
            )

        if target_type == "branch":
            query = select(Branch).where(Branch.id == target_uuid)
            result = await self.db.execute(query)
            if not result.scalar_one_or_none():
                raise HTTPException(
                    status_code=status.HTTP_404_NOT_FOUND,
                    detail="지점을 찾을 수 없습니다"
                )
        elif target_type == "staff":
            query = select(Staff).where(Staff.id == target_uuid)
            result = await self.db.execute(query)
            if not result.scalar_one_or_none():
                raise HTTPException(
                    status_code=status.HTTP_404_NOT_FOUND,
                    detail="직원을 찾을 수 없습니다"
                )
        elif target_type == "service":
            # 서비스는 별도 테이블이 없으므로 간단히 처리
            # 실제로는 서비스 테이블이 있다면 검증 필요
            pass

    async def get_favorite(
        self,
        favorite_id: UUID,
        user_id: UUID
    ) -> Optional[Favorite]:
        """
        즐겨찾기 조회

        Args:
            favorite_id: 즐겨찾기 ID
            user_id: 사용자 ID

        Returns:
            Optional[Favorite]: 즐겨찾기 객체 또는 None
        """
        query = select(Favorite).where(
            and_(
                Favorite.id == favorite_id,
                Favorite.user_id == user_id
            )
        )
        result = await self.db.execute(query)
        return result.scalar_one_or_none()

    async def update_favorite(
        self,
        favorite_id: UUID,
        user_id: UUID,
        update_data: FavoriteUpdate
    ) -> Optional[Favorite]:
        """
        즐겨찾기 수정

        Args:
            favorite_id: 즐겨찾기 ID
            user_id: 사용자 ID
            update_data: 수정할 데이터

        Returns:
            Optional[Favorite]: 수정된 즐겨찾기 객체

        Raises:
            HTTPException 404: 즐겨찾기를 찾을 수 없음
            HTTPException 403: 본인의 즐겨찾기가 아님
        """
        favorite = await self.get_favorite(favorite_id, user_id)

        if not favorite:
            raise HTTPException(
                status_code=status.HTTP_404_NOT_FOUND,
                detail="즐겨찾기를 찾을 수 없습니다"
            )

        # 수정
        update_dict = update_data.model_dump(exclude_unset=True)
        for field, value in update_dict.items():
            setattr(favorite, field, value)

        await self.db.commit()
        await self.db.refresh(favorite)

        return favorite

    async def remove_favorite(
        self,
        favorite_id: UUID,
        user_id: UUID
    ) -> Favorite:
        """
        즐겨찾기 삭제

        Args:
            favorite_id: 즐겨찾기 ID
            user_id: 사용자 ID

        Returns:
            Favorite: 삭제된 즐겨찾기 객체

        Raises:
            HTTPException 404: 즐겨찾기를 찾을 수 없음
        """
        favorite = await self.get_favorite(favorite_id, user_id)

        if not favorite:
            raise HTTPException(
                status_code=status.HTTP_404_NOT_FOUND,
                detail="즐겨찾기를 찾을 수 없습니다"
            )

        await self.db.delete(favorite)
        await self.db.commit()

        return favorite

    async def get_favorites(
        self,
        user_id: UUID,
        target_type: Optional[str] = None,
        group_name: Optional[str] = None,
        skip: int = 0,
        limit: int = 10,
        sort_by: str = "created_at"
    ) -> Tuple[List[Favorite], int]:
        """
        즐겨찾기 목록 조회

        Args:
            user_id: 사용자 ID
            target_type: 대상 타입 필터 (선택)
            group_name: 그룹명 필터 (선택)
            skip: 건너뛸 개수
            limit: 가져올 개수
            sort_by: 정렬 기준 (created_at, usage_count, name)

        Returns:
            Tuple[List[Favorite], int]: (즐겨찾기 목록, 전체 개수)
        """
        # 기본 쿼리
        query = select(Favorite).where(Favorite.user_id == user_id)

        # 필터 적용
        if target_type:
            query = query.where(Favorite.target_type == target_type)
        if group_name:
            query = query.where(Favorite.group_name == group_name)

        # 정렬
        if sort_by == "usage_count":
            query = query.order_by(desc(Favorite.usage_count))
        elif sort_by == "name":
            query = query.order_by(Favorite.group_name)
        else:  # created_at (기본값)
            query = query.order_by(desc(Favorite.created_at))

        # 전체 개수 조회
        count_query = select(func.count()).select_from(query.subquery())
        total_result = await self.db.execute(count_query)
        total = total_result.scalar()

        # 페이지네이션 적용
        query = query.offset(skip).limit(limit)

        # 실행
        result = await self.db.execute(query)
        favorites = result.scalars().all()

        return list(favorites), total

    async def get_groups(self, user_id: UUID) -> List[Dict[str, Any]]:
        """
        사용자의 즐겨찾기 그룹 목록 조회

        Args:
            user_id: 사용자 ID

        Returns:
            List[Dict[str, Any]]: 그룹 목록
        """
        query = select(Favorite).where(Favorite.user_id == user_id)
        result = await self.db.execute(query)
        favorites = result.scalars().all()

        # 그룹별 개수 집계
        group_counts = Counter([f.group_name for f in favorites if f.group_name])

        # 그룹 색상 매핑 (간단한 예시)
        colors = ["#FF6B6B", "#4ECDC4", "#45B7D1", "#FFA07A", "#98D8C8"]

        groups = [
            {
                "name": group_name,
                "count": count,
                "color": colors[i % len(colors)]
            }
            for i, (group_name, count) in enumerate(group_counts.items())
        ]

        return groups

    async def increment_usage(
        self,
        user_id: UUID,
        target_type: str,
        target_id: str
    ):
        """
        즐겨찾기 사용 횟수 증가

        예약 생성 시 등에서 호출하여 사용 빈도를 추적합니다.

        Args:
            user_id: 사용자 ID
            target_type: 대상 타입
            target_id: 대상 ID
        """
        query = select(Favorite).where(
            and_(
                Favorite.user_id == user_id,
                Favorite.target_type == target_type,
                Favorite.target_id == target_id
            )
        )
        result = await self.db.execute(query)
        favorite = result.scalar_one_or_none()

        if favorite:
            favorite.usage_count += 1
            favorite.last_used_at = datetime.utcnow()
            await self.db.commit()

    async def load_target_details(self, favorite: Favorite) -> Dict[str, Any]:
        """
        즐겨찾기 대상의 상세 정보 로드

        Args:
            favorite: Favorite 객체

        Returns:
            Dict[str, Any]: 대상 상세 정보
        """
        target_id = UUID(favorite.target_id)

        if favorite.target_type == "branch":
            query = select(Branch).where(Branch.id == target_id)
            result = await self.db.execute(query)
            branch = result.scalar_one_or_none()
            if branch:
                return {
                    "id": str(branch.id),
                    "name": branch.name,
                    "address": branch.address,
                    "phone": branch.phone,
                    "rating": branch.rating,
                    "image": branch.images[0] if branch.images else None,
                    "is_open": True  # 실제로는 영업시간 계산 필요
                }

        elif favorite.target_type == "staff":
            query = select(Staff).options(selectinload(Staff.branch)).where(Staff.id == target_id)
            result = await self.db.execute(query)
            staff = result.scalar_one_or_none()
            if staff:
                return {
                    "id": str(staff.id),
                    "name": staff.name,
                    "nickname": staff.nickname,
                    "branch_id": str(staff.branch_id),
                    "branch_name": staff.branch.name if staff.branch else "Unknown",
                    "position": staff.position,
                    "rating": staff.rating,
                    "specialties": staff.specialties or [],
                    "profile_image": staff.profile_image,
                    "next_available": None  # 실제로는 스케줄 조회 필요
                }

        elif favorite.target_type == "service":
            # 서비스 정보 (더미 데이터)
            return {
                "id": favorite.target_id,
                "name": "서비스명",
                "category": "nail_art",
                "price": 50000,
                "duration": 90,
                "description": "서비스 설명",
                "image": None
            }

        return {}
