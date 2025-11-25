"""
Branch API Router

지점 관련 REST API 엔드포인트를 제공합니다.

Features:
    - 지점 목록 조회 (GET /branches)
    - 지점 상세 조회 (GET /branches/{id})
    - 지점별 직원 목록 (GET /branches/{id}/staff)
    - 주변 지점 검색 (GET /branches/nearby)
    - 영업시간 조회 (GET /branches/{id}/business-hours)
"""
from typing import List, Optional
from uuid import UUID
from fastapi import APIRouter, Depends, HTTPException, status, Query
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.database import get_db
from app.services.branch import BranchService
from app.schemas.booking import BranchResponse, StaffResponse

router = APIRouter()


class BranchListResponse(BranchResponse):
    """지점 목록 응답 (페이지네이션 정보 포함)"""
    pass


@router.get(
    "",
    response_model=dict,
    summary="지점 목록 조회",
    description="""
    모든 지점 목록을 조회합니다.

    ## 기능
    - 페이지네이션 지원 (page, size)
    - 활성 상태 필터링 (is_active)
    - 검색 기능 (지점명, 주소, 설명)

    ## 권한
    - 인증 불필요 (공개 API)
    """
)
async def get_branches(
    page: int = Query(1, ge=1, description="페이지 번호"),
    size: int = Query(10, ge=1, le=100, description="페이지 크기"),
    is_active: Optional[bool] = Query(True, description="활성 상태 필터 (null이면 전체)"),
    search: Optional[str] = Query(None, description="검색어 (지점명, 주소)"),
    db: AsyncSession = Depends(get_db)
):
    """
    지점 목록 조회 엔드포인트

    Args:
        page: 페이지 번호 (1부터 시작)
        size: 페이지 크기 (1-100)
        is_active: 활성 상태 필터
        search: 검색어
        db: 데이터베이스 세션

    Returns:
        dict: 페이지네이션된 지점 목록

    Example Response:
        {
            "total": 50,
            "page": 1,
            "size": 10,
            "items": [...]
        }
    """
    service = BranchService(db)
    skip = (page - 1) * size
    branches, total = await service.get_branches(
        skip=skip,
        limit=size,
        is_active=is_active,
        search=search
    )

    return {
        "total": total,
        "page": page,
        "size": size,
        "items": [
            BranchResponse(
                id=branch.id,
                name=branch.name,
                code=branch.code,
                description=branch.description,
                address=branch.address,
                phone=branch.phone,
                email=branch.email,
                business_hours=branch.business_hours or {},
                facilities=branch.facilities or [],
                capacity=branch.capacity or {},
                main_image=branch.main_image,
                is_active=branch.is_active,
                latitude=branch.latitude,
                longitude=branch.longitude
            )
            for branch in branches
        ]
    }


@router.get(
    "/nearby",
    response_model=List[BranchResponse],
    summary="주변 지점 검색",
    description="""
    현재 위치 기준으로 반경 내 지점을 검색합니다.

    ## 기능
    - Haversine 공식 사용 거리 계산
    - 거리순 정렬
    - 반경 설정 가능 (기본 5km)

    ## 권한
    - 인증 불필요 (공개 API)
    """
)
async def search_nearby_branches(
    latitude: float = Query(..., ge=-90, le=90, description="현재 위도"),
    longitude: float = Query(..., ge=-180, le=180, description="현재 경도"),
    radius: float = Query(5.0, gt=0, le=50, description="검색 반경 (km)"),
    limit: int = Query(10, ge=1, le=50, description="조회할 개수"),
    db: AsyncSession = Depends(get_db)
):
    """
    주변 지점 검색 엔드포인트

    Args:
        latitude: 현재 위도
        longitude: 현재 경도
        radius: 검색 반경 (km)
        limit: 조회할 개수
        db: 데이터베이스 세션

    Returns:
        List[BranchResponse]: 거리순으로 정렬된 지점 목록
    """
    service = BranchService(db)
    branches = await service.search_nearby_branches(
        latitude=latitude,
        longitude=longitude,
        radius_km=radius,
        limit=limit
    )

    return [
        BranchResponse(
            id=branch.id,
            name=branch.name,
            code=branch.code,
            description=branch.description,
            address=branch.address,
            phone=branch.phone,
            email=branch.email,
            business_hours=branch.business_hours or {},
            facilities=branch.facilities or [],
            capacity=branch.capacity or {},
            main_image=branch.main_image,
            is_active=branch.is_active,
            latitude=branch.latitude,
            longitude=branch.longitude
        )
        for branch in branches
    ]


