"""
CAPTCHA Session Manager

Redis를 사용한 CAPTCHA 세션 관리
"""
import uuid
import json
from datetime import datetime, timedelta
from typing import Dict, Optional, List
from app.core.redis import redis_manager


class CaptchaSessionManager:
    """CAPTCHA 세션 관리자"""

    def __init__(self):
        self.session_prefix = "captcha:session:"
        self.session_ttl = 600  # 10분

    async def create_session(self) -> str:
        """
        새로운 CAPTCHA 세션 생성

        Returns:
            str: 세션 ID
        """
        session_id = str(uuid.uuid4())
        session_data = {
            'session_id': session_id,
            'created_at': datetime.utcnow().isoformat(),
            'challenges': [],
            'score': 0,
            'current_challenge_index': 0,
            'completed': False,
            'passed': False
        }

        # Redis에 저장
        redis = await redis_manager.get_redis()
        key = f"{self.session_prefix}{session_id}"
        await redis.setex(
            key,
            self.session_ttl,
            json.dumps(session_data)
        )

        return session_id

    async def get_session(self, session_id: str) -> Optional[Dict]:
        """
        세션 정보 조회

        Args:
            session_id: 세션 ID

        Returns:
            dict or None: 세션 데이터
        """
        redis = await redis_manager.get_redis()
        key = f"{self.session_prefix}{session_id}"
        data = await redis.get(key)

        if not data:
            return None

        return json.loads(data)

    async def update_session(self, session_id: str, session_data: Dict):
        """
        세션 정보 업데이트

        Args:
            session_id: 세션 ID
            session_data: 업데이트할 데이터
        """
        redis = await redis_manager.get_redis()
        key = f"{self.session_prefix}{session_id}"
        await redis.setex(
            key,
            self.session_ttl,
            json.dumps(session_data)
        )

    async def add_challenge(self, session_id: str, challenge_data: Dict):
        """
        챌린지 추가

        Args:
            session_id: 세션 ID
            challenge_data: 챌린지 데이터
        """
        session = await self.get_session(session_id)
        if not session:
            raise ValueError("Session not found")

        # 민감한 정보 (정답) 제외하고 저장
        safe_challenge = {
            'type': challenge_data['type'],
            'question': challenge_data['question'],
            'timestamp': datetime.utcnow().isoformat(),
        }

        if 'image_data' in challenge_data:
            safe_challenge['has_image'] = True

        session['challenges'].append(safe_challenge)
        await self.update_session(session_id, session)

    async def record_answer(
        self,
        session_id: str,
        is_correct: bool,
        challenge_type: str
    ):
        """
        답변 기록 및 점수 업데이트

        Args:
            session_id: 세션 ID
            is_correct: 정답 여부
            challenge_type: 챌린지 타입
        """
        session = await self.get_session(session_id)
        if not session:
            raise ValueError("Session not found")

        # 점수 가중치 (챌린지 타입별)
        weights = {
            'ocr': 35,
            'math': 30,
            'nlp': 35
        }

        if is_correct:
            session['score'] += weights.get(challenge_type, 30)

        # 마지막 챌린지에 정답 여부 기록
        if session['challenges']:
            session['challenges'][-1]['correct'] = is_correct
            session['challenges'][-1]['score_added'] = weights.get(challenge_type, 30) if is_correct else 0

        session['current_challenge_index'] += 1
        await self.update_session(session_id, session)

    async def complete_session(self, session_id: str, passed: bool):
        """
        세션 완료 처리

        Args:
            session_id: 세션 ID
            passed: 통과 여부
        """
        session = await self.get_session(session_id)
        if not session:
            raise ValueError("Session not found")

        session['completed'] = True
        session['passed'] = passed
        session['completed_at'] = datetime.utcnow().isoformat()

        await self.update_session(session_id, session)

    async def is_passed(self, session_id: str) -> bool:
        """
        CAPTCHA 통과 여부 확인

        Args:
            session_id: 세션 ID

        Returns:
            bool: 통과 여부
        """
        session = await self.get_session(session_id)
        if not session:
            return False

        # 70점 이상이면 통과
        return session.get('score', 0) >= 70 and session.get('completed', False)

    async def delete_session(self, session_id: str):
        """세션 삭제"""
        redis = await redis_manager.get_redis()
        key = f"{self.session_prefix}{session_id}"
        await redis.delete(key)
