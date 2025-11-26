"""
Staff API Router

직원 관련 REST API 엔드포인트를 제공합니다.

Features:
    - 직원 목록 조회 (GET /staff)
    - 직원 상세 조회 (GET /staff/{id})
    - 전문 분야별 검색 (GET /staff/search/specialty)
    - 평점 높은 직원 (GET /staff/top-rated)
    - 직원 스케줄 조회 (GET /staff/{id}/schedule)
"""
from typing import List, Optional
from uuid import UUID
from datetime import datetime
from fastapi import APIRouter, Depends, HTTPException, status, Query
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.database import get_db
from app.core.deps import get_current_user
from app.models.user import User
from app.services.staff import StaffService
from app.schemas.booking import StaffResponse, BranchResponse
from app.schemas.staff import (
    StaffCreate,
    StaffUpdate,
    StaffScheduleUpdate,
    StaffResponse as StaffFullResponse,
    StaffListResponse
)

router = APIRouter()


@router.get(
    "",
    response_model=dict,
    summary="직원 목록 조회",
    description="""
    직원 목록을 조회합니다.

    ## 기능
    - 페이지네이션 지원 (page, size)
    - 지점별 필터링 (branch_id)
    - 활성 상태 필터링 (is_active)
    - 전문 분야 필터링 (specialty)
    - 검색 기능 (이름, 닉네임)

    ## 정렬
    - 직급 내림차순 → 경력 내림차순 → 이름순

    ## 권한
    - 인증 불필요 (공개 API)
    """
)
async def get_staff_list(
    page: int = Query(1, ge=1, description="페이지 번호"),
    size: int = Query(10, ge=1, le=100, description="페이지 크기"),
    branch_id: Optional[UUID] = Query(None, description="지점 ID 필터"),
    is_active: Optional[bool] = Query(True, description="활성 상태 필터"),
    specialty: Optional[str] = Query(None, description="전문 분야 (예: 젤네일, 아트)"),
    search: Optional[str] = Query(None, description="검색어 (이름, 닉네임)"),
    db: AsyncSession = Depends(get_db)
):
    """
    직원 목록 조회 엔드포인트

    Args:
        page: 페이지 번호 (1부터 시작)
        size: 페이지 크기 (1-100)
        branch_id: 지점 ID 필터
        is_active: 활성 상태 필터
        specialty: 전문 분야 필터
        search: 검색어
        db: 데이터베이스 세션

    Returns:
        dict: 페이지네이션된 직원 목록

    Example Response:
        {
            "total": 30,
            "page": 1,
            "size": 10,
            "items": [...]
        }
    """
    service = StaffService(db)
    skip = (page - 1) * size
    staff_list, total = await service.get_staff_list(
        skip=skip,
        limit=size,
        branch_id=branch_id,
        is_active=is_active,
        specialty=specialty,
        search=search
    )

    return {
        "total": total,
        "page": page,
        "size": size,
        "items": [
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
    }


@router.get(
    "/search/specialty",
    response_model=List[StaffResponse],
    summary="전문 분야별 직원 검색",
    description="""
    특정 전문 분야를 가진 직원을 검색합니다.

    ## 기능
    - 전문 분야 기반 검색
    - 지점별 필터링 가능
    - 경력순 정렬

    ## 권한
    - 인증 불필요 (공개 API)
    """
)
async def search_by_specialty(
    specialty: str = Query(..., description="전문 분야 (예: 젤네일, 아트, 페디큐어)"),
    branch_id: Optional[UUID] = Query(None, description="지점 ID 필터"),
    limit: int = Query(10, ge=1, le=50, description="조회할 개수"),
    db: AsyncSession = Depends(get_db)
):
    """
    전문 분야별 직원 검색 엔드포인트

    Args:
        specialty: 전문 분야
        branch_id: 지점 ID 필터
        limit: 조회할 개수
        db: 데이터베이스 세션

    Returns:
        List[StaffResponse]: 직원 목록
    """
    service = StaffService(db)
    staff_list = await service.search_by_specialty(
        specialty=specialty,
        branch_id=branch_id,
        limit=limit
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
    "/top-rated",
    response_model=List[StaffResponse],
    summary="평점 높은 직원 조회",
    description="""
    평점이 높은 직원을 조회합니다.

    ## 기능
    - 평점 기반 정렬 (현재는 경력순, 추후 리뷰 시스템 연동 예정)
    - 지점별 필터링 가능

    ## 권한
    - 인증 불필요 (공개 API)
    """
)
async def get_top_rated_staff(
    branch_id: Optional[UUID] = Query(None, description="지점 ID 필터"),
    limit: int = Query(10, ge=1, le=50, description="조회할 개수"),
    db: AsyncSession = Depends(get_db)
):
    """
    평점 높은 직원 조회 엔드포인트

    Args:
        branch_id: 지점 ID 필터
        limit: 조회할 개수
        db: 데이터베이스 세션

    Returns:
        List[StaffResponse]: 직원 목록

    Note:
        현재는 경력과 직급 기준으로 정렬
        추후 리뷰 평점 기반으로 변경 예정
    """
    service = StaffService(db)
    staff_list = await service.get_top_rated_staff(
        branch_id=branch_id,
        limit=limit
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
    "/{staff_id}",
    response_model=dict,
    summary="직원 상세 조회",
    description="""
    특정 직원의 상세 정보를 조회합니다.

    ## 반환 정보
    - 직원 기본 정보
    - 소속 지점 정보

    ## 권한
    - 인증 불필요 (공개 API)
    """
)
async def get_staff(
    staff_id: UUID,
    db: AsyncSession = Depends(get_db)
):
    """
    직원 상세 조회 엔드포인트

    Args:
        staff_id: 조회할 직원 ID
        db: 데이터베이스 세션

    Returns:
        dict: 직원 및 지점 정보

    Raises:
        HTTPException 404: 직원을 찾을 수 없음

    Example Response:
        {
            "staff": {...},
            "branch": {...}
        }
    """
    service = StaffService(db)
    data = await service.get_staff_with_branch(staff_id)

    staff = data["staff"]
    branch = data["branch"]

    return {
        "staff": StaffResponse(
            id=staff.id,
            name=staff.name,
            nickname=staff.nickname,
            position=staff.position,
            specialties=staff.specialties or [],
            experience_years=staff.experience_years,
            profile_image=staff.profile_image,
            introduction=staff.introduction,
            is_active=staff.is_active
        ),
        "branch": BranchResponse(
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
        ) if branch else None
    }


@router.get(
    "/{staff_id}/schedule",
    response_model=dict,
    summary="직원 스케줄 조회",
    description="""
    특정 직원의 근무 스케줄을 조회합니다.

    ## 기능
    - 전체 스케줄 조회 (date 미지정)
    - 특정 날짜 스케줄 조회 (date 지정)

    ## 권한
    - 인증 불필요 (공개 API)
    """
)
async def get_staff_schedule(
    staff_id: UUID,
    date: Optional[str] = Query(
        None,
        description="조회할 날짜 (YYYY-MM-DD)",
        regex="^\d{4}-\d{2}-\d{2}$"
    ),
    db: AsyncSession = Depends(get_db)
):
    """
    직원 스케줄 조회 엔드포인트

    Args:
        staff_id: 직원 ID
        date: 조회할 날짜 (선택)
        db: 데이터베이스 세션

    Returns:
        dict: 스케줄 정보

    Raises:
        HTTPException 404: 직원을 찾을 수 없음

    Example Response:
        {
            "staff_id": "660e8400-...",
            "staff_name": "김네일",
            "working_schedule": {
                "monday": {"start": "10:00", "end": "19:00"},
                "tuesday": {"start": "10:00", "end": "19:00"},
                ...
            }
        }
    """
    service = StaffService(db)

    # 날짜 문자열을 datetime으로 변환
    date_obj = None
    if date:
        try:
            date_obj = datetime.strptime(date, "%Y-%m-%d")
        except ValueError:
            raise HTTPException(
                status_code=status.HTTP_400_BAD_REQUEST,
                detail="잘못된 날짜 형식입니다 (YYYY-MM-DD)"
            )

    return await service.get_staff_schedule(
        staff_id=staff_id,
        date=date_obj
    )


@router.post(
    "",
    response_model=StaffFullResponse,
    status_code=status.HTTP_201_CREATED,
    summary="직원 등록",
    description="""
    새로운 직원을 등록합니다.

    ## 작동 방식
    1. 관리자 권한 확인
    2. 지점 존재 여부 확인
    3. 직원 생성

    ## 필수 정보
    - 소속 지점 ID
    - 이름, 연락처
    - 직급, 경력

    ## 권한
    - 지점 관리자 (branch_manager)
    - 마스터 관리자 (master)
    """
)
async def create_staff(
    staff_data: StaffCreate,
    current_user: User = Depends(get_current_user),
    db: AsyncSession = Depends(get_db)
):
    """
    직원 등록 엔드포인트

    Args:
        staff_data: 직원 생성 데이터
        current_user: 현재 로그인한 관리자
        db: 데이터베이스 세션

    Returns:
        StaffFullResponse: 생성된 직원 정보

    Raises:
        HTTPException 403: 관리자 권한 없음
        HTTPException 404: 지점을 찾을 수 없음
    """
    service = StaffService(db)
    staff = await service.create_staff(
        admin_user_id=current_user.id,
        staff_data=staff_data.model_dump()
    )

    return StaffFullResponse(
        id=staff.id,
        branch_id=staff.branch_id,
        branch_name=None,  # 필요시 조회
        name=staff.name,
        nickname=staff.nickname,
        phone=staff.phone,
        email=staff.email,
        position=staff.position,
        experience_years=staff.experience_years,
        specialties=staff.specialties or [],
        bio=staff.bio,
        profile_image=staff.profile_image,
        rating=staff.rating,
        working_schedule=staff.working_schedule or {},
        is_active=staff.is_active,
        created_at=staff.created_at,
        updated_at=staff.updated_at
    )


@router.patch(
    "/{staff_id}",
    response_model=StaffFullResponse,
    summary="직원 정보 수정",
    description="""
    직원 정보를 수정합니다.

    ## 수정 가능 항목
    - 이름, 닉네임, 연락처, 이메일
    - 직급, 경력
    - 전문 분야, 소개
    - 프로필 이미지
    - 활성 상태

    ## 주의사항
    - 스케줄 수정은 별도 엔드포인트 사용 (PATCH /{id}/schedule)

    ## 권한
    - 지점 관리자 (branch_manager)
    - 마스터 관리자 (master)
    """
)
async def update_staff(
    staff_id: UUID,
    update_data: StaffUpdate,
    current_user: User = Depends(get_current_user),
    db: AsyncSession = Depends(get_db)
):
    """
    직원 정보 수정 엔드포인트

    Args:
        staff_id: 직원 ID
        update_data: 수정할 데이터
        current_user: 현재 로그인한 관리자
        db: 데이터베이스 세션

    Returns:
        StaffFullResponse: 수정된 직원 정보

    Raises:
        HTTPException 403: 관리자 권한 없음
        HTTPException 404: 직원을 찾을 수 없음
    """
    service = StaffService(db)
    staff = await service.update_staff(
        staff_id=staff_id,
        admin_user_id=current_user.id,
        update_data=update_data.model_dump(exclude_unset=True)
    )

    if not staff:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="직원을 찾을 수 없습니다"
        )

    return StaffFullResponse(
        id=staff.id,
        branch_id=staff.branch_id,
        branch_name=None,
        name=staff.name,
        nickname=staff.nickname,
        phone=staff.phone,
        email=staff.email,
        position=staff.position,
        experience_years=staff.experience_years,
        specialties=staff.specialties or [],
        bio=staff.bio,
        profile_image=staff.profile_image,
        rating=staff.rating,
        working_schedule=staff.working_schedule or {},
        is_active=staff.is_active,
        created_at=staff.created_at,
        updated_at=staff.updated_at
    )


