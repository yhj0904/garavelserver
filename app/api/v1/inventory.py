"""
Inventory API Router

재고 관련 REST API 엔드포인트를 제공합니다.

Features:
    - 재고 목록 조회 (GET /inventory)
    - 재고 상세 조회 (GET /inventory/{id})
    - 재고 생성 (POST /inventory) - 관리자만
    - 재고 수정 (PATCH /inventory/{id}) - 관리자만
    - 재고 삭제 (DELETE /inventory/{id}) - 관리자만
    - 재고 수량 조정 (PATCH /inventory/{id}/stock) - 관리자만
    - 재고 부족 알림 (GET /inventory/low-stock)
    - 재고 통계 (GET /inventory/stats)
"""
from typing import Optional
from uuid import UUID

from fastapi import APIRouter, Depends, HTTPException, status, Query
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.database import get_db
from app.core.deps import get_current_user
from app.models.user import User
from app.services.inventory import InventoryService
from app.schemas.inventory import (
    InventoryCreate,
    InventoryUpdate,
    InventoryStockUpdate,
    InventoryResponse,
    InventoryListResponse,
    InventoryStats
)

router = APIRouter()


def _map_inventory_to_response(inventory) -> InventoryResponse:
    """
    Inventory 모델을 InventoryResponse 스키마로 변환

    Args:
        inventory: Inventory 모델 인스턴스

    Returns:
        InventoryResponse: 변환된 응답 스키마
    """
    return InventoryResponse(
        id=inventory.id,
        branch_id=inventory.branch_id,
        branch_name=inventory.branch.name if inventory.branch else "Unknown",
        category=inventory.category,
        name=inventory.name,
        sku=inventory.sku,
        description=inventory.description,
        unit=inventory.unit,
        quantity=inventory.quantity,
        min_quantity=inventory.min_quantity,
        max_quantity=inventory.max_quantity,
        cost_price=inventory.cost_price,
        selling_price=inventory.selling_price,
        status=inventory.status,
        is_active=inventory.is_active,
        images=inventory.images or [],
        created_at=inventory.created_at,
        updated_at=inventory.updated_at
    )


@router.get(
    "",
    response_model=InventoryListResponse,
    summary="재고 목록 조회",
    description="""
    재고 목록을 조회합니다.

    ## 기능
    - 페이지네이션 지원 (page, size)
    - 지점별 필터링 (branch_id)
    - 카테고리별 필터링 (category)
    - 상태별 필터링 (status: available, low_stock, out_of_stock)
    - 활성/비활성 필터링 (is_active)
    - 재고 부족/없음 개수 제공

    ## 정렬 순서
    1. 재고 상태 (재고 없음 > 재고 부족 > 정상)
    2. 이름순

    ## 권한
    - 인증된 사용자 (조회만)
    - 관리자 (전체 관리)
    """
)
async def get_inventories(
    page: int = Query(1, ge=1, description="페이지 번호"),
    size: int = Query(20, ge=1, le=100, description="페이지 크기"),
    branch_id: Optional[UUID] = Query(None, description="지점 ID 필터"),
    category: Optional[str] = Query(None, description="카테고리 필터"),
    status: Optional[str] = Query(None, description="상태 필터 (available, low_stock, out_of_stock)"),
    is_active: bool = Query(True, description="활성 상태 필터"),
    db: AsyncSession = Depends(get_db)
):
    """
    재고 목록 조회 엔드포인트

    Args:
        page: 페이지 번호
        size: 페이지 크기
        branch_id: 지점 ID 필터 (선택)
        category: 카테고리 필터 (선택)
        status: 상태 필터 (선택)
        is_active: 활성 상태 필터
        db: 데이터베이스 세션

    Returns:
        InventoryListResponse: 페이지네이션된 재고 목록
    """
    service = InventoryService(db)
    skip = (page - 1) * size

    inventories, total, low_stock_count, out_of_stock_count = await service.get_inventories(
        branch_id=branch_id,
        category=category,
        status_filter=status,
        is_active=is_active,
        skip=skip,
        limit=size
    )

    return InventoryListResponse(
        total=total,
        page=page,
        size=size,
        items=[_map_inventory_to_response(inv) for inv in inventories],
        low_stock_count=low_stock_count,
        out_of_stock_count=out_of_stock_count
    )