@router.get(
    "/{branch_id}",
    response_model=BranchResponse,
    summary="지점 상세 조회",
    description="""
    특정 지점의 상세 정보를 조회합니다.

    ## 권한
    - 인증 불필요 (공개 API)
    """
)
async def get_branch(
    branch_id: UUID,
    db: AsyncSession = Depends(get_db)
):
    """
    지점 상세 조회 엔드포인트

    Args:
        branch_id: 조회할 지점 ID
        db: 데이터베이스 세션

    Returns:
        BranchResponse: 지점 상세 정보

    Raises:
        HTTPException 404: 지점을 찾을 수 없음
    """
    service = BranchService(db)
    branch = await service.get_branch(branch_id)

    if not branch:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="지점을 찾을 수 없습니다"
        )

    return BranchResponse(
        id=branch.id,
        name=branch.name,
        code=branch.code,
        description=branch.description,
        address=branch.address,
        phone=branch.phone,
        email=branch.email,
        business_hours=branch.business_hours or {},
        facilities=branch.facilities or [],
        capacity=branch.capacity or {},
        main_image=branch.main_image,
        is_active=branch.is_active,
        latitude=branch.latitude,
        longitude=branch.longitude
    )


@router.get(
    "/{branch_id}/staff",
    response_model=List[StaffResponse],
    summary="지점별 직원 목록 조회",
    description="""
    특정 지점에 소속된 직원 목록을 조회합니다.

    ## 기능
    - 활성 직원만 조회 가능 (기본)
    - 직급순, 이름순 정렬

    ## 권한
    - 인증 불필요 (공개 API)
    """
)
async def get_branch_staff(
    branch_id: UUID,
    is_active: bool = Query(True, description="활성 상태 필터"),
    db: AsyncSession = Depends(get_db)
):
    """
    지점별 직원 목록 조회 엔드포인트

    Args:
        branch_id: 지점 ID
        is_active: 활성 상태 필터
        db: 데이터베이스 세션

    Returns:
        List[StaffResponse]: 직원 목록

    Raises:
        HTTPException 404: 지점을 찾을 수 없음
    """
    service = BranchService(db)
    staff_list = await service.get_branch_staff(
        branch_id=branch_id,
        is_active=is_active
    )

    return [
        StaffResponse(
            id=staff.id,
            name=staff.name,
            nickname=staff.nickname,
            position=staff.position,
            specialties=staff.specialties or [],
            experience_years=staff.experience_years,
            profile_image=staff.profile_image,
            introduction=staff.introduction,
            is_active=staff.is_active
        )
        for staff in staff_list
    ]


@router.get(
    "/{branch_id}/business-hours",
    response_model=dict,
    summary="지점 영업시간 조회",
    description="""
    특정 지점의 영업시간을 조회합니다.

    ## 기능
    - 전체 영업시간 조회
    - 특정 요일 영업시간 조회 (day 파라미터 사용)

    ## 권한
    - 인증 불필요 (공개 API)
    """
)
async def get_branch_business_hours(
    branch_id: UUID,
    day: Optional[str] = Query(
        None,
        description="요일 (monday, tuesday, wednesday, thursday, friday, saturday, sunday)",
        regex="^(monday|tuesday|wednesday|thursday|friday|saturday|sunday)$"
    ),
    db: AsyncSession = Depends(get_db)
):
    """
    지점 영업시간 조회 엔드포인트

    Args:
        branch_id: 지점 ID
        day: 조회할 요일 (선택)
        db: 데이터베이스 세션

    Returns:
        dict: 영업시간 정보

    Raises:
        HTTPException 404: 지점을 찾을 수 없음

    Example Response:
        {
            "branch_id": "550e8400-...",
            "branch_name": "강남점",
            "business_hours": {
                "monday": {"open": "10:00", "close": "21:00"},
                "tuesday": {"open": "10:00", "close": "21:00"},
                ...
            }
        }
    """
    service = BranchService(db)
    return await service.get_branch_business_hours(
        branch_id=branch_id,
        day_of_week=day
    )
