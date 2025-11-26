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
from app.core.deps import get_current_user
from app.models.user import User
from app.services.branch import BranchService
from app.schemas.booking import BranchResponse as BookingBranchResponse, StaffResponse
from app.schemas.branch import (
    BranchCreate,
    BranchUpdate,
    BranchBusinessHoursUpdate,
    BranchResponse,
    BranchListResponse
)

router = APIRouter()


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


@router.post(
    "",
    response_model=BranchResponse,
    status_code=status.HTTP_201_CREATED,
    summary="지점 생성",
    description="""
    새로운 지점을 생성합니다.

    ## 기능
    - 지점 코드 중복 검사
    - 위치 정보 (위도/경도) 저장
    - 영업시간 설정
    - 시설 정보 등록

    ## 권한
    - 마스터 관리자만 가능 (master)
    """
)
async def create_branch(
    branch_data: BranchCreate,
    current_user: User = Depends(get_current_user),
    db: AsyncSession = Depends(get_db)
):
    """
    지점 생성 엔드포인트

    Args:
        branch_data: 지점 생성 데이터
        current_user: 현재 인증된 사용자
        db: 데이터베이스 세션

    Returns:
        BranchResponse: 생성된 지점 정보

    Raises:
        HTTPException 403: 마스터 관리자 권한 없음
        HTTPException 400: 지점 코드 중복
    """
    service = BranchService(db)
    branch = await service.create_branch(
        admin_user_id=current_user.id,
        branch_data=branch_data.model_dump()
    )

    return BranchResponse(
        id=branch.id,
        code=branch.code,
        name=branch.name,
        description=branch.description,
        address=branch.address,
        phone=branch.phone,
        email=branch.email,
        latitude=branch.latitude,
        longitude=branch.longitude,
        business_hours=branch.business_hours or {},
        facilities=branch.facilities or [],
        capacity=branch.capacity or {},
        main_image=branch.main_image,
        images=branch.images or [],
        rating=branch.rating or 0.0,
        is_active=branch.is_active,
        created_at=branch.created_at,
        updated_at=branch.updated_at
    )


@router.patch(
    "/{branch_id}",
    response_model=BranchResponse,
    summary="지점 정보 수정",
    description="""
    지점 정보를 수정합니다.

    ## 기능
    - 기본 정보 수정 (이름, 주소, 연락처 등)
    - 위치 정보 수정
    - 시설 정보 수정
    - 활성 상태 변경

    ## 권한
    - 마스터 관리자 또는 해당 지점 관리자 (master, branch_manager)
    """
)
async def update_branch(
    branch_id: UUID,
    branch_data: BranchUpdate,
    current_user: User = Depends(get_current_user),
    db: AsyncSession = Depends(get_db)
):
    """
    지점 정보 수정 엔드포인트

    Args:
        branch_id: 지점 ID
        branch_data: 수정할 데이터
        current_user: 현재 인증된 사용자
        db: 데이터베이스 세션

    Returns:
        BranchResponse: 수정된 지점 정보

    Raises:
        HTTPException 403: 권한 없음
        HTTPException 404: 지점을 찾을 수 없음
    """
    service = BranchService(db)

    # 수정할 데이터만 dict로 변환
    update_data = branch_data.model_dump(exclude_unset=True)

    branch = await service.update_branch(
        branch_id=branch_id,
        admin_user_id=current_user.id,
        update_data=update_data
    )

    return BranchResponse(
        id=branch.id,
        code=branch.code,
        name=branch.name,
        description=branch.description,
        address=branch.address,
        phone=branch.phone,
        email=branch.email,
        latitude=branch.latitude,
        longitude=branch.longitude,
        business_hours=branch.business_hours or {},
        facilities=branch.facilities or [],
        capacity=branch.capacity or {},
        main_image=branch.main_image,
        images=branch.images or [],
        rating=branch.rating or 0.0,
        is_active=branch.is_active,
        created_at=branch.created_at,
        updated_at=branch.updated_at
    )


@router.delete(
    "/{branch_id}",
    response_model=dict,
    summary="지점 삭제",
    description="""
    지점을 삭제합니다 (소프트 삭제).

    ## 기능
    - 소프트 삭제 (is_deleted=True, is_active=False)
    - 물리적 삭제가 아닌 논리적 삭제
    - 삭제된 지점은 조회되지 않음

    ## 권한
    - 마스터 관리자만 가능 (master)
    """
)
async def delete_branch(
    branch_id: UUID,
    current_user: User = Depends(get_current_user),
    db: AsyncSession = Depends(get_db)
):
    """
    지점 삭제 엔드포인트

    Args:
        branch_id: 삭제할 지점 ID
        current_user: 현재 인증된 사용자
        db: 데이터베이스 세션

    Returns:
        dict: 삭제 성공 메시지

    Raises:
        HTTPException 403: 마스터 관리자 권한 없음
        HTTPException 404: 지점을 찾을 수 없음
    """
    service = BranchService(db)
    await service.delete_branch(
        branch_id=branch_id,
        admin_user_id=current_user.id
    )

    return {
        "message": "지점이 삭제되었습니다",
        "branch_id": str(branch_id)
    }


@router.patch(
    "/{branch_id}/business-hours",
    response_model=BranchResponse,
    summary="지점 영업시간 수정",
    description="""
    지점의 영업시간을 수정합니다.

    ## 기능
    - 요일별 영업시간 설정
    - 휴무일 설정 (is_open: false)
    - 전체 영업시간 일괄 변경

    ## 권한
    - 마스터 관리자 또는 해당 지점 관리자 (master, branch_manager)
    """
)
async def update_branch_business_hours(
    branch_id: UUID,
    hours_data: BranchBusinessHoursUpdate,
    current_user: User = Depends(get_current_user),
    db: AsyncSession = Depends(get_db)
):
    """
    지점 영업시간 수정 엔드포인트

    Args:
        branch_id: 지점 ID
        hours_data: 영업시간 데이터
        current_user: 현재 인증된 사용자
        db: 데이터베이스 세션

    Returns:
        BranchResponse: 수정된 지점 정보

    Raises:
        HTTPException 403: 권한 없음
        HTTPException 404: 지점을 찾을 수 없음

    Example Request:
        {
            "business_hours": {
                "monday": {"open": "10:00", "close": "20:00", "is_open": true},
                "tuesday": {"open": "10:00", "close": "20:00", "is_open": true},
                "wednesday": {"is_open": false}
            }
        }
    """
    service = BranchService(db)
    branch = await service.update_business_hours(
        branch_id=branch_id,
        admin_user_id=current_user.id,
        hours_data=hours_data.business_hours
    )

    return BranchResponse(
        id=branch.id,
        code=branch.code,
        name=branch.name,
        description=branch.description,
        address=branch.address,
        phone=branch.phone,
        email=branch.email,
        latitude=branch.latitude,
        longitude=branch.longitude,
        business_hours=branch.business_hours or {},
        facilities=branch.facilities or [],
        capacity=branch.capacity or {},
        main_image=branch.main_image,
        images=branch.images or [],
        rating=branch.rating or 0.0,
        is_active=branch.is_active,
        created_at=branch.created_at,
        updated_at=branch.updated_at
    )
