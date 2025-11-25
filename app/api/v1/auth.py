"""
Authentication API Router

사용자 인증 관련 API 엔드포인트.

Endpoints:
    - POST /register: 회원가입
    - POST /login: 로그인
    - POST /refresh: 토큰 갱신
    - POST /logout: 로그아웃
    - GET /me: 내 정보 조회
    - POST /change-password: 비밀번호 변경
"""
from fastapi import APIRouter, Depends, HTTPException, status
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.database import get_db
from app.core.deps import get_current_active_user
from app.models.user import User
from app.schemas.auth import (
    UserRegisterRequest,
    UserLoginRequest,
    TokenResponse,
    RefreshTokenRequest,
    UserResponse,
    PasswordChangeRequest,
    MessageResponse
)
from app.services.auth import AuthService

# 라우터 생성
router = APIRouter()


@router.post(
    "/register",
    response_model=TokenResponse,
    status_code=status.HTTP_201_CREATED,
    summary="회원가입",
    description="""
    새로운 사용자 계정을 생성합니다.

    **검증 사항:**
    - 이메일 중복 검사
    - 전화번호 중복 검사 (제공된 경우)
    - 비밀번호 강도 검증 (최소 8자, 영문/숫자/특수문자 포함)
    - 비밀번호 확인 일치 검증

    **처리 흐름:**
    1. 입력 데이터 검증
    2. 이메일/전화번호 중복 확인
    3. 비밀번호 해싱 (bcrypt)
    4. 사용자 생성
    5. JWT 토큰 발급
    """,
    response_description="발급된 액세스 토큰과 리프레시 토큰",
    responses={
        201: {
            "description": "회원가입 성공",
            "content": {
                "application/json": {
                    "example": {
                        "access_token": "eyJhbGciOiJIUzI1NiIsInR5cCI6IkpXVCJ9...",
                        "refresh_token": "eyJhbGciOiJIUzI1NiIsInR5cCI6IkpXVCJ9...",
                        "token_type": "bearer",
                        "expires_in": 1800
                    }
                }
            }
        },
        400: {"description": "이메일 또는 전화번호가 이미 등록됨"},
        422: {"description": "유효성 검증 실패"}
    },
    tags=["auth"]
)
async def register(
    register_data: UserRegisterRequest,
    db: AsyncSession = Depends(get_db)
) -> TokenResponse:
    """
    회원가입 엔드포인트

    Args:
        register_data: 회원가입 요청 데이터
        db: 데이터베이스 세션

    Returns:
        TokenResponse: 액세스 토큰과 리프레시 토큰

    Raises:
        HTTPException: 400 - 이메일 또는 전화번호 중복
    """
    # 인증 서비스 인스턴스 생성
    auth_service = AuthService(db)

    # 회원가입 처리
    user, tokens = await auth_service.register(register_data)

    return tokens


@router.post(
    "/login",
    response_model=TokenResponse,
    summary="로그인",
    description="""
    이메일과 비밀번호를 사용하여 로그인합니다.

    **처리 흐름:**
    1. 이메일로 사용자 조회
    2. 비밀번호 검증 (bcrypt)
    3. 계정 상태 확인 (활성화, 삭제 여부)
    4. 마지막 로그인 시간 업데이트
    5. JWT 토큰 발급

    **보안:**
    - 비밀번호는 bcrypt로 해시되어 저장됨
    - 로그인 실패 시 구체적인 실패 이유를 노출하지 않음 (보안)
    - 계정 잠금 기능 (추후 구현 예정)
    """,
    response_description="발급된 액세스 토큰과 리프레시 토큰",
    responses={
        200: {
            "description": "로그인 성공",
            "content": {
                "application/json": {
                    "example": {
                        "access_token": "eyJhbGciOiJIUzI1NiIsInR5cCI6IkpXVCJ9...",
                        "refresh_token": "eyJhbGciOiJIUzI1NiIsInR5cCI6IkpXVCJ9...",
                        "token_type": "bearer",
                        "expires_in": 1800
                    }
                }
            }
        },
        400: {"description": "계정이 비활성화되었거나 삭제됨"},
        401: {"description": "이메일 또는 비밀번호가 올바르지 않음"}
    },
    tags=["auth"]
)
async def login(
    login_data: UserLoginRequest,
    db: AsyncSession = Depends(get_db)
) -> TokenResponse:
    """
    로그인 엔드포인트

    Args:
        login_data: 로그인 요청 데이터 (이메일, 비밀번호)
        db: 데이터베이스 세션

    Returns:
        TokenResponse: 액세스 토큰과 리프레시 토큰

    Raises:
        HTTPException: 401 - 인증 실패, 400 - 계정 비활성화
    """
    # 인증 서비스 인스턴스 생성
    auth_service = AuthService(db)

    # 로그인 처리
    user, tokens = await auth_service.login(login_data)

    return tokens


