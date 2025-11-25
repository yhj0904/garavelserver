"""
Security Utilities Module

JWT 토큰 생성/검증 및 비밀번호 해싱을 담당하는 보안 유틸리티 모듈.

Features:
    - JWT 액세스/리프레시 토큰 생성
    - 토큰 검증 및 디코딩
    - bcrypt 기반 비밀번호 해싱
    - 타입 안전성을 위한 토큰 타입 검증

Security:
    - bcrypt: 비밀번호 해싱 (cost factor 자동 조정)
    - JWT: HS256 알고리즘 사용
    - 토큰 타입 검증 (access/refresh)
    - 만료 시간 자동 관리
"""
from datetime import datetime, timedelta, timezone
from typing import Optional, Union, Any
from jose import JWTError, jwt
from passlib.context import CryptContext

from app.core.config import settings

# 비밀번호 해싱 컨텍스트
# bcrypt 알고리즘을 사용하며, 자동으로 솔트 생성 및 cost factor 관리
pwd_context = CryptContext(schemes=["bcrypt"], deprecated="auto")


def verify_password(plain_password: str, hashed_password: str) -> bool:
    """
    비밀번호 검증

    평문 비밀번호와 해시된 비밀번호를 비교하여 일치 여부를 확인합니다.

    Args:
        plain_password: 평문 비밀번호
        hashed_password: bcrypt로 해시된 비밀번호

    Returns:
        bool: 비밀번호 일치 여부

    """
    return pwd_context.verify(plain_password, hashed_password)


def get_password_hash(password: str) -> str:
    """
    비밀번호 해싱

    bcrypt 알고리즘을 사용하여 비밀번호를 안전하게 해시합니다.
    자동으로 솔트가 생성되며, 동일한 비밀번호라도 매번 다른 해시값이 생성됩니다.

    Args:
        password: 평문 비밀번호

    Returns:
        str: bcrypt 해시된 비밀번호 (60자)

    """
    return pwd_context.hash(password)


def create_access_token(
    subject: Union[str, Any],
    expires_delta: Optional[timedelta] = None,
    additional_claims: Optional[dict] = None
) -> str:

    if expires_delta:
        expire = datetime.now(timezone.utc) + expires_delta
    else:
        expire = datetime.now(timezone.utc) + timedelta(
            minutes=settings.ACCESS_TOKEN_EXPIRE_MINUTES
        )

    to_encode = {
        "exp": expire,
        "sub": str(subject),
        "type": "access",
        "iat": datetime.now(timezone.utc),
    }

    if additional_claims:
        to_encode.update(additional_claims)

    encoded_jwt = jwt.encode(
        to_encode,
        settings.SECRET_KEY,
        algorithm=settings.ALGORITHM
    )
    return encoded_jwt


def create_refresh_token(
    subject: Union[str, Any],
    expires_delta: Optional[timedelta] = None
) -> str:

    if expires_delta:
        expire = datetime.now(timezone.utc) + expires_delta
    else:
        expire = datetime.now(timezone.utc) + timedelta(
            days=settings.REFRESH_TOKEN_EXPIRE_DAYS
        )

    to_encode = {
        "exp": expire,
        "sub": str(subject),
        "type": "refresh",
        "iat": datetime.now(timezone.utc),
    }

    encoded_jwt = jwt.encode(
        to_encode,
        settings.SECRET_KEY,
        algorithm=settings.ALGORITHM
    )
    return encoded_jwt


def decode_token(token: str) -> dict:
    try:
        payload = jwt.decode(
            token,
            settings.SECRET_KEY,
            algorithms=[settings.ALGORITHM]
        )
        return payload
    except JWTError:
        raise


def verify_token(token: str, token_type: str = "access") -> Optional[str]:
    try:
        payload = decode_token(token)

        if payload.get("type") != token_type:
            return None

        subject = payload.get("sub")
        if subject is None:
            return None

        return subject
    except JWTError:
        return None