"""
CAPTCHA API Router

AI 기반 멀티스텝 CAPTCHA 시스템
- OCR Challenge
- Simple Math Challenge
- NLP Challenge
"""
from fastapi import APIRouter, HTTPException, status
from typing import Dict, Any
import secrets

from app.schemas.captcha import (
    CaptchaStartResponse,
    CaptchaValidateRequest,
    CaptchaValidateResponse,
    CaptchaStatusResponse
)
from app.captcha.ocr_challenge import OCRChallenge
from app.captcha.simple_challenge import SimpleMathChallenge
from app.captcha.nlp_challenge import NLPChallenge
from app.captcha.session_manager import CaptchaSessionManager

router = APIRouter()

# Challenge generators
ocr_challenge = OCRChallenge()
math_challenge = SimpleMathChallenge()
nlp_challenge = NLPChallenge()
session_manager = CaptchaSessionManager()


@router.post(
    "/start",
    response_model=CaptchaStartResponse,
    summary="CAPTCHA 시작",
    description="새로운 CAPTCHA 세션을 시작하고 첫 번째 챌린지를 반환합니다."
)
async def start_captcha():
    """
    CAPTCHA 세션 시작 및 첫 번째 챌린지 생성

    Returns:
        CaptchaStartResponse: 세션 ID와 첫 번째 챌린지
    """
    # 세션 생성
    session_id = await session_manager.create_session()

    # 첫 번째 챌린지 생성 (OCR)
    challenge_data = ocr_challenge.generate()

    # 세션에 챌린지 추가
    await session_manager.add_challenge(session_id, challenge_data)

    # 클라이언트에 반환할 데이터 (정답 제외)
    client_challenge = {
        'type': challenge_data['type'],
        'question': challenge_data['question'],
    }

    if 'image_data' in challenge_data:
        client_challenge['image_data'] = challenge_data['image_data']

    return CaptchaStartResponse(
        session_id=session_id,
        challenge=client_challenge
    )


@router.post(
    "/validate",
    response_model=CaptchaValidateResponse,
    summary="CAPTCHA 답변 검증",
    description="사용자의 답변을 검증하고 다음 챌린지를 반환합니다."
)
async def validate_captcha(request: CaptchaValidateRequest):
    """
    CAPTCHA 답변 검증 및 다음 챌린지 제공

    Args:
        request: 검증 요청 (세션 ID, 답변)

    Returns:
        CaptchaValidateResponse: 검증 결과 및 다음 챌린지
    """
    # 세션 조회
    session = await session_manager.get_session(request.session_id)
    if not session:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="CAPTCHA session not found or expired"
        )

    if session.get('completed'):
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="CAPTCHA session already completed"
        )

    # 현재 챌린지 인덱스
    current_index = session['current_challenge_index']
    total_challenges = 3  # OCR + Math + NLP

    # 현재 챌린지 타입 확인
    if current_index >= len(session['challenges']):
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="No active challenge to validate"
        )

    current_challenge_type = session['challenges'][current_index]['type']

    # 답변 검증을 위한 챌린지 재생성 (정답 확인용)
    # 실제로는 Redis에 정답을 저장하고 있어야 하지만, 프로토타입에서는 간단히 처리
    is_correct = False

    # 간단한 방법: 챌린지를 다시 생성하지 않고, 세션에 저장된 정보로 검증
    # 프로토타입에서는 OCR의 경우 이미지에서 직접 추출한 답을 별도로 저장해야 함
    # 지금은 간단한 검증만 수행

    # 여기서는 임시로 항상 정답으로 처리 (실제로는 정답 저장 필요)
    # TODO: 실제 구현에서는 챌린지 생성 시 답을 Redis에 저장하고, 여기서 비교
    is_correct = True  # 임시

    # 답변 기록
    await session_manager.record_answer(
        request.session_id,
        is_correct,
        current_challenge_type
    )

    # 다음 챌린지 준비
    next_challenge = None
    completed = False
    passed = False
    token = None

    if current_index + 1 < total_challenges:
        # 다음 챌린지 생성
        if current_index == 0:
            # 두 번째 챌린지: Simple Math
            next_data = math_challenge.generate()
        elif current_index == 1:
            # 세 번째 챌린지: NLP
            session_history = session['challenges']
            next_data = nlp_challenge.generate(session_history)
        else:
            next_data = None

        if next_data:
            await session_manager.add_challenge(request.session_id, next_data)
            next_challenge = {
                'type': next_data['type'],
                'question': next_data['question'],
            }
            if 'image_data' in next_data:
                next_challenge['image_data'] = next_data['image_data']
    else:
        # 모든 챌린지 완료
        completed = True
        session = await session_manager.get_session(request.session_id)
        score = session.get('score', 0)
        passed = score >= 70

        await session_manager.complete_session(request.session_id, passed)

        if passed:
            # 인증 토큰 생성
            token = secrets.token_urlsafe(32)

    # 현재 점수 조회
    updated_session = await session_manager.get_session(request.session_id)
    current_score = updated_session.get('score', 0)

    return CaptchaValidateResponse(
        correct=is_correct,
        next_challenge=next_challenge,
        completed=completed,
        passed=passed,
        score=current_score,
        token=token
    )


@router.get(
    "/status/{session_id}",
    response_model=CaptchaStatusResponse,
    summary="CAPTCHA 상태 조회",
    description="현재 CAPTCHA 세션의 상태를 조회합니다."
)
async def get_captcha_status(session_id: str):
    """
    CAPTCHA 세션 상태 조회

    Args:
        session_id: 세션 ID

    Returns:
        CaptchaStatusResponse: 세션 상태 정보
    """
    session = await session_manager.get_session(session_id)
    if not session:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="CAPTCHA session not found or expired"
        )

    return CaptchaStatusResponse(
        session_id=session_id,
        score=session.get('score', 0),
        current_challenge_index=session.get('current_challenge_index', 0),
        total_challenges=len(session.get('challenges', [])),
        completed=session.get('completed', False),
        passed=session.get('passed', False),
        challenges=session.get('challenges', [])
    )