@router.delete(
    "/{staff_id}",
    response_model=StaffFullResponse,
    summary="직원 삭제",
    description="""
    직원을 삭제합니다.

    ## 작동 방식
    - 소프트 삭제 (is_deleted = True, is_active = False)
    - 실제 데이터는 유지됨
    - 목록 조회에서 제외됨

    ## 권한
    - 지점 관리자 (branch_manager)
    - 마스터 관리자 (master)
    """
)
async def delete_staff(
    staff_id: UUID,
    current_user: User = Depends(get_current_user),
    db: AsyncSession = Depends(get_db)
):
    """
    직원 삭제 엔드포인트

    Args:
        staff_id: 직원 ID
        current_user: 현재 로그인한 관리자
        db: 데이터베이스 세션

    Returns:
        StaffFullResponse: 삭제된 직원 정보

    Raises:
        HTTPException 403: 관리자 권한 없음
        HTTPException 404: 직원을 찾을 수 없음
    """
    service = StaffService(db)
    staff = await service.delete_staff(
        staff_id=staff_id,
        admin_user_id=current_user.id
    )

    return StaffFullResponse(
        id=staff.id,
        branch_id=staff.branch_id,
        branch_name=None,
        name=staff.name,
        nickname=staff.nickname,
        phone=staff.phone,
        email=staff.email,
        position=staff.position,
        experience_years=staff.experience_years,
        specialties=staff.specialties or [],
        bio=staff.bio,
        profile_image=staff.profile_image,
        rating=staff.rating,
        working_schedule=staff.working_schedule or {},
        is_active=staff.is_active,
        created_at=staff.created_at,
        updated_at=staff.updated_at
    )


