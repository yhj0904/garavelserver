"""
Favorite API Router

즐겨찾기 관련 REST API 엔드포인트를 제공합니다.

Features:
    - 즐겨찾기 추가 (POST /favorites)
    - 즐겨찾기 목록 조회 (GET /favorites)
    - 즐겨찾기 상세 조회 (GET /favorites/{id})
    - 즐겨찾기 수정 (PATCH /favorites/{id})
    - 즐겨찾기 삭제 (DELETE /favorites/{id})
    - 그룹 목록 조회 (GET /favorites/groups)
"""
from typing import Optional
from uuid import UUID

from fastapi import APIRouter, Depends, HTTPException, status, Query
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.database import get_db
from app.core.deps import get_current_user
from app.models.user import User
from app.services.favorite import FavoriteService
from app.schemas.favorite import (
    FavoriteCreate,
    FavoriteUpdate,
    FavoriteResponse,
    FavoriteListResponse,
    FavoriteGroup
)

router = APIRouter()


async def _map_favorite_to_response(
    favorite,
    service: FavoriteService
) -> FavoriteResponse:
    """
    Favorite 모델을 FavoriteResponse 스키마로 변환

    Args:
        favorite: Favorite 모델 인스턴스
        service: FavoriteService 인스턴스

    Returns:
        FavoriteResponse: 변환된 응답 스키마
    """
    # 대상 상세 정보 로드
    target_details = await service.load_target_details(favorite)

    return FavoriteResponse(
        id=favorite.id,
        user_id=favorite.user_id,
        target_type=favorite.target_type,
        target_id=favorite.target_id,
        target=target_details,
        group_name=favorite.group_name,
        notes=favorite.notes,
        usage_count=favorite.usage_count,
        last_used_at=favorite.last_used_at,
        created_at=favorite.created_at,
        updated_at=favorite.updated_at
    )


@router.post(
    "",
    response_model=FavoriteResponse,
    status_code=status.HTTP_201_CREATED,
    summary="즐겨찾기 추가",
    description="""
    지점, 직원, 서비스를 즐겨찾기에 추가합니다.

    ## 작동 방식
    1. 대상 존재 여부 확인 (branch, staff, service)
    2. 중복 확인 (같은 대상은 한 번만 추가 가능)
    3. 즐겨찾기 생성

    ## 대상 타입
    - **branch**: 지점
    - **staff**: 직원
    - **service**: 서비스

    ## 선택 기능
    - 그룹명 지정 (예: "자주 가는 지점", "좋아하는 디자인")
    - 메모 추가

    ## 권한
    - 인증된 사용자
    """
)
async def add_favorite(
    favorite_data: FavoriteCreate,
    current_user: User = Depends(get_current_user),
    db: AsyncSession = Depends(get_db)
):
    """
    즐겨찾기 추가 엔드포인트

    Args:
        favorite_data: 즐겨찾기 데이터
        current_user: 현재 로그인한 사용자
        db: 데이터베이스 세션

    Returns:
        FavoriteResponse: 생성된 즐겨찾기 정보

    Raises:
        HTTPException 404: 대상을 찾을 수 없음
        HTTPException 400: 이미 즐겨찾기에 추가됨
    """
    service = FavoriteService(db)
    favorite = await service.add_favorite(current_user.id, favorite_data)
    return await _map_favorite_to_response(favorite, service)


@router.get(
    "",
    response_model=FavoriteListResponse,
    summary="즐겨찾기 목록 조회",
    description="""
    즐겨찾기 목록을 조회합니다.

    ## 기능
    - 페이지네이션 지원 (page, size)
    - 타입별 필터링 (type: branch, staff, service, all)
    - 그룹별 필터링 (group_id)
    - 정렬 (최신순, 사용빈도순, 이름순)
    - 그룹 목록 함께 반환

    ## 정렬 옵션
    - created_at: 최신 추가순 (기본값)
    - usage_count: 사용 빈도 높은 순
    - name: 그룹명 순

    ## 응답 정보
    - 각 즐겨찾기의 대상 상세 정보 포함
    - 그룹별 개수 통계
    """
)
async def get_favorites(
    page: int = Query(1, ge=1, description="페이지 번호"),
    size: int = Query(10, ge=1, le=100, description="페이지 크기"),
    type: Optional[str] = Query(None, description="타입 필터 (branch, staff, service)"),
    group_name: Optional[str] = Query(None, description="그룹명 필터"),
    sort_by: str = Query("created_at", description="정렬 기준 (created_at, usage_count, name)"),
    current_user: User = Depends(get_current_user),
    db: AsyncSession = Depends(get_db)
):
    """
    즐겨찾기 목록 조회 엔드포인트

    Args:
        page: 페이지 번호
        size: 페이지 크기
        type: 타입 필터 (선택)
        group_name: 그룹명 필터 (선택)
        sort_by: 정렬 기준
        current_user: 현재 로그인한 사용자
        db: 데이터베이스 세션

    Returns:
        FavoriteListResponse: 페이지네이션된 즐겨찾기 목록 및 그룹 정보
    """
    service = FavoriteService(db)
    skip = (page - 1) * size

    favorites, total = await service.get_favorites(
        user_id=current_user.id,
        target_type=type,
        group_name=group_name,
        skip=skip,
        limit=size,
        sort_by=sort_by
    )

    # 그룹 목록 조회
    groups_data = await service.get_groups(current_user.id)
    groups = [FavoriteGroup(**g) for g in groups_data]

    # 각 즐겨찾기의 대상 정보 로드
    items = []
    for favorite in favorites:
        items.append(await _map_favorite_to_response(favorite, service))

    return FavoriteListResponse(
        total=total,
        page=page,
        size=size,
        items=items,
        groups=groups
    )


