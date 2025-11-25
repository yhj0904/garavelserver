"""
Dependency Injection Module

FastAPI 의존성 주입을 위한 모듈.
인증, 권한, 데이터베이스 세션 등의 공통 의존성을 제공합니다.

Dependencies:
    - get_current_user: 현재 인증된 사용자
    - get_current_active_user: 활성화된 사용자
    - require_role: 특정 역할 권한 체크
    - require_admin: 관리자 권한 체크

Usage:
    @app.get("/api/v1/profile")
    async def get_profile(
        current_user: User = Depends(get_current_active_user)
    ):
        return current_user
"""
from typing import Optional
from fastapi import Depends, HTTPException, status
from fastapi.security import OAuth2PasswordBearer
from jose import JWTError
from sqlalchemy.ext.asyncio import AsyncSession
from sqlalchemy import select

from app.core.database import get_db
from app.core.security import decode_token
from app.models.user import User, UserRole

# OAuth2 스키마 정의
# tokenUrl은 토큰을 발급받을 엔드포인트 경로
oauth2_scheme = OAuth2PasswordBearer(
    tokenUrl="/api/v1/auth/login",
    scheme_name="JWT"
)


async def get_current_user(
    token: str = Depends(oauth2_scheme),
    db: AsyncSession = Depends(get_db)
) -> User:
    """
    현재 인증된 사용자 조회

    JWT 토큰을 검증하고 해당하는 사용자를 데이터베이스에서 조회합니다.

    Args:
        token: JWT 액세스 토큰 (Authorization 헤더에서 자동 추출)
        db: 데이터베이스 세션

    Returns:
        User: 인증된 사용자 객체

    Raises:
        HTTPException: 401 - 토큰이 유효하지 않거나 사용자를 찾을 수 없음

    Example:
        @app.get("/me")
        async def read_users_me(
            current_user: User = Depends(get_current_user)
        ):
            return current_user
    """
    # 인증 실패 예외 정의
    credentials_exception = HTTPException(
        status_code=status.HTTP_401_UNAUTHORIZED,
        detail="Could not validate credentials",
        headers={"WWW-Authenticate": "Bearer"},
    )

    try:
        # JWT 토큰 디코딩
        payload = decode_token(token)
        user_id: str = payload.get("sub")
        token_type: str = payload.get("type")

        # 토큰 타입 검증 (access 토큰만 허용)
        if token_type != "access":
            raise credentials_exception

        # 사용자 ID 확인
        if user_id is None:
            raise credentials_exception

    except JWTError:
        raise credentials_exception

    # 데이터베이스에서 사용자 조회
    result = await db.execute(
        select(User).where(User.id == user_id)
    )
    user = result.scalar_one_or_none()

    # 사용자가 존재하지 않으면 에러
    if user is None:
        raise credentials_exception

    return user


async def get_current_active_user(
    current_user: User = Depends(get_current_user)
) -> User:
    """
    현재 활성화된 사용자 조회

    인증된 사용자 중에서 계정이 활성화되어 있고 삭제되지 않은 사용자만 허용합니다.

    Args:
        current_user: 현재 인증된 사용자

    Returns:
        User: 활성화된 사용자 객체

    Raises:
        HTTPException: 400 - 계정이 비활성화되었거나 삭제됨

    Example:
        @app.post("/bookings")
        async def create_booking(
            user: User = Depends(get_current_active_user)
        ):
            # 활성 사용자만 예약 가능
            pass
    """
    # 계정 삭제 여부 확인
    if current_user.is_deleted:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="User account has been deleted"
        )

    # 계정 활성화 여부 확인
    if not current_user.is_active:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="Inactive user account"
        )

    return current_user


def require_role(required_role: UserRole):
    """
    특정 역할 권한 체크 의존성 생성자

    지정된 역할 이상의 권한을 가진 사용자만 허용합니다.
    권한 레벨: USER < BRANCH_ADMIN < MASTER_ADMIN

    Args:
        required_role: 필요한 최소 역할

    Returns:
        Callable: 권한 체크 의존성 함수

    Example:
        @app.delete("/branches/{id}")
        async def delete_branch(
            branch_id: UUID,
            user: User = Depends(require_role(UserRole.MASTER_ADMIN))
        ):
            # 마스터 관리자만 지점 삭제 가능
            pass
    """
    async def role_checker(
        current_user: User = Depends(get_current_active_user)
    ) -> User:
        """역할 권한 체크"""
        # 역할 레벨 정의
        role_hierarchy = {
            UserRole.USER: 0,
            UserRole.BRANCH_ADMIN: 1,
            UserRole.MASTER_ADMIN: 2
        }

        # 현재 사용자의 권한 레벨
        user_level = role_hierarchy.get(current_user.role, -1)
        required_level = role_hierarchy.get(required_role, 999)

        # 권한 부족 시 에러
        if user_level < required_level:
            raise HTTPException(
                status_code=status.HTTP_403_FORBIDDEN,
                detail=f"Insufficient permissions. Required role: {required_role.value}"
            )

        return current_user

    return role_checker


# 자주 사용되는 권한 체크 의존성 미리 정의
require_branch_admin = require_role(UserRole.BRANCH_ADMIN)
require_master_admin = require_role(UserRole.MASTER_ADMIN)


async def get_optional_user(
    token: Optional[str] = Depends(oauth2_scheme),
    db: AsyncSession = Depends(get_db)
) -> Optional[User]:
    """
    선택적 사용자 인증

    토큰이 있으면 사용자를 조회하고, 없거나 유효하지 않으면 None을 반환합니다.
    인증이 선택적인 엔드포인트에서 사용합니다.

    Args:
        token: JWT 액세스 토큰 (선택적)
        db: 데이터베이스 세션

    Returns:
        Optional[User]: 인증된 사용자 또는 None

    Example:
        @app.get("/branches")
        async def list_branches(
            user: Optional[User] = Depends(get_optional_user)
        ):
            # 로그인한 사용자는 즐겨찾기 정보 포함
            # 비로그인 사용자는 기본 정보만 반환
            pass
    """
    if not token:
        return None

    try:
        # JWT 토큰 디코딩
        payload = decode_token(token)
        user_id: str = payload.get("sub")

        if user_id is None:
            return None

        # 데이터베이스에서 사용자 조회
        result = await db.execute(
            select(User).where(User.id == user_id)
        )
        user = result.scalar_one_or_none()

        return user

    except JWTError:
        return None
