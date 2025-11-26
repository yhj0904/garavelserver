"""
Notification Service

알림 관련 비즈니스 로직을 처리합니다.

Functions:
    - create_notification: 알림 생성
    - get_notification: 알림 조회
    - get_notifications: 알림 목록 조회
    - mark_as_read: 읽음 처리
    - mark_all_as_read: 전체 읽음 처리
    - delete_notification: 알림 삭제
    - get_stats: 알림 통계 조회
    - send_notification: 실제 알림 발송 (백그라운드)

Features:
    - 다양한 알림 타입 지원
    - 읽음/안읽음 관리
    - 만료 알림 자동 제거
    - 백그라운드 발송 (Celery)
"""
from typing import List, Optional, Dict, Any, Tuple
from uuid import UUID
from datetime import datetime, timedelta
from collections import Counter

from sqlalchemy import select, func, and_, or_, desc, update
from sqlalchemy.ext.asyncio import AsyncSession
from fastapi import HTTPException, status

from app.models.booking import Notification
from app.models.user import User
from app.schemas.notification import NotificationCreate, NotificationUpdate


class NotificationService:
    """
    알림 서비스

    알림 생성, 조회, 수정, 삭제 및 통계 조회를 처리합니다.
    """

    def __init__(self, db: AsyncSession):
        """
        NotificationService 초기화

        Args:
            db: 데이터베이스 세션
        """
        self.db = db

    async def create_notification(
        self,
        notification_data: NotificationCreate
    ) -> Notification:
        """
        알림 생성

        Args:
            notification_data: 알림 생성 데이터

        Returns:
            Notification: 생성된 알림 객체

        Raises:
            HTTPException 404: 사용자를 찾을 수 없음
        """
        # 사용자 존재 여부 확인
        user_query = select(User).where(User.id == notification_data.user_id)
        user_result = await self.db.execute(user_query)
        user = user_result.scalar_one_or_none()

        if not user:
            raise HTTPException(
                status_code=status.HTTP_404_NOT_FOUND,
                detail="사용자를 찾을 수 없습니다"
            )

        # 알림 생성
        notification = Notification(
            user_id=notification_data.user_id,
            type=notification_data.type,
            channel=notification_data.channel,
            category=notification_data.category,
            title=notification_data.title,
            message=notification_data.message,
            data=notification_data.data or {},
            is_important=notification_data.is_important,
            action_url=notification_data.action_url,
            expires_at=notification_data.expires_at
        )

        self.db.add(notification)
        await self.db.commit()
        await self.db.refresh(notification)

        # 백그라운드에서 실제 알림 발송 (Celery 연동 예정)
        # await self._send_notification_async(notification)

        return notification

    async def get_notification(
        self,
        notification_id: UUID,
        user_id: UUID
    ) -> Optional[Notification]:
        """
        알림 조회

        Args:
            notification_id: 알림 ID
            user_id: 사용자 ID

        Returns:
            Optional[Notification]: 알림 객체 또는 None
        """
        query = select(Notification).where(
            and_(
                Notification.id == notification_id,
                Notification.user_id == user_id
            )
        )
        result = await self.db.execute(query)
        return result.scalar_one_or_none()

    async def get_notifications(
        self,
        user_id: UUID,
        is_read: Optional[bool] = None,
        type: Optional[str] = None,
        is_important: Optional[bool] = None,
        skip: int = 0,
        limit: int = 10
    ) -> Tuple[List[Notification], int, int]:
        """
        알림 목록 조회

        Args:
            user_id: 사용자 ID
            is_read: 읽음 여부 필터 (선택)
            type: 알림 타입 필터 (선택)
            is_important: 중요 알림 필터 (선택)
            skip: 건너뛸 개수
            limit: 가져올 개수

        Returns:
            Tuple[List[Notification], int, int]: (알림 목록, 전체 개수, 안읽은 개수)
        """
        # 기본 쿼리
        query = select(Notification).where(Notification.user_id == user_id)

        # 만료된 알림 제외
        now = datetime.utcnow()
        query = query.where(
            or_(
                Notification.expires_at.is_(None),
                Notification.expires_at > now
            )
        )

        # 필터 적용
        if is_read is not None:
            query = query.where(Notification.is_read == is_read)
        if type:
            query = query.where(Notification.type == type)
        if is_important is not None:
            query = query.where(Notification.is_important == is_important)

        # 정렬 (중요 알림 우선, 최신순)
        query = query.order_by(
            desc(Notification.is_important),
            desc(Notification.created_at)
        )

        # 전체 개수 조회
        count_query = select(func.count()).select_from(query.subquery())
        total_result = await self.db.execute(count_query)
        total = total_result.scalar()

        # 안읽은 알림 개수 조회
        unread_query = select(func.count()).where(
            and_(
                Notification.user_id == user_id,
                Notification.is_read == False,
                or_(
                    Notification.expires_at.is_(None),
                    Notification.expires_at > now
                )
            )
        )
        unread_result = await self.db.execute(unread_query)
        unread_count = unread_result.scalar()

        # 페이지네이션 적용
        query = query.offset(skip).limit(limit)

        # 실행
        result = await self.db.execute(query)
        notifications = result.scalars().all()

        return list(notifications), total, unread_count

    async def mark_as_read(
        self,
        notification_id: UUID,
        user_id: UUID
    ) -> Notification:
        """
        알림 읽음 처리

        Args:
            notification_id: 알림 ID
            user_id: 사용자 ID

        Returns:
            Notification: 읽음 처리된 알림 객체

        Raises:
            HTTPException 404: 알림을 찾을 수 없음
        """
        notification = await self.get_notification(notification_id, user_id)

        if not notification:
            raise HTTPException(
                status_code=status.HTTP_404_NOT_FOUND,
                detail="알림을 찾을 수 없습니다"
            )

        if not notification.is_read:
            notification.is_read = True
            notification.read_at = datetime.utcnow()
            await self.db.commit()
            await self.db.refresh(notification)

        return notification

    async def mark_all_as_read(
        self,
        user_id: UUID,
        notification_ids: Optional[List[UUID]] = None
    ) -> int:
        """
        전체 또는 선택한 알림들을 읽음 처리

        Args:
            user_id: 사용자 ID
            notification_ids: 읽음 처리할 알림 ID 리스트 (None이면 전체)

        Returns:
            int: 읽음 처리된 알림 개수
        """
        # 기본 조건
        conditions = [
            Notification.user_id == user_id,
            Notification.is_read == False
        ]

        # 특정 알림 ID들만 처리
        if notification_ids:
            conditions.append(Notification.id.in_(notification_ids))

        # 업데이트 실행
        stmt = (
            update(Notification)
            .where(and_(*conditions))
            .values(is_read=True, read_at=datetime.utcnow())
        )

        result = await self.db.execute(stmt)
        await self.db.commit()

        return result.rowcount

    async def delete_notification(
        self,
        notification_id: UUID,
        user_id: UUID
    ) -> Notification:
        """
        알림 삭제

        Args:
            notification_id: 알림 ID
            user_id: 사용자 ID

        Returns:
            Notification: 삭제된 알림 객체

        Raises:
            HTTPException 404: 알림을 찾을 수 없음
        """
        notification = await self.get_notification(notification_id, user_id)

        if not notification:
            raise HTTPException(
                status_code=status.HTTP_404_NOT_FOUND,
                detail="알림을 찾을 수 없습니다"
            )

        await self.db.delete(notification)
        await self.db.commit()

        return notification

    async def get_stats(self, user_id: UUID) -> Dict[str, Any]:
        """
        알림 통계 조회

        Args:
            user_id: 사용자 ID

        Returns:
            Dict[str, Any]: 알림 통계 정보
        """
        now = datetime.utcnow()

        # 전체 알림 조회 (만료되지 않은 것만)
        query = select(Notification).where(
            and_(
                Notification.user_id == user_id,
                or_(
                    Notification.expires_at.is_(None),
                    Notification.expires_at > now
                )
            )
        )
        result = await self.db.execute(query)
        all_notifications = result.scalars().all()

        # 안읽은 알림 필터
        unread_notifications = [n for n in all_notifications if not n.is_read]

        # 중요 안읽은 알림
        important_unread = [n for n in unread_notifications if n.is_important]

        # 타입별 집계
        type_counts = Counter([n.type for n in unread_notifications])

        # 카테고리별 집계
        category_counts = Counter([n.category for n in unread_notifications])

        return {
            "total_count": len(all_notifications),
            "unread_count": len(unread_notifications),
            "important_unread_count": len(important_unread),
            "by_type": dict(type_counts),
            "by_category": dict(category_counts)
        }

    async def delete_expired_notifications(self):
        """
        만료된 알림 삭제

        백그라운드 작업으로 주기적으로 실행됩니다.
        """
        now = datetime.utcnow()

        query = select(Notification).where(
            and_(
                Notification.expires_at.isnot(None),
                Notification.expires_at <= now
            )
        )
        result = await self.db.execute(query)
        expired_notifications = result.scalars().all()

        for notification in expired_notifications:
            await self.db.delete(notification)

        await self.db.commit()

        return len(expired_notifications)

    async def _send_notification_async(self, notification: Notification):
        """
        실제 알림 발송 (백그라운드)

        Celery 등의 백그라운드 작업으로 처리됩니다.
        현재는 로그만 남기는 더미 구현입니다.

        Args:
            notification: 발송할 알림 객체
        """
        # TODO: Celery task로 구현
        # - Push 알림: FCM, APNs
        # - SMS: Slack Webhook, Twilio
        # - 카카오톡: 카카오 알림톡 API
        # - 이메일: SendGrid, AWS SES

        print(f"[NOTIFICATION] Sending {notification.channel} notification to user {notification.user_id}")
        print(f"  Type: {notification.type}")
        print(f"  Title: {notification.title}")
        print(f"  Message: {notification.message}")

    # === 편의 메서드: 특정 이벤트에 대한 알림 생성 ===

    async def notify_booking_confirmed(
        self,
        user_id: UUID,
        booking_id: UUID,
        branch_name: str,
        scheduled_at: datetime
    ) -> Notification:
        """예약 확정 알림"""
        return await self.create_notification(NotificationCreate(
            user_id=user_id,
            type="booking",
            channel="push",
            category="booking_confirmed",
            title="예약이 확정되었습니다",
            message=f"{scheduled_at.strftime('%Y년 %m월 %d일 %H:%M')} {branch_name} 예약이 확정되었습니다.",
            data={"booking_id": str(booking_id), "branch_name": branch_name},
            is_important=True,
            action_url=f"/bookings/{booking_id}"
        ))

    async def notify_booking_reminder(
        self,
        user_id: UUID,
        booking_id: UUID,
        branch_name: str,
        scheduled_at: datetime
    ) -> Notification:
        """예약 알림 (1일 전, 1시간 전)"""
        return await self.create_notification(NotificationCreate(
            user_id=user_id,
            type="booking",
            channel="push",
            category="booking_reminder",
            title="예약 알림",
            message=f"{scheduled_at.strftime('%Y년 %m월 %d일 %H:%M')} {branch_name} 예약이 있습니다.",
            data={"booking_id": str(booking_id), "branch_name": branch_name},
            is_important=True,
            action_url=f"/bookings/{booking_id}"
        ))

    async def notify_payment_completed(
        self,
        user_id: UUID,
        booking_id: UUID,
        amount: float
    ) -> Notification:
        """결제 완료 알림"""
        return await self.create_notification(NotificationCreate(
            user_id=user_id,
            type="payment",
            channel="push",
            category="payment_completed",
            title="결제가 완료되었습니다",
            message=f"{amount:,.0f}원 결제가 완료되었습니다.",
            data={"booking_id": str(booking_id), "amount": amount},
            is_important=True,
            action_url=f"/bookings/{booking_id}"
        ))

    async def notify_review_requested(
        self,
        user_id: UUID,
        booking_id: UUID,
        branch_name: str
    ) -> Notification:
        """리뷰 작성 요청 알림"""
        return await self.create_notification(NotificationCreate(
            user_id=user_id,
            type="review",
            channel="push",
            category="review_requested",
            title="서비스는 어떠셨나요?",
            message=f"{branch_name} 이용 후기를 남겨주세요!",
            data={"booking_id": str(booking_id), "branch_name": branch_name},
            is_important=False,
            action_url=f"/bookings/{booking_id}/review",
            expires_at=datetime.utcnow() + timedelta(days=7)
        ))
