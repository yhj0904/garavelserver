"""
Authentication Schemas

인증 관련 요청/응답 Pydantic 모델.

Schemas:
    - UserRegisterRequest: 회원가입 요청
    - UserLoginRequest: 로그인 요청
    - TokenResponse: 토큰 응답
    - RefreshTokenRequest: 토큰 갱신 요청
    - UserResponse: 사용자 정보 응답
"""
from typing import Optional
from datetime import datetime
from uuid import UUID
from pydantic import BaseModel, EmailStr, Field, validator
import re

from app.models.user import UserRole, MembershipLevel


class UserRegisterRequest(BaseModel):
    """
    회원가입 요청 모델

    이메일과 비밀번호를 사용한 기본 회원가입 요청.
    """

    email: EmailStr = Field(
        ...,
        description="이메일 주소 (로그인 ID)",
        example="user@example.com"
    )
    password: str = Field(
        ...,
        description="비밀번호 (최소 8자, 영문/숫자/특수문자 포함)",
        min_length=8,
        max_length=100,
        example="SecurePass123!"
    )
    password_confirm: str = Field(
        ...,
        description="비밀번호 확인",
        example="SecurePass123!"
    )
    name: str = Field(
        ...,
        description="사용자 실명",
        min_length=2,
        max_length=100,
        example="홍길동"
    )
    nickname: Optional[str] = Field(
        None,
        description="닉네임 (선택사항)",
        max_length=50,
        example="길동이"
    )
    phone: Optional[str] = Field(
        None,
        description="전화번호 (010-1234-5678 형식)",
        example="010-1234-5678"
    )

    @validator("password")
    def validate_password(cls, v):
        """비밀번호 강도 검증"""
        # 최소 8자 이상
        if len(v) < 8:
            raise ValueError("비밀번호는 최소 8자 이상이어야 합니다")

        # 영문, 숫자, 특수문자 포함 여부 확인
        if not re.search(r"[A-Za-z]", v):
            raise ValueError("비밀번호는 영문을 포함해야 합니다")
        if not re.search(r"\d", v):
            raise ValueError("비밀번호는 숫자를 포함해야 합니다")
        if not re.search(r"[!@#$%^&*(),.?\":{}|<>]", v):
            raise ValueError("비밀번호는 특수문자를 포함해야 합니다")

        return v

    @validator("password_confirm")
    def passwords_match(cls, v, values):
        """비밀번호 확인 일치 검증"""
        if "password" in values and v != values["password"]:
            raise ValueError("비밀번호가 일치하지 않습니다")
        return v

    @validator("phone")
    def validate_phone(cls, v):
        """전화번호 형식 검증"""
        if v is None:
            return v

        # 010-1234-5678 형식 검증
        if not re.match(r"^010-\d{4}-\d{4}$", v):
            raise ValueError("전화번호는 010-1234-5678 형식이어야 합니다")

        return v

    class Config:
        schema_extra = {
            "example": {
                "email": "user@example.com",
                "password": "SecurePass123!",
                "password_confirm": "SecurePass123!",
                "name": "홍길동",
                "nickname": "길동이",
                "phone": "010-1234-5678"
            }
        }


class UserLoginRequest(BaseModel):
    """
    로그인 요청 모델

    이메일과 비밀번호를 사용한 로그인 요청.
    """

    email: EmailStr = Field(
        ...,
        description="이메일 주소",
        example="user@example.com"
    )
    password: str = Field(
        ...,
        description="비밀번호",
        example="SecurePass123!"
    )

    class Config:
        schema_extra = {
            "example": {
                "email": "user@example.com",
                "password": "SecurePass123!"
            }
        }


class TokenResponse(BaseModel):
    """
    토큰 응답 모델

    로그인 성공 시 발급되는 액세스 토큰과 리프레시 토큰.
    """

    access_token: str = Field(
        ...,
        description="JWT 액세스 토큰 (API 요청 시 사용)",
        example="eyJhbGciOiJIUzI1NiIsInR5cCI6IkpXVCJ9..."
    )
    refresh_token: str = Field(
        ...,
        description="JWT 리프레시 토큰 (액세스 토큰 갱신 시 사용)",
        example="eyJhbGciOiJIUzI1NiIsInR5cCI6IkpXVCJ9..."
    )
    token_type: str = Field(
        default="bearer",
        description="토큰 타입",
        example="bearer"
    )
    expires_in: int = Field(
        ...,
        description="액세스 토큰 만료 시간 (초)",
        example=1800
    )

    class Config:
        schema_extra = {
            "example": {
                "access_token": "eyJhbGciOiJIUzI1NiIsInR5cCI6IkpXVCJ9...",
                "refresh_token": "eyJhbGciOiJIUzI1NiIsInR5cCI6IkpXVCJ9...",
                "token_type": "bearer",
                "expires_in": 1800
            }
        }


