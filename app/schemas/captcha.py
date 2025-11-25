"""
CAPTCHA API Schemas
"""
from pydantic import BaseModel, Field
from typing import Optional, List, Dict, Any


class CaptchaStartResponse(BaseModel):
    """CAPTCHA 시작 응답"""
    session_id: str = Field(..., description="CAPTCHA 세션 ID")
    challenge: Dict[str, Any] = Field(..., description="첫 번째 챌린지")


class CaptchaValidateRequest(BaseModel):
    """CAPTCHA 답변 검증 요청"""
    session_id: str = Field(..., description="CAPTCHA 세션 ID")
    answer: str = Field(..., description="사용자 답변")


class CaptchaValidateResponse(BaseModel):
    """CAPTCHA 답변 검증 응답"""
    correct: bool = Field(..., description="정답 여부")
    next_challenge: Optional[Dict[str, Any]] = Field(None, description="다음 챌린지 (있는 경우)")
    completed: bool = Field(..., description="모든 챌린지 완료 여부")
    passed: bool = Field(False, description="CAPTCHA 통과 여부")
    score: int = Field(0, description="현재 점수")
    token: Optional[str] = Field(None, description="인증 토큰 (통과 시)")


class CaptchaStatusResponse(BaseModel):
    """CAPTCHA 상태 조회 응답"""
    session_id: str
    score: int
    current_challenge_index: int
    total_challenges: int
    completed: bool
    passed: bool
    challenges: List[Dict[str, Any]]
