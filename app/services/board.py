"""
Board Service

게시판 비즈니스 로직을 처리하는 서비스 클래스입니다.

Features:
    - 게시글 CRUD (생성, 조회, 수정, 삭제)
    - 댓글 CRUD
    - 좋아요 기능
    - 조회수 증가
    - 게시판 통계
    - 관리자 기능 (고정, 숨김)
"""
from typing import List, Optional, Tuple
from datetime import datetime
from uuid import UUID
from sqlalchemy import select, func, desc, and_, or_
from sqlalchemy.ext.asyncio import AsyncSession
from sqlalchemy.orm import selectinload
from fastapi import HTTPException, status

from app.models.board import Board, BoardCategory, BoardComment, BoardLike
from app.models.user import User, UserRole
from app.schemas.board import (
    BoardCreate,
    BoardUpdate,
    CommentCreate,
    CommentUpdate
)


class BoardService:
    """
    게시판 서비스 클래스

    게시판 관련 모든 비즈니스 로직을 처리합니다.

    Attributes:
        db: 데이터베이스 세션

    Example:
        >>> service = BoardService(db)
        >>> board = await service.create_board(user_id, board_data)
    """

    def __init__(self, db: AsyncSession):
        """
        BoardService 초기화

        Args:
            db: 데이터베이스 세션
        """
        self.db = db

    async def create_board(
        self,
        user_id: UUID,
        board_data: BoardCreate
    ) -> Board:
        """
        게시글 생성

        Args:
            user_id: 작성자 ID
            board_data: 게시글 데이터

        Returns:
            Board: 생성된 게시글

        Raises:
            HTTPException 403: 공지사항은 관리자만 작성 가능
        """
        # 공지사항은 관리자만 작성 가능
        if board_data.category == BoardCategory.NOTICE:
            user = await self.db.get(User, user_id)
            if not user or not user.is_admin:
                raise HTTPException(
                    status_code=status.HTTP_403_FORBIDDEN,
                    detail="공지사항은 관리자만 작성할 수 있습니다"
                )

        # 게시글 생성
        board = Board(
            category=board_data.category,
            user_id=user_id,
            title=board_data.title,
            content=board_data.content,
            images=board_data.images or [],
            attachments=board_data.attachments or [],
            tags=board_data.tags or []
        )

        self.db.add(board)
        await self.db.commit()
        await self.db.refresh(board)

        # User 관계 로드
        await self.db.refresh(board, ["user"])

        return board

    async def get_boards(
        self,
        category: Optional[BoardCategory] = None,
        user_id: Optional[UUID] = None,
        search: Optional[str] = None,
        tag: Optional[str] = None,
        skip: int = 0,
        limit: int = 20,
        sort_by: str = "created_at"
    ) -> Tuple[List[Board], int]:
        """
        게시글 목록 조회

        Args:
            category: 카테고리 필터
            user_id: 작성자 필터
            search: 검색어 (제목+내용)
            tag: 태그 필터
            skip: 건너뛸 개수
            limit: 조회할 개수
            sort_by: 정렬 기준 (created_at, views, likes_count)

        Returns:
            Tuple[List[Board], int]: (게시글 목록, 전체 개수)
        """
        # 기본 쿼리
        query = select(Board).where(
            Board.is_deleted == False,
            Board.is_hidden == False
        )

        # 필터링
        if category:
            query = query.where(Board.category == category)
        if user_id:
            query = query.where(Board.user_id == user_id)
        if search:
            search_filter = or_(
                Board.title.ilike(f"%{search}%"),
                Board.content.ilike(f"%{search}%")
            )
            query = query.where(search_filter)
        if tag:
            query = query.where(Board.tags.contains([tag]))

        # 전체 개수 조회
        count_query = select(func.count()).select_from(query.subquery())
        total = await self.db.scalar(count_query)

        # 정렬
        # 고정된 게시글을 항상 최상단에 표시
        if sort_by == "views":
            query = query.order_by(desc(Board.is_pinned), desc(Board.views))
        elif sort_by == "likes_count":
            query = query.order_by(desc(Board.is_pinned), desc(Board.likes_count))
        else:  # created_at (기본값)
            query = query.order_by(desc(Board.is_pinned), desc(Board.created_at))

        # 페이지네이션
        query = query.offset(skip).limit(limit)

        # User 관계 eager loading
        query = query.options(selectinload(Board.user))

        # 실행
        result = await self.db.execute(query)
        boards = result.scalars().all()

        return list(boards), total or 0

    async def get_board(self, board_id: UUID, increment_view: bool = True) -> Optional[Board]:
        """
        게시글 상세 조회

        Args:
            board_id: 게시글 ID
            increment_view: 조회수 증가 여부

        Returns:
            Optional[Board]: 게시글 (없으면 None)
        """
        query = select(Board).where(
            Board.id == board_id,
            Board.is_deleted == False
        ).options(selectinload(Board.user))

        result = await self.db.execute(query)
        board = result.scalar_one_or_none()

        if board and increment_view:
            # 조회수 증가
            board.views += 1
            await self.db.commit()
            await self.db.refresh(board)

        return board

    async def update_board(
        self,
        board_id: UUID,
        user_id: UUID,
        update_data: BoardUpdate
    ) -> Optional[Board]:
        """
        게시글 수정

        Args:
            board_id: 게시글 ID
            user_id: 수정 요청 사용자 ID
            update_data: 수정할 데이터

        Returns:
            Optional[Board]: 수정된 게시글

        Raises:
            HTTPException 403: 본인의 게시글이 아님
            HTTPException 404: 게시글을 찾을 수 없음
        """
        board = await self.get_board(board_id, increment_view=False)

        if not board:
            raise HTTPException(
                status_code=status.HTTP_404_NOT_FOUND,
                detail="게시글을 찾을 수 없습니다"
            )

        # 권한 확인 (본인만 수정 가능)
        if board.user_id != user_id:
            raise HTTPException(
                status_code=status.HTTP_403_FORBIDDEN,
                detail="본인의 게시글만 수정할 수 있습니다"
            )

        # 수정
        update_dict = update_data.model_dump(exclude_unset=True)
        for key, value in update_dict.items():
            setattr(board, key, value)

        await self.db.commit()
        await self.db.refresh(board)

        return board

    async def delete_board(
        self,
        board_id: UUID,
        user_id: UUID
    ) -> Board:
        """
        게시글 삭제 (소프트 삭제)

        Args:
            board_id: 게시글 ID
            user_id: 삭제 요청 사용자 ID

        Returns:
            Board: 삭제된 게시글

        Raises:
            HTTPException 403: 본인의 게시글이 아님
            HTTPException 404: 게시글을 찾을 수 없음
        """
        board = await self.get_board(board_id, increment_view=False)

        if not board:
            raise HTTPException(
                status_code=status.HTTP_404_NOT_FOUND,
                detail="게시글을 찾을 수 없습니다"
            )

        # 권한 확인 (본인 또는 관리자만 삭제 가능)
        user = await self.db.get(User, user_id)
        if board.user_id != user_id and (not user or not user.is_admin):
            raise HTTPException(
                status_code=status.HTTP_403_FORBIDDEN,
                detail="본인의 게시글만 삭제할 수 있습니다"
            )

        # 소프트 삭제
        board.is_deleted = True
        board.deleted_at = datetime.utcnow()

        await self.db.commit()
        await self.db.refresh(board)

        return board

    async def toggle_pin(
        self,
        board_id: UUID,
        admin_user_id: UUID,
        is_pinned: bool
    ) -> Board:
        """
        게시글 고정/고정 해제 (관리자 전용)

        Args:
            board_id: 게시글 ID
            admin_user_id: 관리자 ID
            is_pinned: 고정 여부

        Returns:
            Board: 수정된 게시글

        Raises:
            HTTPException 403: 관리자 권한 없음
            HTTPException 404: 게시글을 찾을 수 없음
        """
        # 관리자 권한 확인
        user = await self.db.get(User, admin_user_id)
        if not user or not user.is_admin:
            raise HTTPException(
                status_code=status.HTTP_403_FORBIDDEN,
                detail="관리자만 게시글을 고정할 수 있습니다"
            )

        board = await self.get_board(board_id, increment_view=False)
        if not board:
            raise HTTPException(
                status_code=status.HTTP_404_NOT_FOUND,
                detail="게시글을 찾을 수 없습니다"
            )

        board.is_pinned = is_pinned
        await self.db.commit()
        await self.db.refresh(board)

        return board

    async def toggle_hide(
        self,
        board_id: UUID,
        admin_user_id: UUID,
        is_hidden: bool
    ) -> Board:
        """
        게시글 숨김/숨김 해제 (관리자 전용)

        Args:
            board_id: 게시글 ID
            admin_user_id: 관리자 ID
            is_hidden: 숨김 여부

        Returns:
            Board: 수정된 게시글

        Raises:
            HTTPException 403: 관리자 권한 없음
            HTTPException 404: 게시글을 찾을 수 없음
        """
        # 관리자 권한 확인
        user = await self.db.get(User, admin_user_id)
        if not user or not user.is_admin:
            raise HTTPException(
                status_code=status.HTTP_403_FORBIDDEN,
                detail="관리자만 게시글을 숨길 수 있습니다"
            )

        board = await self.get_board(board_id, increment_view=False)
        if not board:
            raise HTTPException(
                status_code=status.HTTP_404_NOT_FOUND,
                detail="게시글을 찾을 수 없습니다"
            )

        board.is_hidden = is_hidden
        await self.db.commit()
        await self.db.refresh(board)

        return board

    async def like_board(
        self,
        board_id: UUID,
        user_id: UUID
    ) -> Board:
        """
        게시글 좋아요

        Args:
            board_id: 게시글 ID
            user_id: 사용자 ID

        Returns:
            Board: 좋아요가 추가된 게시글

        Raises:
            HTTPException 400: 이미 좋아요를 누름
            HTTPException 404: 게시글을 찾을 수 없음
        """
        board = await self.get_board(board_id, increment_view=False)
        if not board:
            raise HTTPException(
                status_code=status.HTTP_404_NOT_FOUND,
                detail="게시글을 찾을 수 없습니다"
            )

        # 중복 확인
        query = select(BoardLike).where(
            BoardLike.board_id == board_id,
            BoardLike.user_id == user_id
        )
        result = await self.db.execute(query)
        existing_like = result.scalar_one_or_none()

        if existing_like:
            raise HTTPException(
                status_code=status.HTTP_400_BAD_REQUEST,
                detail="이미 좋아요를 눌렀습니다"
            )

        # 좋아요 추가
        like = BoardLike(board_id=board_id, user_id=user_id)
        self.db.add(like)

        # 좋아요 수 증가
        board.likes_count += 1

        await self.db.commit()
        await self.db.refresh(board)

        return board

    async def unlike_board(
        self,
        board_id: UUID,
        user_id: UUID
    ) -> Board:
        """
        게시글 좋아요 취소

        Args:
            board_id: 게시글 ID
            user_id: 사용자 ID

        Returns:
            Board: 좋아요가 취소된 게시글

        Raises:
            HTTPException 400: 좋아요를 누르지 않음
            HTTPException 404: 게시글을 찾을 수 없음
        """
        board = await self.get_board(board_id, increment_view=False)
        if not board:
            raise HTTPException(
                status_code=status.HTTP_404_NOT_FOUND,
                detail="게시글을 찾을 수 없습니다"
            )

        # 좋아요 찾기
        query = select(BoardLike).where(
            BoardLike.board_id == board_id,
            BoardLike.user_id == user_id
        )
        result = await self.db.execute(query)
        like = result.scalar_one_or_none()

        if not like:
            raise HTTPException(
                status_code=status.HTTP_400_BAD_REQUEST,
                detail="좋아요를 누르지 않았습니다"
            )

        # 좋아요 삭제
        await self.db.delete(like)

        # 좋아요 수 감소
        board.likes_count = max(0, board.likes_count - 1)

        await self.db.commit()
        await self.db.refresh(board)

        return board

    async def get_stats(
        self,
        category: Optional[BoardCategory] = None
    ) -> dict:
        """
        게시판 통계 조회

        Args:
            category: 카테고리 필터 (선택)

        Returns:
            dict: 통계 정보
        """
        # 기본 쿼리
        base_query = select(Board).where(
            Board.is_deleted == False,
            Board.is_hidden == False
        )

        if category:
            base_query = base_query.where(Board.category == category)

        # 전체 게시글 수
        total_query = select(func.count()).select_from(base_query.subquery())
        total_posts = await self.db.scalar(total_query) or 0

        # 카테고리별 게시글 수
        category_query = select(
            Board.category,
            func.count(Board.id)
        ).where(
            Board.is_deleted == False,
            Board.is_hidden == False
        ).group_by(Board.category)

        result = await self.db.execute(category_query)
        by_category = {row[0].value: row[1] for row in result.all()}

        # 총 조회수, 좋아요, 댓글 수
        stats_query = select(
            func.sum(Board.views),
            func.sum(Board.likes_count),
            func.sum(Board.comments_count)
        ).select_from(base_query.subquery())

        result = await self.db.execute(stats_query)
        row = result.one()
        total_views = row[0] or 0
        total_likes = row[1] or 0
        total_comments = row[2] or 0

        # 인기 태그 Top 10 (추후 구현)
        popular_tags = []

        # 최근 게시글 5개
        recent_query = base_query.order_by(desc(Board.created_at)).limit(5)
        recent_query = recent_query.options(selectinload(Board.user))
        result = await self.db.execute(recent_query)
        recent_posts = result.scalars().all()

        return {
            "total_posts": total_posts,
            "by_category": by_category,
            "total_views": total_views,
            "total_likes": total_likes,
            "total_comments": total_comments,
            "popular_tags": popular_tags,
            "recent_posts": list(recent_posts)
        }

    # ============================================
    # 댓글 관련 메서드
    # ============================================

    async def create_comment(
        self,
        board_id: UUID,
        user_id: UUID,
        comment_data: CommentCreate
    ) -> BoardComment:
        """
        댓글 작성

        Args:
            board_id: 게시글 ID
            user_id: 작성자 ID
            comment_data: 댓글 데이터

        Returns:
            BoardComment: 생성된 댓글

        Raises:
            HTTPException 404: 게시글 또는 부모 댓글을 찾을 수 없음
        """
        # 게시글 존재 확인
        board = await self.get_board(board_id, increment_view=False)
        if not board:
            raise HTTPException(
                status_code=status.HTTP_404_NOT_FOUND,
                detail="게시글을 찾을 수 없습니다"
            )

        # 부모 댓글 존재 확인 (대댓글인 경우)
        if comment_data.parent_id:
            parent = await self.db.get(BoardComment, comment_data.parent_id)
            if not parent or parent.board_id != board_id:
                raise HTTPException(
                    status_code=status.HTTP_404_NOT_FOUND,
                    detail="부모 댓글을 찾을 수 없습니다"
                )

        # 댓글 생성
        comment = BoardComment(
            board_id=board_id,
            user_id=user_id,
            parent_id=comment_data.parent_id,
            content=comment_data.content
        )

        self.db.add(comment)

        # 게시글의 댓글 수 증가
        board.comments_count += 1

        await self.db.commit()
        await self.db.refresh(comment)

        # User 관계 로드
        await self.db.refresh(comment, ["user"])

        return comment

    async def get_comments(
        self,
        board_id: UUID
    ) -> List[BoardComment]:
        """
        게시글의 댓글 목록 조회 (계층 구조)

        Args:
            board_id: 게시글 ID

        Returns:
            List[BoardComment]: 댓글 목록 (최상위 댓글만, replies에 대댓글 포함)
        """
        # 최상위 댓글만 조회 (parent_id가 None인 것)
        query = select(BoardComment).where(
            BoardComment.board_id == board_id,
            BoardComment.parent_id == None,
            BoardComment.is_deleted == False
        ).options(
            selectinload(BoardComment.user),
            selectinload(BoardComment.replies).selectinload(BoardComment.user)
        ).order_by(BoardComment.created_at)

        result = await self.db.execute(query)
        comments = result.scalars().all()

        return list(comments)

    async def update_comment(
        self,
        comment_id: UUID,
        user_id: UUID,
        update_data: CommentUpdate
    ) -> BoardComment:
        """
        댓글 수정

        Args:
            comment_id: 댓글 ID
            user_id: 수정 요청 사용자 ID
            update_data: 수정할 데이터

        Returns:
            BoardComment: 수정된 댓글

        Raises:
            HTTPException 403: 본인의 댓글이 아님
            HTTPException 404: 댓글을 찾을 수 없음
        """
        comment = await self.db.get(BoardComment, comment_id)

        if not comment or comment.is_deleted:
            raise HTTPException(
                status_code=status.HTTP_404_NOT_FOUND,
                detail="댓글을 찾을 수 없습니다"
            )

        # 권한 확인
        if comment.user_id != user_id:
            raise HTTPException(
                status_code=status.HTTP_403_FORBIDDEN,
                detail="본인의 댓글만 수정할 수 있습니다"
            )

        # 수정
        comment.content = update_data.content

        await self.db.commit()
        await self.db.refresh(comment)

        return comment

    async def delete_comment(
        self,
        comment_id: UUID,
        user_id: UUID
    ) -> BoardComment:
        """
        댓글 삭제 (소프트 삭제)

        Args:
            comment_id: 댓글 ID
            user_id: 삭제 요청 사용자 ID

        Returns:
            BoardComment: 삭제된 댓글

        Raises:
            HTTPException 403: 본인의 댓글이 아님
            HTTPException 404: 댓글을 찾을 수 없음
        """
        comment = await self.db.get(BoardComment, comment_id)

        if not comment:
            raise HTTPException(
                status_code=status.HTTP_404_NOT_FOUND,
                detail="댓글을 찾을 수 없습니다"
            )

        # 권한 확인 (본인 또는 관리자만 삭제 가능)
        user = await self.db.get(User, user_id)
        if comment.user_id != user_id and (not user or not user.is_admin):
            raise HTTPException(
                status_code=status.HTTP_403_FORBIDDEN,
                detail="본인의 댓글만 삭제할 수 있습니다"
            )

        # 소프트 삭제
        comment.is_deleted = True
        comment.deleted_at = datetime.utcnow()
        comment.content = "삭제된 댓글입니다"

        # 게시글의 댓글 수 감소
        board = await self.db.get(Board, comment.board_id)
        if board:
            board.comments_count = max(0, board.comments_count - 1)

        await self.db.commit()
        await self.db.refresh(comment)

        return comment