@router.get(
    "/groups",
    response_model=list[FavoriteGroup],
    summary="그룹 목록 조회",
    description="""
    즐겨찾기 그룹 목록을 조회합니다.

    ## 제공 정보
    - 그룹명
    - 그룹별 즐겨찾기 개수
    - 그룹 표시 색상

    ## 사용 시나리오
    - 즐겨찾기 필터링 UI 구성
    - 그룹별 통계 표시
    """
)
async def get_favorite_groups(
    current_user: User = Depends(get_current_user),
    db: AsyncSession = Depends(get_db)
):
    """
    그룹 목록 조회 엔드포인트

    Args:
        current_user: 현재 로그인한 사용자
        db: 데이터베이스 세션

    Returns:
        List[FavoriteGroup]: 그룹 목록
    """
    service = FavoriteService(db)
    groups_data = await service.get_groups(current_user.id)
    return [FavoriteGroup(**g) for g in groups_data]


@router.get(
    "/{favorite_id}",
    response_model=FavoriteResponse,
    summary="즐겨찾기 상세 조회",
    description="""
    특정 즐겨찾기의 상세 정보를 조회합니다.

    ## 제공 정보
    - 즐겨찾기 기본 정보
    - 대상의 상세 정보 (지점/직원/서비스)
    - 사용 횟수 및 최근 사용 시간

    ## 권한
    - 본인의 즐겨찾기만 조회 가능
    """
)
async def get_favorite(
    favorite_id: UUID,
    current_user: User = Depends(get_current_user),
    db: AsyncSession = Depends(get_db)
):
    """
    즐겨찾기 상세 조회 엔드포인트

    Args:
        favorite_id: 즐겨찾기 ID
        current_user: 현재 로그인한 사용자
        db: 데이터베이스 세션

    Returns:
        FavoriteResponse: 즐겨찾기 상세 정보

    Raises:
        HTTPException 404: 즐겨찾기를 찾을 수 없음
    """
    service = FavoriteService(db)
    favorite = await service.get_favorite(favorite_id, current_user.id)

    if not favorite:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="즐겨찾기를 찾을 수 없습니다"
        )

    return await _map_favorite_to_response(favorite, service)


@router.patch(
    "/{favorite_id}",
    response_model=FavoriteResponse,
    summary="즐겨찾기 수정",
    description="""
    즐겨찾기 정보를 수정합니다.

    ## 수정 가능 항목
    - 그룹명 (group_name)
    - 메모 (notes)

    ## 제약사항
    - 본인의 즐겨찾기만 수정 가능
    - 대상 타입 및 대상 ID는 수정 불가

    ## 권한
    - 인증된 사용자 (본인만)
    """
)
async def update_favorite(
    favorite_id: UUID,
    update_data: FavoriteUpdate,
    current_user: User = Depends(get_current_user),
    db: AsyncSession = Depends(get_db)
):
    """
    즐겨찾기 수정 엔드포인트

    Args:
        favorite_id: 즐겨찾기 ID
        update_data: 수정할 데이터
        current_user: 현재 로그인한 사용자
        db: 데이터베이스 세션

    Returns:
        FavoriteResponse: 수정된 즐겨찾기 정보

    Raises:
        HTTPException 404: 즐겨찾기를 찾을 수 없음
    """
    service = FavoriteService(db)
    favorite = await service.update_favorite(favorite_id, current_user.id, update_data)

    if not favorite:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="즐겨찾기를 찾을 수 없습니다"
        )

    return await _map_favorite_to_response(favorite, service)


@router.delete(
    "/{favorite_id}",
    response_model=FavoriteResponse,
    summary="즐겨찾기 삭제",
    description="""
    즐겨찾기를 삭제합니다.

    ## 작동 방식
    - 하드 삭제 (데이터베이스에서 완전히 제거)
    - 삭제 후 복구 불가

    ## 제약사항
    - 본인의 즐겨찾기만 삭제 가능

    ## 권한
    - 인증된 사용자 (본인만)
    """
)
async def remove_favorite(
    favorite_id: UUID,
    current_user: User = Depends(get_current_user),
    db: AsyncSession = Depends(get_db)
):
    """
    즐겨찾기 삭제 엔드포인트

    Args:
        favorite_id: 즐겨찾기 ID
        current_user: 현재 로그인한 사용자
        db: 데이터베이스 세션

    Returns:
        FavoriteResponse: 삭제된 즐겨찾기 정보

    Raises:
        HTTPException 404: 즐겨찾기를 찾을 수 없음
    """
    service = FavoriteService(db)
    favorite = await service.remove_favorite(favorite_id, current_user.id)
    return await _map_favorite_to_response(favorite, service)