@router.get(
    "/stats",
    response_model=InventoryStats,
    summary="재고 통계 조회",
    description="""
    재고 통계를 조회합니다.

    ## 제공 정보
    - 전체 재고 아이템 개수
    - 총 재고 가치 (원가 기준)
    - 카테고리별 아이템 개수
    - 상태별 아이템 개수
    - 재고 부족 아이템 목록 (최대 10개)

    ## 사용 시나리오
    - 대시보드 메인 화면
    - 재고 현황 리포트
    - 재고 부족 알림
    """
)
async def get_inventory_stats(
    branch_id: Optional[UUID] = Query(None, description="지점 ID (전체 통계는 생략)"),
    current_user: User = Depends(get_current_user),
    db: AsyncSession = Depends(get_db)
):
    """
    재고 통계 조회 엔드포인트

    Args:
        branch_id: 지점 ID (선택)
        current_user: 현재 로그인한 사용자
        db: 데이터베이스 세션

    Returns:
        InventoryStats: 재고 통계 정보
    """
    service = InventoryService(db)
    stats = await service.get_stats(branch_id=branch_id)

    return InventoryStats(
        total_items=stats["total_items"],
        total_value=stats["total_value"],
        by_category=stats["by_category"],
        by_status=stats["by_status"],
        low_stock_items=[_map_inventory_to_response(inv) for inv in stats["low_stock_items"]]
    )


@router.get(
    "/low-stock",
    response_model=list[InventoryResponse],
    summary="재고 부족 아이템 조회",
    description="""
    재고가 부족하거나 없는 아이템을 조회합니다.

    ## 조회 대상
    - 재고 부족 (low_stock): 현재 수량 ≤ 최소 수량
    - 재고 없음 (out_of_stock): 현재 수량 = 0

    ## 정렬 순서
    1. 재고 상태 (없음 > 부족)
    2. 이름순

    ## 권한
    - 관리자만 조회 가능
    """
)
async def get_low_stock_items(
    branch_id: Optional[UUID] = Query(None, description="지점 ID (전체 조회는 생략)"),
    current_user: User = Depends(get_current_user),
    db: AsyncSession = Depends(get_db)
):
    """
    재고 부족 아이템 조회 엔드포인트

    Args:
        branch_id: 지점 ID (선택)
        current_user: 현재 로그인한 관리자
        db: 데이터베이스 세션

    Returns:
        List[InventoryResponse]: 재고 부족 아이템 목록
    """
    service = InventoryService(db)
    inventories = await service.get_low_stock_items(branch_id=branch_id)
    return [_map_inventory_to_response(inv) for inv in inventories]


@router.get(
    "/{inventory_id}",
    response_model=InventoryResponse,
    summary="재고 상세 조회",
    description="""
    특정 재고의 상세 정보를 조회합니다.

    ## 제공 정보
    - 재고 기본 정보
    - 지점 정보
    - 수량 및 가격 정보
    - 재고 상태
    - 이미지

    ## 권한
    - 인증된 사용자
    """
)
async def get_inventory(
    inventory_id: UUID,
    db: AsyncSession = Depends(get_db)
):
    """
    재고 상세 조회 엔드포인트

    Args:
        inventory_id: 재고 ID
        db: 데이터베이스 세션

    Returns:
        InventoryResponse: 재고 상세 정보

    Raises:
        HTTPException 404: 재고를 찾을 수 없음
    """
    service = InventoryService(db)
    inventory = await service.get_inventory(inventory_id)

    if not inventory:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="재고를 찾을 수 없습니다"
        )

    return _map_inventory_to_response(inventory)


@router.post(
    "",
    response_model=InventoryResponse,
    status_code=status.HTTP_201_CREATED,
    summary="재고 생성",
    description="""
    새로운 재고 아이템을 등록합니다.

    ## 작동 방식
    1. 관리자 권한 확인
    2. 지점 존재 여부 확인
    3. SKU 중복 검사
    4. 재고 상태 자동 계산
    5. 재고 생성

    ## 재고 상태 계산 규칙
    - out_of_stock: 수량 = 0
    - low_stock: 수량 ≤ 최소 수량
    - available: 수량 > 최소 수량

    ## 권한
    - 지점 관리자 (branch_manager)
    - 마스터 관리자 (master)
    """
)
async def create_inventory(
    inventory_data: InventoryCreate,
    current_user: User = Depends(get_current_user),
    db: AsyncSession = Depends(get_db)
):
    """
    재고 생성 엔드포인트

    Args:
        inventory_data: 재고 생성 데이터
        current_user: 현재 로그인한 관리자
        db: 데이터베이스 세션

    Returns:
        InventoryResponse: 생성된 재고 정보

    Raises:
        HTTPException 403: 관리자 권한 없음
        HTTPException 404: 지점을 찾을 수 없음
        HTTPException 400: SKU 중복
    """
    service = InventoryService(db)
    inventory = await service.create_inventory(current_user.id, inventory_data)
    return _map_inventory_to_response(inventory)