@router.post(
    "/refresh",
    response_model=TokenResponse,
    summary="토큰 갱신",
    description="""
    리프레시 토큰을 사용하여 새로운 액세스 토큰을 발급받습니다.

    **사용 시나리오:**
    - 액세스 토큰이 만료되었을 때
    - 액세스 토큰의 만료 전에 미리 갱신 (권장)

    **처리 흐름:**
    1. 리프레시 토큰 검증
    2. 사용자 존재 및 상태 확인
    3. 새로운 액세스 토큰과 리프레시 토큰 발급

    **보안:**
    - 리프레시 토큰도 함께 갱신됨 (Refresh Token Rotation)
    - 한 번 사용된 리프레시 토큰은 재사용 불가 (추후 구현)
    """,
    response_description="새로 발급된 액세스 토큰과 리프레시 토큰",
    responses={
        200: {
            "description": "토큰 갱신 성공"
        },
        401: {"description": "리프레시 토큰이 유효하지 않음"}
    },
    tags=["auth"]
)
async def refresh_token(
    refresh_data: RefreshTokenRequest,
    db: AsyncSession = Depends(get_db)
) -> TokenResponse:
    """
    토큰 갱신 엔드포인트

    Args:
        refresh_data: 리프레시 토큰
        db: 데이터베이스 세션

    Returns:
        TokenResponse: 새로운 액세스 토큰과 리프레시 토큰

    Raises:
        HTTPException: 401 - 리프레시 토큰 유효하지 않음
    """
    # 인증 서비스 인스턴스 생성
    auth_service = AuthService(db)

    # 토큰 갱신 처리
    tokens = await auth_service.refresh_access_token(refresh_data)

    return tokens


@router.post(
    "/logout",
    response_model=MessageResponse,
    summary="로그아웃",
    description="""
    현재 세션을 종료합니다.

    **처리 내용:**
    - 클라이언트는 로컬 저장소에서 토큰을 삭제해야 합니다
    - 서버 측에서는 토큰을 블랙리스트에 추가 (추후 Redis 구현)

    **참고:**
    - 현재는 클라이언트 측 토큰 삭제에 의존
    - Redis 블랙리스트 기능 추가 예정
    """,
    response_description="로그아웃 성공 메시지",
    responses={
        200: {"description": "로그아웃 성공"}
    },
    tags=["auth"]
)
async def logout(
    current_user: User = Depends(get_current_active_user)
) -> MessageResponse:
    """
    로그아웃 엔드포인트

    Args:
        current_user: 현재 인증된 사용자

    Returns:
        MessageResponse: 성공 메시지

    Note:
        클라이언트는 로컬 저장소에서 토큰을 삭제해야 합니다.
    """
    # TODO: Redis 블랙리스트에 토큰 추가
    # await redis.sadd(f"blacklist:{token}", current_user.id)

    return MessageResponse(
        message="Successfully logged out"
    )


@router.get(
    "/me",
    response_model=UserResponse,
    summary="내 정보 조회",
    description="""
    현재 로그인한 사용자의 정보를 조회합니다.

    **필요 권한:**
    - 유효한 액세스 토큰 (Authorization: Bearer {token})

    **반환 정보:**
    - 기본 정보: 이메일, 이름, 닉네임, 전화번호
    - 프로필: 프로필 이미지
    - 계정 정보: 역할, 회원 등급, 계정 상태
    - 타임스탬프: 가입일, 마지막 로그인 일시
    """,
    response_description="사용자 정보",
    responses={
        200: {
            "description": "조회 성공",
            "content": {
                "application/json": {
                    "example": {
                        "id": "550e8400-e29b-41d4-a716-446655440000",
                        "email": "user@example.com",
                        "name": "홍길동",
                        "nickname": "길동이",
                        "role": "user",
                        "membership_level": "basic",
                        "is_active": True,
                        "is_verified": True
                    }
                }
            }
        },
        401: {"description": "인증되지 않은 사용자"}
    },
    tags=["auth"]
)
async def get_current_user_info(
    current_user: User = Depends(get_current_active_user)
) -> UserResponse:
    """
    현재 사용자 정보 조회 엔드포인트

    Args:
        current_user: 현재 인증된 사용자 (자동 주입)

    Returns:
        UserResponse: 사용자 정보
    """
    return UserResponse.from_orm(current_user)


@router.post(
    "/change-password",
    response_model=MessageResponse,
    summary="비밀번호 변경",
    description="""
    현재 비밀번호를 확인하고 새 비밀번호로 변경합니다.

    **필요 권한:**
    - 유효한 액세스 토큰
    - 현재 비밀번호 확인

    **검증 사항:**
    - 현재 비밀번호 일치 여부
    - 새 비밀번호 강도 검증
    - 새 비밀번호 확인 일치 여부

    **보안:**
    - 비밀번호 변경 후 기존 세션 유지 (로그아웃 불필요)
    - 비밀번호 변경 알림 이메일 발송 (추후 구현)
    """,
    response_description="비밀번호 변경 성공 메시지",
    responses={
        200: {"description": "비밀번호 변경 성공"},
        400: {"description": "현재 비밀번호가 올바르지 않음"},
        401: {"description": "인증되지 않은 사용자"}
    },
    tags=["auth"]
)
async def change_password(
    password_data: PasswordChangeRequest,
    current_user: User = Depends(get_current_active_user),
    db: AsyncSession = Depends(get_db)
) -> MessageResponse:
    """
    비밀번호 변경 엔드포인트

    Args:
        password_data: 비밀번호 변경 요청 데이터
        current_user: 현재 인증된 사용자
        db: 데이터베이스 세션

    Returns:
        MessageResponse: 성공 메시지

    Raises:
        HTTPException: 400 - 현재 비밀번호가 올바르지 않음
    """
    # 인증 서비스 인스턴스 생성
    auth_service = AuthService(db)

    # 비밀번호 변경 처리
    await auth_service.change_password(
        current_user,
        password_data.current_password,
        password_data.new_password
    )

    # TODO: 비밀번호 변경 알림 이메일 발송

    return MessageResponse(
        message="Password successfully changed"
    )
