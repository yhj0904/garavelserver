"""
Simple Math Challenge

간단한 수학 문제 챌린지 (프로토타입용)
실제 프로덕션에서는 Segmentation Challenge로 교체
"""
import random
from typing import Dict


class SimpleMathChallenge:
    """간단한 수학 문제 챌린지"""

    def __init__(self):
        self.challenge_type = "math"

    def generate(self) -> Dict:
        """
        간단한 수학 문제 생성

        Returns:
            dict: Challenge data
        """
        num1 = random.randint(10, 50)
        num2 = random.randint(1, 20)
        operation = random.choice(['+', '-', '*'])

        if operation == '+':
            answer = num1 + num2
            question = f"{num1} + {num2} = ?"
        elif operation == '-':
            answer = num1 - num2
            question = f"{num1} - {num2} = ?"
        else:  # *
            # 곱셈은 작은 숫자로
            num1 = random.randint(2, 12)
            num2 = random.randint(2, 12)
            answer = num1 * num2
            question = f"{num1} × {num2} = ?"

        return {
            'type': self.challenge_type,
            'question': question,
            'answer': str(answer),
            'tolerance': 0
        }

    def validate(self, user_answer: str, correct_answer: str) -> bool:
        """답변 검증"""
        try:
            user_num = int(user_answer.strip())
            correct_num = int(correct_answer)
            return user_num == correct_num
        except ValueError:
            return False