class RefreshTokenRequest(BaseModel):
    """
    토큰 갱신 요청 모델

    리프레시 토큰을 사용하여 새로운 액세스 토큰을 발급받는 요청.
    """

    refresh_token: str = Field(
        ...,
        description="리프레시 토큰",
        example="eyJhbGciOiJIUzI1NiIsInR5cCI6IkpXVCJ9..."
    )

    class Config:
        schema_extra = {
            "example": {
                "refresh_token": "eyJhbGciOiJIUzI1NiIsInR5cCI6IkpXVCJ9..."
            }
        }


class UserResponse(BaseModel):
    """
    사용자 정보 응답 모델

    사용자의 공개 가능한 정보를 반환합니다.
    """

    id: UUID = Field(..., description="사용자 ID")
    email: EmailStr = Field(..., description="이메일 주소")
    name: str = Field(..., description="사용자 이름")
    nickname: Optional[str] = Field(None, description="닉네임")
    phone: Optional[str] = Field(None, description="전화번호")
    profile_image: Optional[str] = Field(None, description="프로필 이미지 URL")
    role: UserRole = Field(..., description="사용자 역할")
    membership_level: MembershipLevel = Field(..., description="회원 등급")
    is_active: bool = Field(..., description="계정 활성화 상태")
    is_verified: bool = Field(..., description="이메일/전화번호 인증 여부")
    created_at: datetime = Field(..., description="가입 일시")
    last_login_at: Optional[datetime] = Field(None, description="마지막 로그인 일시")

    class Config:
        from_attributes = True  # SQLAlchemy 모델에서 변환 가능
        schema_extra = {
            "example": {
                "id": "550e8400-e29b-41d4-a716-446655440000",
                "email": "user@example.com",
                "name": "홍길동",
                "nickname": "길동이",
                "phone": "010-1234-5678",
                "profile_image": "https://example.com/profile.jpg",
                "role": "user",
                "membership_level": "basic",
                "is_active": True,
                "is_verified": True,
                "created_at": "2025-01-15T12:00:00Z",
                "last_login_at": "2025-01-20T14:30:00Z"
            }
        }


class PasswordChangeRequest(BaseModel):
    """
    비밀번호 변경 요청 모델
    """

    current_password: str = Field(
        ...,
        description="현재 비밀번호",
        example="OldPass123!"
    )
    new_password: str = Field(
        ...,
        description="새 비밀번호",
        min_length=8,
        max_length=100,
        example="NewPass123!"
    )
    new_password_confirm: str = Field(
        ...,
        description="새 비밀번호 확인",
        example="NewPass123!"
    )

    @validator("new_password")
    def validate_new_password(cls, v):
        """새 비밀번호 강도 검증"""
        if len(v) < 8:
            raise ValueError("비밀번호는 최소 8자 이상이어야 합니다")

        if not re.search(r"[A-Za-z]", v):
            raise ValueError("비밀번호는 영문을 포함해야 합니다")
        if not re.search(r"\d", v):
            raise ValueError("비밀번호는 숫자를 포함해야 합니다")
        if not re.search(r"[!@#$%^&*(),.?\":{}|<>]", v):
            raise ValueError("비밀번호는 특수문자를 포함해야 합니다")

        return v

    @validator("new_password_confirm")
    def passwords_match(cls, v, values):
        """새 비밀번호 확인 일치 검증"""
        if "new_password" in values and v != values["new_password"]:
            raise ValueError("비밀번호가 일치하지 않습니다")
        return v


class MessageResponse(BaseModel):
    """
    간단한 메시지 응답 모델
    """

    message: str = Field(..., description="응답 메시지")

    class Config:
        schema_extra = {
            "example": {
                "message": "작업이 성공적으로 완료되었습니다"
            }
        }