@router.patch(
    "/{inventory_id}",
    response_model=InventoryResponse,
    summary="재고 수정",
    description="""
    재고 정보를 수정합니다.

    ## 수정 가능 항목
    - 이름, 설명, 카테고리
    - 단위
    - 최소/최대 수량
    - 원가/판매가
    - 이미지
    - 활성 상태

    ## 주의사항
    - SKU는 수정 불가
    - 수량 조정은 별도 엔드포인트 사용 (PATCH /{id}/stock)
    - 최소 수량 변경 시 재고 상태 자동 재계산

    ## 권한
    - 지점 관리자 (branch_manager)
    - 마스터 관리자 (master)
    """
)
async def update_inventory(
    inventory_id: UUID,
    update_data: InventoryUpdate,
    current_user: User = Depends(get_current_user),
    db: AsyncSession = Depends(get_db)
):
    """
    재고 수정 엔드포인트

    Args:
        inventory_id: 재고 ID
        update_data: 수정할 데이터
        current_user: 현재 로그인한 관리자
        db: 데이터베이스 세션

    Returns:
        InventoryResponse: 수정된 재고 정보

    Raises:
        HTTPException 403: 관리자 권한 없음
        HTTPException 404: 재고를 찾을 수 없음
    """
    service = InventoryService(db)
    inventory = await service.update_inventory(inventory_id, current_user.id, update_data)

    if not inventory:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="재고를 찾을 수 없습니다"
        )

    return _map_inventory_to_response(inventory)


@router.delete(
    "/{inventory_id}",
    response_model=InventoryResponse,
    summary="재고 삭제",
    description="""
    재고를 삭제합니다.

    ## 작동 방식
    - 소프트 삭제 (is_active = False)
    - 실제 데이터는 유지됨
    - 목록 조회에서 제외됨

    ## 권한
    - 지점 관리자 (branch_manager)
    - 마스터 관리자 (master)
    """
)
async def delete_inventory(
    inventory_id: UUID,
    current_user: User = Depends(get_current_user),
    db: AsyncSession = Depends(get_db)
):
    """
    재고 삭제 엔드포인트

    Args:
        inventory_id: 재고 ID
        current_user: 현재 로그인한 관리자
        db: 데이터베이스 세션

    Returns:
        InventoryResponse: 삭제된 재고 정보

    Raises:
        HTTPException 403: 관리자 권한 없음
        HTTPException 404: 재고를 찾을 수 없음
    """
    service = InventoryService(db)
    inventory = await service.delete_inventory(inventory_id, current_user.id)
    return _map_inventory_to_response(inventory)


@router.patch(
    "/{inventory_id}/stock",
    response_model=InventoryResponse,
    summary="재고 수량 조정",
    description="""
    재고 수량을 조정합니다.

    ## 조정 타입
    - **add**: 입고 (현재 수량에 더하기)
    - **subtract**: 출고 (현재 수량에서 빼기)
    - **set**: 직접 설정 (현재 수량을 특정 값으로 변경)

    ## 작동 방식
    1. 수량 조정
    2. 재고 상태 자동 재계산
    3. 재고 부족 시 알림 발송 (백그라운드)

    ## 주의사항
    - subtract 시 현재 수량보다 많이 빼면 에러
    - 재고 부족/없음 상태가 되면 관리자에게 알림

    ## 권한
    - 지점 관리자 (branch_manager)
    - 마스터 관리자 (master)
    """
)
async def adjust_inventory_stock(
    inventory_id: UUID,
    adjustment_data: InventoryStockUpdate,
    current_user: User = Depends(get_current_user),
    db: AsyncSession = Depends(get_db)
):
    """
    재고 수량 조정 엔드포인트

    Args:
        inventory_id: 재고 ID
        adjustment_data: 조정 데이터
        current_user: 현재 로그인한 관리자
        db: 데이터베이스 세션

    Returns:
        InventoryResponse: 조정된 재고 정보

    Raises:
        HTTPException 403: 관리자 권한 없음
        HTTPException 404: 재고를 찾을 수 없음
        HTTPException 400: 잘못된 수량 조정
    """
    service = InventoryService(db)
    inventory = await service.adjust_stock(inventory_id, current_user.id, adjustment_data)
    return _map_inventory_to_response(inventory)
