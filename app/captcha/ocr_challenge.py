"""
OCR Challenge - Receipt Reading

사용자에게 영수증 이미지를 보여주고 합계 금액을 읽게 하는 챌린지
"""
from PIL import Image, ImageDraw, ImageFont
import random
import io
import base64
from typing import Dict, Tuple


class OCRChallenge:
    """OCR 기반 CAPTCHA 챌린지"""

    def __init__(self):
        """Initialize OCR challenge generator"""
        self.challenge_type = "ocr"

    def generate(self) -> Dict:
        """
        영수증 이미지 생성 및 정답 추출

        Returns:
            dict: Challenge data including question, image, and answer
        """
        # 1. 랜덤 금액 생성
        total_amount = random.randint(10000, 999999)

        # 2. 영수증 이미지 생성
        receipt_image = self._create_receipt_image(total_amount)

        # 3. 이미지를 base64로 인코딩
        image_data = self._image_to_base64(receipt_image)

        return {
            'type': self.challenge_type,
            'question': '아래 영수증에서 합계 금액만 숫자로 적어주세요 (예: 123456)',
            'image_data': image_data,
            'answer': str(total_amount),
            'tolerance': 0  # 정확히 일치해야 함
        }

    def _create_receipt_image(self, total: int) -> Image.Image:
        """
        실제 영수증처럼 보이는 이미지 생성

        Args:
            total: 합계 금액

        Returns:
            PIL Image object
        """
        # 기본 이미지 생성
        img = Image.new('RGB', (400, 600), color='white')
        draw = ImageDraw.Draw(img)

        try:
            # 시스템 폰트 사용 (폴백)
            font_small = ImageFont.load_default()
            font_large = ImageFont.load_default()
        except Exception:
            # 폰트 로딩 실패 시 기본 폰트
            font_small = ImageFont.load_default()
            font_large = ImageFont.load_default()

        # 상호명
        draw.text((150, 50), '카페 가라벨', fill='black', font=font_large)
        draw.line([(50, 80), (350, 80)], fill='black', width=2)

        # 품목들
        items = [
            ('아메리카노', random.randint(4000, 5000)),
            ('카페라떼', random.randint(5000, 6000)),
            ('크로와상', random.randint(3000, 4000)),
        ]

        y_pos = 120
        item_total = 0
        for item_name, price in items:
            draw.text((80, y_pos), f'{item_name}', fill='black', font=font_small)
            draw.text((250, y_pos), f'{price:,}원', fill='black', font=font_small)
            y_pos += 40
            item_total += price

        # 실제 합계는 파라미터로 받은 값 사용 (테스트 목적)
        # 구분선
        draw.line([(50, y_pos), (350, y_pos)], fill='black', width=2)
        y_pos += 20

        # 합계 (강조)
        draw.text((80, y_pos), '합계:', fill='red', font=font_large)
        draw.text((200, y_pos), f'{total:,}원', fill='red', font=font_large)

        return img

    def _image_to_base64(self, image: Image.Image) -> str:
        """
        PIL Image를 base64 문자열로 변환

        Args:
            image: PIL Image object

        Returns:
            base64 encoded string
        """
        buffer = io.BytesIO()
        image.save(buffer, format='PNG')
        buffer.seek(0)
        image_bytes = buffer.getvalue()
        return base64.b64encode(image_bytes).decode('utf-8')

    def validate(self, user_answer: str, correct_answer: str) -> bool:
        """
        사용자 답변 검증

        Args:
            user_answer: 사용자가 입력한 답변
            correct_answer: 정답

        Returns:
            bool: 정답 여부
        """
        # 숫자만 추출
        user_num = ''.join(filter(str.isdigit, user_answer))
        correct_num = ''.join(filter(str.isdigit, correct_answer))

        return user_num == correct_num
