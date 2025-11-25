"""
Authentication Service

인증 관련 비즈니스 로직을 처리하는 서비스 클래스.

Features:
    - 회원가입 (이메일 중복 검사)
    - 로그인 (비밀번호 검증)
    - 토큰 발급 및 갱신
    - 비밀번호 변경

Usage:
    auth_service = AuthService(db, redis)
    user, tokens = await auth_service.register(register_data)
"""
from datetime import timedelta, datetime
from typing import Tuple, Optional
from sqlalchemy.ext.asyncio import AsyncSession
from sqlalchemy import select
from fastapi import HTTPException, status

from app.models.user import User, UserRole, MembershipLevel
from app.schemas.auth import (
    UserRegisterRequest,
    UserLoginRequest,
    TokenResponse,
    RefreshTokenRequest
)
from app.core.security import (
    get_password_hash,
    verify_password,
    create_access_token,
    create_refresh_token,
    verify_token
)
from app.core.config import settings


class AuthService:
    """
    인증 서비스 클래스

    회원가입, 로그인, 토큰 관리 등의 인증 관련 비즈니스 로직을 처리합니다.
    """

    def __init__(self, db: AsyncSession):
        """
        AuthService 초기화

        Args:
            db: 데이터베이스 세션
        """
        self.db = db

    async def register(
        self,
        register_data: UserRegisterRequest
    ) -> Tuple[User, TokenResponse]:
        """
        회원가입 처리

        이메일 중복 검사 후 새로운 사용자를 생성하고 토큰을 발급합니다.

        Args:
            register_data: 회원가입 요청 데이터

        Returns:
            Tuple[User, TokenResponse]: 생성된 사용자와 토큰

        Raises:
            HTTPException: 400 - 이메일이 이미 존재함

        Example:
            >>> user, tokens = await auth_service.register(register_data)
            >>> print(user.email)
            "user@example.com"
        """
        # 이메일 중복 검사
        existing_user = await self._get_user_by_email(register_data.email)
        if existing_user:
            raise HTTPException(
                status_code=status.HTTP_400_BAD_REQUEST,
                detail="Email already registered"
            )

        # 전화번호 중복 검사 (제공된 경우)
        if register_data.phone:
            existing_phone = await self._get_user_by_phone(register_data.phone)
            if existing_phone:
                raise HTTPException(
                    status_code=status.HTTP_400_BAD_REQUEST,
                    detail="Phone number already registered"
                )

        # 비밀번호 해싱
        hashed_password = get_password_hash(register_data.password)

        # 새 사용자 생성
        new_user = User(
            email=register_data.email,
            password_hash=hashed_password,
            name=register_data.name,
            nickname=register_data.nickname,
            phone=register_data.phone,
            role=UserRole.USER,  # 기본 역할: 일반 사용자
            membership_level=MembershipLevel.BASIC,  # 기본 등급
            is_active=True,
            is_verified=False,  # 이메일 인증 필요
        )

        # 데이터베이스에 저장
        self.db.add(new_user)
        await self.db.commit()
        await self.db.refresh(new_user)

        # 토큰 발급
        tokens = self._create_tokens(new_user.id)

        return new_user, tokens

    async def login(
        self,
        login_data: UserLoginRequest
    ) -> Tuple[User, TokenResponse]:
        """
        로그인 처리

        이메일과 비밀번호를 검증하고 토큰을 발급합니다.

        Args:
            login_data: 로그인 요청 데이터

        Returns:
            Tuple[User, TokenResponse]: 사용자와 토큰

        Raises:
            HTTPException: 401 - 이메일 또는 비밀번호가 올바르지 않음

        Example:
            >>> user, tokens = await auth_service.login(login_data)
            >>> print(tokens.access_token)
        """
        # 사용자 조회
        user = await self._get_user_by_email(login_data.email)

        # 사용자가 존재하지 않거나 비밀번호가 틀린 경우
        if not user or not user.password_hash:
            raise HTTPException(
                status_code=status.HTTP_401_UNAUTHORIZED,
                detail="Incorrect email or password"
            )

        # 비밀번호 검증
        if not verify_password(login_data.password, user.password_hash):
            raise HTTPException(
                status_code=status.HTTP_401_UNAUTHORIZED,
                detail="Incorrect email or password"
            )

        # 계정 상태 확인
        if user.is_deleted:
            raise HTTPException(
                status_code=status.HTTP_400_BAD_REQUEST,
                detail="User account has been deleted"
            )

        if not user.is_active:
            raise HTTPException(
                status_code=status.HTTP_400_BAD_REQUEST,
                detail="User account is inactive"
            )

        # 마지막 로그인 시간 업데이트
        user.last_login_at = datetime.utcnow()
        await self.db.commit()
        await self.db.refresh(user)

        # 토큰 발급
        tokens = self._create_tokens(user.id)

        return user, tokens

    async def refresh_access_token(
        self,
        refresh_data: RefreshTokenRequest
    ) -> TokenResponse:
        """
        액세스 토큰 갱신

        리프레시 토큰을 검증하고 새로운 액세스 토큰을 발급합니다.

        Args:
            refresh_data: 토큰 갱신 요청 데이터

        Returns:
            TokenResponse: 새로운 토큰

        Raises:
            HTTPException: 401 - 리프레시 토큰이 유효하지 않음

        Example:
            >>> new_tokens = await auth_service.refresh_access_token(refresh_data)
        """
        # 리프레시 토큰 검증
        user_id = verify_token(refresh_data.refresh_token, token_type="refresh")

        if not user_id:
            raise HTTPException(
                status_code=status.HTTP_401_UNAUTHORIZED,
                detail="Invalid refresh token"
            )

        # 사용자 존재 확인
        result = await self.db.execute(
            select(User).where(User.id == user_id)
        )
        user = result.scalar_one_or_none()

        if not user:
            raise HTTPException(
                status_code=status.HTTP_401_UNAUTHORIZED,
                detail="User not found"
            )

        # 계정 상태 확인
        if user.is_deleted or not user.is_active:
            raise HTTPException(
                status_code=status.HTTP_400_BAD_REQUEST,
                detail="User account is not active"
            )

        # 새 토큰 발급
        tokens = self._create_tokens(user.id)

        return tokens

    async def change_password(
        self,
        user: User,
        current_password: str,
        new_password: str
    ) -> None:
        """
        비밀번호 변경

        현재 비밀번호를 확인하고 새 비밀번호로 변경합니다.

        Args:
            user: 현재 사용자
            current_password: 현재 비밀번호
            new_password: 새 비밀번호

        Raises:
            HTTPException: 400 - 현재 비밀번호가 올바르지 않음

        Example:
            >>> await auth_service.change_password(user, "old", "new")
        """
        # 현재 비밀번호 확인
        if not user.password_hash or not verify_password(current_password, user.password_hash):
            raise HTTPException(
                status_code=status.HTTP_400_BAD_REQUEST,
                detail="Current password is incorrect"
            )

        # 새 비밀번호 해싱 및 저장
        user.password_hash = get_password_hash(new_password)
        await self.db.commit()

    def _create_tokens(self, user_id: str) -> TokenResponse:
        """
        액세스 토큰과 리프레시 토큰 생성

        Args:
            user_id: 사용자 ID

        Returns:
            TokenResponse: 생성된 토큰
        """
        # 액세스 토큰 생성 (30분)
        access_token = create_access_token(
            subject=str(user_id),
            expires_delta=timedelta(minutes=settings.ACCESS_TOKEN_EXPIRE_MINUTES)
        )

        # 리프레시 토큰 생성 (7일)
        refresh_token = create_refresh_token(
            subject=str(user_id),
            expires_delta=timedelta(days=settings.REFRESH_TOKEN_EXPIRE_DAYS)
        )

        return TokenResponse(
            access_token=access_token,
            refresh_token=refresh_token,
            token_type="bearer",
            expires_in=settings.ACCESS_TOKEN_EXPIRE_MINUTES * 60  # 초 단위로 변환
        )

    async def _get_user_by_email(self, email: str) -> Optional[User]:
        """
        이메일로 사용자 조회

        Args:
            email: 이메일 주소

        Returns:
            Optional[User]: 사용자 객체 또는 None
        """
        result = await self.db.execute(
            select(User).where(User.email == email)
        )
        return result.scalar_one_or_none()

    async def _get_user_by_phone(self, phone: str) -> Optional[User]:
        """
        전화번호로 사용자 조회

        Args:
            phone: 전화번호

        Returns:
            Optional[User]: 사용자 객체 또는 None
        """
        result = await self.db.execute(
            select(User).where(User.phone == phone)
        )
        return result.scalar_one_or_none()