@router.patch(
    "/{staff_id}/schedule",
    response_model=StaffFullResponse,
    summary="직원 스케줄 수정",
    description="""
    직원의 근무 스케줄을 수정합니다.

    ## 스케줄 형식
    - 요일별 근무 시간 설정
    - is_working: 근무 여부
    - start/end: 근무 시작/종료 시간 (HH:MM)

    ## 예시
    ```json
    {
        "working_schedule": {
            "monday": {"start": "10:00", "end": "19:00", "is_working": true},
            "tuesday": {"start": "10:00", "end": "19:00", "is_working": true},
            "wednesday": {"is_working": false}
        }
    }
    ```

    ## 권한
    - 지점 관리자 (branch_manager)
    - 마스터 관리자 (master)
    """
)
async def update_staff_schedule(
    staff_id: UUID,
    schedule_data: StaffScheduleUpdate,
    current_user: User = Depends(get_current_user),
    db: AsyncSession = Depends(get_db)
):
    """
    직원 스케줄 수정 엔드포인트

    Args:
        staff_id: 직원 ID
        schedule_data: 스케줄 데이터
        current_user: 현재 로그인한 관리자
        db: 데이터베이스 세션

    Returns:
        StaffFullResponse: 수정된 직원 정보

    Raises:
        HTTPException 403: 관리자 권한 없음
        HTTPException 404: 직원을 찾을 수 없음
    """
    service = StaffService(db)
    staff = await service.update_staff_schedule(
        staff_id=staff_id,
        admin_user_id=current_user.id,
        schedule_data=schedule_data.working_schedule
    )

    return StaffFullResponse(
        id=staff.id,
        branch_id=staff.branch_id,
        branch_name=None,
        name=staff.name,
        nickname=staff.nickname,
        phone=staff.phone,
        email=staff.email,
        position=staff.position,
        experience_years=staff.experience_years,
        specialties=staff.specialties or [],
        bio=staff.bio,
        profile_image=staff.profile_image,
        rating=staff.rating,
        working_schedule=staff.working_schedule or {},
        is_active=staff.is_active,
        created_at=staff.created_at,
        updated_at=staff.updated_at
    )
