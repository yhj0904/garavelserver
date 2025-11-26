"""
Review Service

리뷰 관련 비즈니스 로직을 처리합니다.

Functions:
    - create_review: 리뷰 생성
    - get_review: 리뷰 조회
    - update_review: 리뷰 수정
    - delete_review: 리뷰 삭제
    - get_reviews: 리뷰 목록 조회
    - add_admin_reply: 관리자 답변 추가
    - get_review_stats: 리뷰 통계 조회

Features:
    - 예약 완료 여부 검증
    - 중복 리뷰 방지
    - 리뷰 작성자 권한 검증
    - 평점 자동 계산
"""
from typing import List, Optional, Dict, Any, Tuple
from uuid import UUID
from datetime import datetime
from collections import Counter

from sqlalchemy import select, func, and_, or_, desc
from sqlalchemy.ext.asyncio import AsyncSession
from sqlalchemy.orm import selectinload
from fastapi import HTTPException, status

from app.models.booking import Review, Booking, BookingStatus
from app.models.branch import Branch
from app.models.user import User
from app.schemas.review import ReviewCreate, ReviewUpdate, AdminReplyCreate


class ReviewService:
    """
    리뷰 서비스

    리뷰 생성, 조회, 수정, 삭제 등의 비즈니스 로직을 처리합니다.
    """

    def __init__(self, db: AsyncSession):
        """
        ReviewService 초기화

        Args:
            db: 데이터베이스 세션
        """
        self.db = db

    async def create_review(
        self,
        user_id: UUID,
        review_data: ReviewCreate
    ) -> Review:
        """
        리뷰 생성

        예약이 완료된 후 리뷰를 작성합니다.
        중복 리뷰 및 예약 상태를 검증합니다.

        Args:
            user_id: 리뷰 작성자 ID
            review_data: 리뷰 생성 데이터

        Returns:
            Review: 생성된 리뷰 객체

        Raises:
            HTTPException 404: 예약을 찾을 수 없음
            HTTPException 400: 예약이 완료되지 않음 또는 이미 리뷰 작성됨
            HTTPException 403: 본인의 예약이 아님
        """
        # 1. 예약 존재 여부 확인
        query = select(Booking).where(Booking.id == review_data.booking_id)
        result = await self.db.execute(query)
        booking = result.scalar_one_or_none()

        if not booking:
            raise HTTPException(
                status_code=status.HTTP_404_NOT_FOUND,
                detail="예약을 찾을 수 없습니다"
            )

        # 2. 본인의 예약인지 확인
        if booking.user_id != user_id:
            raise HTTPException(
                status_code=status.HTTP_403_FORBIDDEN,
                detail="본인의 예약에만 리뷰를 작성할 수 있습니다"
            )

        # 3. 예약이 완료되었는지 확인
        if booking.status != BookingStatus.COMPLETED:
            raise HTTPException(
                status_code=status.HTTP_400_BAD_REQUEST,
                detail="완료된 예약에만 리뷰를 작성할 수 있습니다"
            )

        # 4. 이미 리뷰가 작성되었는지 확인
        existing_review_query = select(Review).where(
            Review.booking_id == review_data.booking_id
        )
        existing_review_result = await self.db.execute(existing_review_query)
        existing_review = existing_review_result.scalar_one_or_none()

        if existing_review:
            raise HTTPException(
                status_code=status.HTTP_400_BAD_REQUEST,
                detail="이미 이 예약에 대한 리뷰가 작성되었습니다"
            )

        # 5. 리뷰 생성
        review = Review(
            booking_id=review_data.booking_id,
            user_id=user_id,
            branch_id=booking.branch_id,
            rating=review_data.rating,
            service_rating=review_data.service_rating or {},
            content=review_data.content,
            tags=review_data.tags or [],
            images=review_data.images or [],
        )

        self.db.add(review)
        await self.db.commit()
        await self.db.refresh(review)

        return review

    async def get_review(self, review_id: UUID) -> Optional[Review]:
        """
        리뷰 조회

        Args:
            review_id: 리뷰 ID

        Returns:
            Optional[Review]: 리뷰 객체 또는 None
        """
        query = (
            select(Review)
            .options(
                selectinload(Review.user),
                selectinload(Review.booking)
            )
            .where(
                and_(
                    Review.id == review_id,
                    Review.is_deleted == False,
                    Review.is_visible == True
                )
            )
        )
        result = await self.db.execute(query)
        return result.scalar_one_or_none()

    async def update_review(
        self,
        review_id: UUID,
        user_id: UUID,
        update_data: ReviewUpdate
    ) -> Optional[Review]:
        """
        리뷰 수정

        본인이 작성한 리뷰만 수정할 수 있습니다.

        Args:
            review_id: 리뷰 ID
            user_id: 수정 요청자 ID
            update_data: 수정할 데이터

        Returns:
            Optional[Review]: 수정된 리뷰 객체

        Raises:
            HTTPException 404: 리뷰를 찾을 수 없음
            HTTPException 403: 본인의 리뷰가 아님
        """
        # 리뷰 조회
        query = select(Review).where(
            and_(
                Review.id == review_id,
                Review.is_deleted == False
            )
        )
        result = await self.db.execute(query)
        review = result.scalar_one_or_none()

        if not review:
            raise HTTPException(
                status_code=status.HTTP_404_NOT_FOUND,
                detail="리뷰를 찾을 수 없습니다"
            )

        # 권한 확인
        if review.user_id != user_id:
            raise HTTPException(
                status_code=status.HTTP_403_FORBIDDEN,
                detail="본인의 리뷰만 수정할 수 있습니다"
            )

        # 수정 가능한 필드만 업데이트
        update_dict = update_data.model_dump(exclude_unset=True)
        for field, value in update_dict.items():
            setattr(review, field, value)

        await self.db.commit()
        await self.db.refresh(review)

        return review

    async def delete_review(
        self,
        review_id: UUID,
        user_id: UUID
    ) -> Review:
        """
        리뷰 삭제 (소프트 삭제)

        Args:
            review_id: 리뷰 ID
            user_id: 삭제 요청자 ID

        Returns:
            Review: 삭제된 리뷰 객체

        Raises:
            HTTPException 404: 리뷰를 찾을 수 없음
            HTTPException 403: 본인의 리뷰가 아님
        """
        # 리뷰 조회
        query = select(Review).where(
            and_(
                Review.id == review_id,
                Review.is_deleted == False
            )
        )
        result = await self.db.execute(query)
        review = result.scalar_one_or_none()

        if not review:
            raise HTTPException(
                status_code=status.HTTP_404_NOT_FOUND,
                detail="리뷰를 찾을 수 없습니다"
            )

        # 권한 확인
        if review.user_id != user_id:
            raise HTTPException(
                status_code=status.HTTP_403_FORBIDDEN,
                detail="본인의 리뷰만 삭제할 수 있습니다"
            )

        # 소프트 삭제
        review.is_deleted = True
        review.is_visible = False

        await self.db.commit()
        await self.db.refresh(review)

        return review

    async def get_reviews(
        self,
        branch_id: Optional[UUID] = None,
        user_id: Optional[UUID] = None,
        rating: Optional[int] = None,
        skip: int = 0,
        limit: int = 10,
        sort_by: str = "created_at"
    ) -> Tuple[List[Review], int]:
        """
        리뷰 목록 조회

        Args:
            branch_id: 지점 ID 필터 (선택)
            user_id: 사용자 ID 필터 (선택)
            rating: 평점 필터 (선택)
            skip: 건너뛸 개수
            limit: 가져올 개수
            sort_by: 정렬 기준 (created_at, rating, likes_count)

        Returns:
            Tuple[List[Review], int]: (리뷰 목록, 전체 개수)
        """
        # 기본 쿼리
        query = select(Review).where(
            and_(
                Review.is_deleted == False,
                Review.is_visible == True
            )
        )

        # 필터 적용
        if branch_id:
            query = query.where(Review.branch_id == branch_id)
        if user_id:
            query = query.where(Review.user_id == user_id)
        if rating:
            query = query.where(Review.rating == rating)

        # 정렬
        if sort_by == "rating":
            query = query.order_by(desc(Review.rating))
        elif sort_by == "likes_count":
            query = query.order_by(desc(Review.likes_count))
        else:  # created_at (기본값)
            query = query.order_by(desc(Review.created_at))

        # 전체 개수 조회
        count_query = select(func.count()).select_from(query.subquery())
        total_result = await self.db.execute(count_query)
        total = total_result.scalar()

        # 페이지네이션 적용
        query = query.offset(skip).limit(limit)

        # 관계 데이터 로드
        query = query.options(
            selectinload(Review.user),
            selectinload(Review.booking)
        )

        # 실행
        result = await self.db.execute(query)
        reviews = result.scalars().all()

        return list(reviews), total

    async def add_admin_reply(
        self,
        review_id: UUID,
        admin_user_id: UUID,
        reply_data: AdminReplyCreate
    ) -> Review:
        """
        관리자 답변 추가

        Args:
            review_id: 리뷰 ID
            admin_user_id: 관리자 ID
            reply_data: 답변 데이터

        Returns:
            Review: 답변이 추가된 리뷰 객체

        Raises:
            HTTPException 404: 리뷰를 찾을 수 없음
            HTTPException 403: 관리자 권한 없음
        """
        # 리뷰 조회
        query = select(Review).where(Review.id == review_id)
        result = await self.db.execute(query)
        review = result.scalar_one_or_none()

        if not review:
            raise HTTPException(
                status_code=status.HTTP_404_NOT_FOUND,
                detail="리뷰를 찾을 수 없습니다"
            )

        # 관리자 권한 확인 (지점 관리자 또는 마스터 관리자)
        user_query = select(User).where(User.id == admin_user_id)
        user_result = await self.db.execute(user_query)
        admin_user = user_result.scalar_one_or_none()

        if not admin_user or admin_user.role not in ["branch_manager", "master"]:
            raise HTTPException(
                status_code=status.HTTP_403_FORBIDDEN,
                detail="관리자만 답변을 작성할 수 있습니다"
            )

        # 답변 추가
        review.admin_reply = reply_data.reply
        review.admin_reply_at = datetime.utcnow()

        await self.db.commit()
        await self.db.refresh(review)

        return review

    async def get_review_stats(
        self,
        branch_id: Optional[UUID] = None
    ) -> Dict[str, Any]:
        """
        리뷰 통계 조회

        Args:
            branch_id: 지점 ID (선택)

        Returns:
            Dict[str, Any]: 리뷰 통계 정보
        """
        # 기본 쿼리
        query = select(Review).where(
            and_(
                Review.is_deleted == False,
                Review.is_visible == True
            )
        )

        if branch_id:
            query = query.where(Review.branch_id == branch_id)

        result = await self.db.execute(query)
        reviews = result.scalars().all()

        if not reviews:
            return {
                "total_reviews": 0,
                "average_rating": 0,
                "rating_distribution": {},
                "service_ratings": {},
                "top_tags": []
            }

        # 평점 분포 계산
        rating_counts = Counter([r.rating for r in reviews])
        rating_distribution = {str(i): rating_counts.get(i, 0) for i in range(1, 6)}

        # 평균 평점
        average_rating = sum(r.rating for r in reviews) / len(reviews)

        # 세부 서비스 평점 평균
        service_ratings = {}
        service_rating_keys = set()
        for review in reviews:
            if review.service_rating:
                service_rating_keys.update(review.service_rating.keys())

        for key in service_rating_keys:
            values = [r.service_rating.get(key) for r in reviews if r.service_rating and key in r.service_rating]
            if values:
                service_ratings[key] = sum(values) / len(values)

        # 태그 통계
        all_tags = []
        for review in reviews:
            if review.tags:
                all_tags.extend(review.tags)
        tag_counts = Counter(all_tags)
        top_tags = [{"tag": tag, "count": count} for tag, count in tag_counts.most_common(10)]

        return {
            "total_reviews": len(reviews),
            "average_rating": round(average_rating, 2),
            "rating_distribution": rating_distribution,
            "service_ratings": {k: round(v, 2) for k, v in service_ratings.items()},
            "top_tags": top_tags
        }

    async def like_review(
        self,
        review_id: UUID,
        user_id: UUID
    ) -> Review:
        """
        리뷰 좋아요

        Args:
            review_id: 리뷰 ID
            user_id: 사용자 ID

        Returns:
            Review: 좋아요가 추가된 리뷰 객체

        Raises:
            HTTPException 404: 리뷰를 찾을 수 없음
        """
        query = select(Review).where(Review.id == review_id)
        result = await self.db.execute(query)
        review = result.scalar_one_or_none()

        if not review:
            raise HTTPException(
                status_code=status.HTTP_404_NOT_FOUND,
                detail="리뷰를 찾을 수 없습니다"
            )

        # 좋아요 수 증가
        review.likes_count += 1

        await self.db.commit()
        await self.db.refresh(review)

        return review
