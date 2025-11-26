"""
Inquiry Service Layer

문의 관련 비즈니스 로직을 처리합니다.

Features:
    - 문의 작성/조회/수정/삭제
    - 관리자 답변 시스템
    - 상태 관리
    - 조회수 추적
"""
from datetime import datetime, date
from typing import List, Optional, Tuple
from uuid import UUID
from sqlalchemy.ext.asyncio import AsyncSession
from sqlalchemy import select, and_, or_, func
from sqlalchemy.orm import joinedload
from fastapi import HTTPException, status

from app.models.inquiry import Inquiry, InquiryStatus, InquiryCategory
from app.models.user import User
from app.models.branch import Branch
from app.models.booking import Booking


class InquiryService:
    """
    문의 서비스

    문의 관련 비즈니스 로직을 처리합니다.
    """

    def __init__(self, db: AsyncSession):
        """
        서비스 초기화

        Args:
            db: 데이터베이스 세션
        """
        self.db = db

    async def _generate_inquiry_number(self) -> str:
        """
        문의 번호 생성

        형식: I + YYYYMMDD + 순번 (I20250126001)

        Returns:
            str: 생성된 문의 번호
        """
        today = date.today()
        prefix = f"I{today.strftime('%Y%m%d')}"

        # 오늘 날짜의 마지막 문의 번호 조회
        query = select(Inquiry).where(
            Inquiry.inquiry_number.like(f"{prefix}%")
        ).order_by(Inquiry.inquiry_number.desc()).limit(1)

        result = await self.db.execute(query)
        last_inquiry = result.scalar_one_or_none()

        if last_inquiry:
            last_number = int(last_inquiry.inquiry_number[-3:])
            new_number = last_number + 1
        else:
            new_number = 1

        return f"{prefix}{new_number:03d}"

    async def create_inquiry(
        self,
        user_id: UUID,
        inquiry_data: dict
    ) -> Inquiry:
        """
        문의 작성

        Args:
            user_id: 작성자 ID
            inquiry_data: 문의 생성 데이터

        Returns:
            Inquiry: 생성된 문의

        Raises:
            HTTPException 400: 잘못된 요청
        """
        # 문의 번호 생성
        inquiry_number = await self._generate_inquiry_number()

        # 문의 생성
        inquiry = Inquiry(
            inquiry_number=inquiry_number,
            user_id=user_id,
            **inquiry_data
        )

        self.db.add(inquiry)
        await self.db.commit()
        await self.db.refresh(inquiry)

        return inquiry

    async def get_inquiry(
        self,
        inquiry_id: UUID,
        increment_views: bool = False
    ) -> Optional[Inquiry]:
        """
        문의 상세 조회

        Args:
            inquiry_id: 문의 ID
            increment_views: 조회수 증가 여부

        Returns:
            Optional[Inquiry]: 조회된 문의
        """
        query = select(Inquiry).where(
            and_(
                Inquiry.id == inquiry_id,
                Inquiry.is_deleted == False
            )
        ).options(
            joinedload(Inquiry.user),
            joinedload(Inquiry.branch),
            joinedload(Inquiry.booking),
            joinedload(Inquiry.admin)
        )

        result = await self.db.execute(query)
        inquiry = result.unique().scalar_one_or_none()

        # 조회수 증가
        if inquiry and increment_views:
            inquiry.views += 1
            await self.db.commit()
            await self.db.refresh(inquiry)

        return inquiry

    async def get_inquiries(
        self,
        skip: int = 0,
        limit: int = 20,
        user_id: Optional[UUID] = None,
        category: Optional[InquiryCategory] = None,
        status: Optional[InquiryStatus] = None,
        search: Optional[str] = None,
        is_public: Optional[bool] = None
    ) -> Tuple[List[Inquiry], int]:
        """
        문의 목록 조회

        Args:
            skip: 건너뛸 개수
            limit: 조회할 개수
            user_id: 사용자 ID 필터
            category: 카테고리 필터
            status: 상태 필터
            search: 검색어 (제목, 내용)
            is_public: 공개 여부 필터

        Returns:
            Tuple[List[Inquiry], int]: (문의 목록, 전체 개수)
        """
        # Base query
        query = select(Inquiry).where(Inquiry.is_deleted == False)

        # 필터 적용
        if user_id:
            query = query.where(Inquiry.user_id == user_id)

        if category:
            query = query.where(Inquiry.category == category)

        if status:
            query = query.where(Inquiry.status == status)

        if is_public is not None:
            query = query.where(Inquiry.is_public == is_public)

        if search:
            search_pattern = f"%{search}%"
            query = query.where(
                or_(
                    Inquiry.title.ilike(search_pattern),
                    Inquiry.content.ilike(search_pattern),
                    Inquiry.inquiry_number.ilike(search_pattern)
                )
            )

        # Count query
        count_query = select(func.count()).select_from(query.subquery())
        total_result = await self.db.execute(count_query)
        total = total_result.scalar()

        # Execute query with pagination
        query = query.order_by(Inquiry.created_at.desc()).offset(skip).limit(limit)
        query = query.options(
            joinedload(Inquiry.user),
            joinedload(Inquiry.branch),
            joinedload(Inquiry.booking),
            joinedload(Inquiry.admin)
        )

        result = await self.db.execute(query)
        inquiries = result.unique().scalars().all()

        return list(inquiries), total

    async def update_inquiry(
        self,
        inquiry_id: UUID,
        user_id: UUID,
        update_data: dict
    ) -> Inquiry:
        """
        문의 수정

        작성자만 수정 가능합니다.

        Args:
            inquiry_id: 문의 ID
            user_id: 작성자 ID
            update_data: 수정 데이터

        Returns:
            Inquiry: 수정된 문의

        Raises:
            HTTPException 403: 권한 없음
            HTTPException 404: 문의를 찾을 수 없음
            HTTPException 400: 수정 불가능한 상태
        """
        # 문의 조회
        inquiry = await self.get_inquiry(inquiry_id)
        if not inquiry:
            raise HTTPException(
                status_code=status.HTTP_404_NOT_FOUND,
                detail="문의를 찾을 수 없습니다"
            )

        # 권한 확인 (작성자만 수정 가능)
        if inquiry.user_id != user_id:
            raise HTTPException(
                status_code=status.HTTP_403_FORBIDDEN,
                detail="본인이 작성한 문의만 수정할 수 있습니다"
            )

        # 답변 완료된 문의는 수정 불가
        if inquiry.status in [InquiryStatus.ANSWERED, InquiryStatus.CLOSED]:
            raise HTTPException(
                status_code=status.HTTP_400_BAD_REQUEST,
                detail="답변 완료된 문의는 수정할 수 없습니다"
            )

        # 수정
        for field, value in update_data.items():
            if hasattr(inquiry, field) and value is not None:
                setattr(inquiry, field, value)

        await self.db.commit()
        await self.db.refresh(inquiry)

        return inquiry

    async def delete_inquiry(
        self,
        inquiry_id: UUID,
        user_id: UUID,
        is_admin: bool = False
    ) -> Inquiry:
        """
        문의 삭제 (소프트 삭제)

        작성자 또는 관리자만 삭제 가능합니다.

        Args:
            inquiry_id: 문의 ID
            user_id: 사용자 ID
            is_admin: 관리자 여부

        Returns:
            Inquiry: 삭제된 문의

        Raises:
            HTTPException 403: 권한 없음
            HTTPException 404: 문의를 찾을 수 없음
        """
        # 문의 조회
        inquiry = await self.get_inquiry(inquiry_id)
        if not inquiry:
            raise HTTPException(
                status_code=status.HTTP_404_NOT_FOUND,
                detail="문의를 찾을 수 없습니다"
            )

        # 권한 확인 (작성자 또는 관리자)
        if not is_admin and inquiry.user_id != user_id:
            raise HTTPException(
                status_code=status.HTTP_403_FORBIDDEN,
                detail="본인이 작성한 문의만 삭제할 수 있습니다"
            )

        # 소프트 삭제
        inquiry.is_deleted = True

        await self.db.commit()
        await self.db.refresh(inquiry)

        return inquiry

    async def add_admin_reply(
        self,
        inquiry_id: UUID,
        admin_user_id: UUID,
        admin_reply: str,
        new_status: InquiryStatus = InquiryStatus.ANSWERED
    ) -> Inquiry:
        """
        관리자 답변 작성

        Args:
            inquiry_id: 문의 ID
            admin_user_id: 관리자 ID
            admin_reply: 답변 내용
            new_status: 답변 후 상태

        Returns:
            Inquiry: 답변이 작성된 문의

        Raises:
            HTTPException 403: 관리자 권한 없음
            HTTPException 404: 문의를 찾을 수 없음
        """
        # 관리자 권한 확인
        await self._verify_admin(admin_user_id)

        # 문의 조회
        inquiry = await self.get_inquiry(inquiry_id)
        if not inquiry:
            raise HTTPException(
                status_code=status.HTTP_404_NOT_FOUND,
                detail="문의를 찾을 수 없습니다"
            )

        # 답변 작성
        inquiry.admin_reply = admin_reply
        inquiry.admin_reply_by = admin_user_id
        inquiry.replied_at = datetime.utcnow()
        inquiry.status = new_status

        await self.db.commit()
        await self.db.refresh(inquiry)

        # TODO: 답변 완료 알림 발송 (Celery task)
        # await send_inquiry_reply_notification(inquiry)

        return inquiry

    async def update_inquiry_status(
        self,
        inquiry_id: UUID,
        admin_user_id: UUID,
        new_status: InquiryStatus
    ) -> Inquiry:
        """
        문의 상태 변경

        관리자만 가능합니다.

        Args:
            inquiry_id: 문의 ID
            admin_user_id: 관리자 ID
            new_status: 변경할 상태

        Returns:
            Inquiry: 상태가 변경된 문의

        Raises:
            HTTPException 403: 관리자 권한 없음
            HTTPException 404: 문의를 찾을 수 없음
        """
        # 관리자 권한 확인
        await self._verify_admin(admin_user_id)

        # 문의 조회
        inquiry = await self.get_inquiry(inquiry_id)
        if not inquiry:
            raise HTTPException(
                status_code=status.HTTP_404_NOT_FOUND,
                detail="문의를 찾을 수 없습니다"
            )

        # 상태 변경
        inquiry.status = new_status

        await self.db.commit()
        await self.db.refresh(inquiry)

        return inquiry

    async def _verify_admin(self, user_id: UUID):
        """
        관리자 권한 확인

        Args:
            user_id: 사용자 ID

        Raises:
            HTTPException 403: 관리자 권한 없음
        """
        user_query = select(User).where(User.id == user_id)
        user_result = await self.db.execute(user_query)
        user = user_result.scalar_one_or_none()

        if not user or user.role not in ["branch_manager", "master"]:
            raise HTTPException(
                status_code=status.HTTP_403_FORBIDDEN,
                detail="관리자만 이 작업을 수행할 수 있습니다"
            )
