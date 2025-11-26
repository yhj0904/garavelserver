"""
Inventory Service

재고 관련 비즈니스 로직을 처리합니다.

Functions:
    - create_inventory: 재고 생성
    - get_inventory: 재고 조회
    - update_inventory: 재고 수정
    - delete_inventory: 재고 삭제
    - get_inventories: 재고 목록 조회
    - adjust_stock: 재고 수량 조정
    - get_low_stock_items: 재고 부족 아이템 조회
    - get_stats: 재고 통계

Features:
    - 재고 상태 자동 계산 (available, low_stock, out_of_stock)
    - SKU 중복 검사
    - 권한 검증 (관리자만 CRUD 가능)
    - 재고 부족 알림
"""
from typing import List, Optional, Dict, Any, Tuple
from uuid import UUID
from collections import Counter

from sqlalchemy import select, func, and_, or_, desc
from sqlalchemy.ext.asyncio import AsyncSession
from sqlalchemy.orm import selectinload
from fastapi import HTTPException, status

from app.models.booking import Inventory
from app.models.branch import Branch
from app.models.user import User
from app.schemas.inventory import InventoryCreate, InventoryUpdate, InventoryStockUpdate


class InventoryService:
    """
    재고 서비스

    재고 생성, 조회, 수정, 삭제 및 통계 조회를 처리합니다.
    """

    def __init__(self, db: AsyncSession):
        """
        InventoryService 초기화

        Args:
            db: 데이터베이스 세션
        """
        self.db = db

    async def create_inventory(
        self,
        admin_user_id: UUID,
        inventory_data: InventoryCreate
    ) -> Inventory:
        """
        재고 생성

        Args:
            admin_user_id: 관리자 ID
            inventory_data: 재고 생성 데이터

        Returns:
            Inventory: 생성된 재고 객체

        Raises:
            HTTPException 403: 관리자 권한 없음
            HTTPException 404: 지점을 찾을 수 없음
            HTTPException 400: SKU 중복
        """
        # 관리자 권한 확인
        await self._verify_admin(admin_user_id)

        # 지점 존재 여부 확인
        branch_query = select(Branch).where(Branch.id == inventory_data.branch_id)
        branch_result = await self.db.execute(branch_query)
        branch = branch_result.scalar_one_or_none()

        if not branch:
            raise HTTPException(
                status_code=status.HTTP_404_NOT_FOUND,
                detail="지점을 찾을 수 없습니다"
            )

        # SKU 중복 확인
        existing_query = select(Inventory).where(Inventory.sku == inventory_data.sku)
        existing_result = await self.db.execute(existing_query)
        existing_inventory = existing_result.scalar_one_or_none()

        if existing_inventory:
            raise HTTPException(
                status_code=status.HTTP_400_BAD_REQUEST,
                detail=f"SKU '{inventory_data.sku}'가 이미 존재합니다"
            )

        # 재고 상태 계산
        status_value = self._calculate_status(
            inventory_data.quantity,
            inventory_data.min_quantity
        )

        # 재고 생성
        inventory = Inventory(
            branch_id=inventory_data.branch_id,
            category=inventory_data.category,
            name=inventory_data.name,
            sku=inventory_data.sku,
            description=inventory_data.description,
            unit=inventory_data.unit,
            quantity=inventory_data.quantity,
            min_quantity=inventory_data.min_quantity,
            max_quantity=inventory_data.max_quantity,
            cost_price=inventory_data.cost_price,
            selling_price=inventory_data.selling_price,
            status=status_value,
            images=inventory_data.images or []
        )

        self.db.add(inventory)
        await self.db.commit()
        await self.db.refresh(inventory)

        return inventory

    def _calculate_status(self, quantity: int, min_quantity: int) -> str:
        """
        재고 상태 계산

        Args:
            quantity: 현재 수량
            min_quantity: 최소 수량

        Returns:
            str: 재고 상태 (available, low_stock, out_of_stock)
        """
        if quantity == 0:
            return "out_of_stock"
        elif quantity <= min_quantity:
            return "low_stock"
        else:
            return "available"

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
                detail="관리자만 재고를 관리할 수 있습니다"
            )

    async def get_inventory(self, inventory_id: UUID) -> Optional[Inventory]:
        """
        재고 조회

        Args:
            inventory_id: 재고 ID

        Returns:
            Optional[Inventory]: 재고 객체 또는 None
        """
        query = (
            select(Inventory)
            .options(selectinload(Inventory.branch))
            .where(Inventory.id == inventory_id)
        )
        result = await self.db.execute(query)
        return result.scalar_one_or_none()

    async def update_inventory(
        self,
        inventory_id: UUID,
        admin_user_id: UUID,
        update_data: InventoryUpdate
    ) -> Optional[Inventory]:
        """
        재고 수정

        Args:
            inventory_id: 재고 ID
            admin_user_id: 관리자 ID
            update_data: 수정할 데이터

        Returns:
            Optional[Inventory]: 수정된 재고 객체

        Raises:
            HTTPException 403: 관리자 권한 없음
            HTTPException 404: 재고를 찾을 수 없음
        """
        # 관리자 권한 확인
        await self._verify_admin(admin_user_id)

        # 재고 조회
        inventory = await self.get_inventory(inventory_id)

        if not inventory:
            raise HTTPException(
                status_code=status.HTTP_404_NOT_FOUND,
                detail="재고를 찾을 수 없습니다"
            )

        # 수정
        update_dict = update_data.model_dump(exclude_unset=True)
        for field, value in update_dict.items():
            setattr(inventory, field, value)

        # 수량이나 최소 수량이 변경되면 상태 재계산
        if 'min_quantity' in update_dict or 'quantity' in update_dict:
            inventory.status = self._calculate_status(
                inventory.quantity,
                inventory.min_quantity
            )

        await self.db.commit()
        await self.db.refresh(inventory)

        return inventory

    async def delete_inventory(
        self,
        inventory_id: UUID,
        admin_user_id: UUID
    ) -> Inventory:
        """
        재고 삭제

        Args:
            inventory_id: 재고 ID
            admin_user_id: 관리자 ID

        Returns:
            Inventory: 삭제된 재고 객체

        Raises:
            HTTPException 403: 관리자 권한 없음
            HTTPException 404: 재고를 찾을 수 없음
        """
        # 관리자 권한 확인
        await self._verify_admin(admin_user_id)

        # 재고 조회
        inventory = await self.get_inventory(inventory_id)

        if not inventory:
            raise HTTPException(
                status_code=status.HTTP_404_NOT_FOUND,
                detail="재고를 찾을 수 없습니다"
            )

        # 소프트 삭제 (is_active = False)
        inventory.is_active = False
        await self.db.commit()
        await self.db.refresh(inventory)

        return inventory

    async def get_inventories(
        self,
        branch_id: Optional[UUID] = None,
        category: Optional[str] = None,
        status_filter: Optional[str] = None,
        is_active: bool = True,
        skip: int = 0,
        limit: int = 20
    ) -> Tuple[List[Inventory], int, int, int]:
        """
        재고 목록 조회

        Args:
            branch_id: 지점 ID 필터 (선택)
            category: 카테고리 필터 (선택)
            status_filter: 상태 필터 (선택)
            is_active: 활성 상태 필터
            skip: 건너뛸 개수
            limit: 가져올 개수

        Returns:
            Tuple[List[Inventory], int, int, int]: (재고 목록, 전체 개수, 재고부족 개수, 재고없음 개수)
        """
        # 기본 쿼리
        query = select(Inventory).where(Inventory.is_active == is_active)

        # 필터 적용
        if branch_id:
            query = query.where(Inventory.branch_id == branch_id)
        if category:
            query = query.where(Inventory.category == category)
        if status_filter:
            query = query.where(Inventory.status == status_filter)

        # 정렬 (재고 부족 우선, 이름순)
        query = query.order_by(
            Inventory.status.desc(),  # out_of_stock, low_stock, available 순
            Inventory.name
        )

        # 전체 개수 조회
        count_query = select(func.count()).select_from(query.subquery())
        total_result = await self.db.execute(count_query)
        total = total_result.scalar()

        # 재고 부족 개수
        low_stock_query = select(func.count()).where(
            and_(
                Inventory.is_active == is_active,
                Inventory.status == "low_stock"
            )
        )
        if branch_id:
            low_stock_query = low_stock_query.where(Inventory.branch_id == branch_id)
        low_stock_result = await self.db.execute(low_stock_query)
        low_stock_count = low_stock_result.scalar()

        # 재고 없음 개수
        out_of_stock_query = select(func.count()).where(
            and_(
                Inventory.is_active == is_active,
                Inventory.status == "out_of_stock"
            )
        )
        if branch_id:
            out_of_stock_query = out_of_stock_query.where(Inventory.branch_id == branch_id)
        out_of_stock_result = await self.db.execute(out_of_stock_query)
        out_of_stock_count = out_of_stock_result.scalar()

        # 페이지네이션 적용
        query = query.offset(skip).limit(limit)

        # 관계 데이터 로드
        query = query.options(selectinload(Inventory.branch))

        # 실행
        result = await self.db.execute(query)
        inventories = result.scalars().all()

        return list(inventories), total, low_stock_count, out_of_stock_count

    async def adjust_stock(
        self,
        inventory_id: UUID,
        admin_user_id: UUID,
        adjustment_data: InventoryStockUpdate
    ) -> Inventory:
        """
        재고 수량 조정

        Args:
            inventory_id: 재고 ID
            admin_user_id: 관리자 ID
            adjustment_data: 조정 데이터

        Returns:
            Inventory: 조정된 재고 객체

        Raises:
            HTTPException 403: 관리자 권한 없음
            HTTPException 404: 재고를 찾을 수 없음
            HTTPException 400: 잘못된 수량 조정
        """
        # 관리자 권한 확인
        await self._verify_admin(admin_user_id)

        # 재고 조회
        inventory = await self.get_inventory(inventory_id)

        if not inventory:
            raise HTTPException(
                status_code=status.HTTP_404_NOT_FOUND,
                detail="재고를 찾을 수 없습니다"
            )

        # 수량 조정
        if adjustment_data.adjustment_type == "add":
            inventory.quantity += adjustment_data.quantity
        elif adjustment_data.adjustment_type == "subtract":
            if inventory.quantity < adjustment_data.quantity:
                raise HTTPException(
                    status_code=status.HTTP_400_BAD_REQUEST,
                    detail=f"재고가 부족합니다 (현재: {inventory.quantity})"
                )
            inventory.quantity -= adjustment_data.quantity
        elif adjustment_data.adjustment_type == "set":
            inventory.quantity = adjustment_data.quantity

        # 상태 재계산
        inventory.status = self._calculate_status(
            inventory.quantity,
            inventory.min_quantity
        )

        await self.db.commit()
        await self.db.refresh(inventory)

        # TODO: 재고 부족 시 알림 발송 (Celery)
        if inventory.status in ["low_stock", "out_of_stock"]:
            await self._send_low_stock_alert(inventory)

        return inventory

    async def _send_low_stock_alert(self, inventory: Inventory):
        """
        재고 부족 알림 발송 (백그라운드)

        Args:
            inventory: 재고 객체
        """
        # TODO: Celery task로 구현
        print(f"[INVENTORY ALERT] Low stock for {inventory.name} (SKU: {inventory.sku})")
        print(f"  Current quantity: {inventory.quantity}")
        print(f"  Minimum quantity: {inventory.min_quantity}")

    async def get_low_stock_items(
        self,
        branch_id: Optional[UUID] = None
    ) -> List[Inventory]:
        """
        재고 부족 아이템 조회

        Args:
            branch_id: 지점 ID (선택)

        Returns:
            List[Inventory]: 재고 부족 아이템 목록
        """
        query = select(Inventory).where(
            and_(
                Inventory.is_active == True,
                or_(
                    Inventory.status == "low_stock",
                    Inventory.status == "out_of_stock"
                )
            )
        ).options(selectinload(Inventory.branch))

        if branch_id:
            query = query.where(Inventory.branch_id == branch_id)

        query = query.order_by(Inventory.status.desc(), Inventory.name)

        result = await self.db.execute(query)
        return list(result.scalars().all())

    async def get_stats(
        self,
        branch_id: Optional[UUID] = None
    ) -> Dict[str, Any]:
        """
        재고 통계 조회

        Args:
            branch_id: 지점 ID (선택)

        Returns:
            Dict[str, Any]: 재고 통계 정보
        """
        # 기본 쿼리
        query = select(Inventory).where(Inventory.is_active == True)

        if branch_id:
            query = query.where(Inventory.branch_id == branch_id)

        result = await self.db.execute(query)
        inventories = result.scalars().all()

        # 총 재고 가치 계산
        total_value = sum(
            (inv.cost_price or 0) * inv.quantity
            for inv in inventories
        )

        # 카테고리별 집계
        category_counts = Counter([inv.category for inv in inventories])

        # 상태별 집계
        status_counts = Counter([inv.status for inv in inventories])

        # 재고 부족 아이템 (최대 10개)
        low_stock_items = [
            inv for inv in inventories
            if inv.status in ["low_stock", "out_of_stock"]
        ][:10]

        return {
            "total_items": len(inventories),
            "total_value": total_value,
            "by_category": dict(category_counts),
            "by_status": dict(status_counts),
            "low_stock_items": low_stock_items
        }
