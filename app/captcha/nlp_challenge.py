"""
NLP Challenge - Context Understanding

이전 챌린지의 컨텍스트를 이해하고 답변하는 NLP 챌린지
"""
import random
from typing import Dict, List


class NLPChallenge:
    """NLP 기반 CAPTCHA 챌린지"""

    def __init__(self):
        self.challenge_type = "nlp"

    def generate(self, session_history: List[Dict]) -> Dict:
        """
        이전 문제들의 컨텍스트를 활용한 질문 생성

        Args:
            session_history: 이전 챌린지 기록

        Returns:
            dict: Challenge data
        """
        total_challenges = len(session_history)

        # 다양한 NLP 질문들
        questions = [
            {
                'question': f'지금까지 푼 문제는 총 몇 개였나요?',
                'answer': str(total_challenges),
                'type': 'count'
            },
            {
                'question': '이 대화는 무엇을 확인하기 위한 것인가요? (봇/사람/로봇 중 하나)',
                'answer': ['봇', '사람', '로봇'],
                'type': 'multiple_choice'
            },
            {
                'question': '당신은 사람입니까? (예/아니오)',
                'answer': ['예', '네', 'yes', 'y'],
                'type': 'yes_no'
            }
        ]

        # 첫 번째 챌린지 타입 기반 질문
        if total_challenges > 0:
            first_challenge_type = session_history[0].get('type', 'unknown')
            if first_challenge_type == 'ocr':
                questions.append({
                    'question': '첫 번째 문제는 무엇에 관한 문제였나요? (영수증/수학 중 하나)',
                    'answer': ['영수증', 'ocr'],
                    'type': 'multiple_choice'
                })
            elif first_challenge_type == 'math':
                questions.append({
                    'question': '첫 번째 문제는 무엇에 관한 문제였나요? (영수증/수학 중 하나)',
                    'answer': ['수학', 'math'],
                    'type': 'multiple_choice'
                })

        # 랜덤하게 하나 선택
        selected_question = random.choice(questions)

        return {
            'type': self.challenge_type,
            'question': selected_question['question'],
            'answer': selected_question['answer'],
            'answer_type': selected_question['type'],
            'tolerance': 0
        }

    def validate(self, user_answer: str, correct_answer, answer_type: str = 'exact') -> bool:
        """
        답변 검증

        Args:
            user_answer: 사용자 답변
            correct_answer: 정답 (문자열 또는 리스트)
            answer_type: 답변 타입

        Returns:
            bool: 정답 여부
        """
        user_answer = user_answer.strip().lower()

        # 리스트인 경우 (여러 정답 가능)
        if isinstance(correct_answer, list):
            return any(user_answer == ans.lower() for ans in correct_answer)

        # 단일 정답인 경우
        return user_answer == str(correct_answer).lower()
