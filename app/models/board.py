"""
Board Model

게시판 및 댓글 모델을 정의합니다.

Models:
    - BoardCategory: 게시판 카테고리 Enum
    - Board: 게시글 모델
    - BoardComment: 댓글 모델
    - BoardLike: 게시글 좋아요 모델

Features:
    - 카테고리별 게시판 (공지사항, 갤러리, 자유게시판 등)
    - 계층형 댓글 (대댓글 지원)
    - 좋아요 기능
    - 조회수 추적
    - 고정/숨김 기능
    - 첨부파일 지원
"""
import enum
from datetime import datetime
from sqlalchemy import (
    Column,
    String,
    Text,
    Integer,
    Boolean,
    Enum,
    ForeignKey,
    Index,
    CheckConstraint
)
from sqlalchemy.dialects.postgresql import UUID, JSONB
from sqlalchemy.orm import relationship

from app.models.base import Base, UUIDMixin, TimeStampMixin


class BoardCategory(str, enum.Enum):
    """
    게시판 카테고리

    Attributes:
        NOTICE: 공지사항 (관리자만 작성 가능)
        GALLERY: 갤러리 (네일 디자인 등)
        FREE: 자유게시판
        QNA: 질문/답변
        REVIEW: 후기 (일반 리뷰와 별도)
        EVENT: 이벤트
    """
    NOTICE = "notice"
    GALLERY = "gallery"
    FREE = "free"
    QNA = "qna"
    REVIEW = "review"
    EVENT = "event"


class Board(Base, UUIDMixin, TimeStampMixin):
    """
    게시글 모델

    게시판의 게시글 정보를 저장합니다.

    Attributes:
        id: 게시글 ID (UUID)
        category: 게시판 카테고리
        user_id: 작성자 ID
        title: 제목
        content: 내용
        images: 첨부 이미지 목록
        attachments: 첨부 파일 목록
        tags: 태그 목록
        views: 조회수
        likes_count: 좋아요 수
        comments_count: 댓글 수
        is_pinned: 고정 여부 (공지사항 상단 고정)
        is_hidden: 숨김 여부 (관리자 숨김 처리)
        is_deleted: 삭제 여부 (소프트 삭제)
        deleted_at: 삭제 시간

    Relationships:
        user: 작성자
        comments: 댓글 목록
        likes: 좋아요 목록

    Examples:
        >>> board = Board(
        ...     category=BoardCategory.GALLERY,
        ...     user_id=user_id,
        ...     title="레드 네일 아트",
        ...     content="새로 받은 네일 디자인 공유합니다",
        ...     images=["image1.jpg", "image2.jpg"],
        ...     tags=["레드", "네일아트"]
        ... )
    """
    __tablename__ = "boards"

    # 카테고리
    category = Column(
        Enum(BoardCategory),
        nullable=False,
        index=True,
        comment="게시판 카테고리"
    )

    # 작성자
    user_id = Column(
        UUID(as_uuid=True),
        ForeignKey("users.id", ondelete="CASCADE"),
        nullable=False,
        index=True,
        comment="작성자 ID"
    )

    # 제목 및 내용
    title = Column(
        String(200),
        nullable=False,
        comment="제목"
    )

    content = Column(
        Text,
        nullable=False,
        comment="내용"
    )

    # 첨부파일
    images = Column(
        JSONB,
        nullable=True,
        default=list,
        comment="이미지 URL 목록 (최대 10개)"
    )

    attachments = Column(
        JSONB,
        nullable=True,
        default=list,
        comment="첨부파일 목록 (name, url, size)"
    )

    # 태그
    tags = Column(
        JSONB,
        nullable=True,
        default=list,
        comment="태그 목록"
    )

    # 통계
    views = Column(
        Integer,
        nullable=False,
        default=0,
        comment="조회수"
    )

    likes_count = Column(
        Integer,
        nullable=False,
        default=0,
        comment="좋아요 수"
    )

    comments_count = Column(
        Integer,
        nullable=False,
        default=0,
        comment="댓글 수"
    )

    # 상태
    is_pinned = Column(
        Boolean,
        nullable=False,
        default=False,
        index=True,
        comment="고정 여부 (상단 고정)"
    )

    is_hidden = Column(
        Boolean,
        nullable=False,
        default=False,
        index=True,
        comment="숨김 여부 (관리자 숨김)"
    )

    is_deleted = Column(
        Boolean,
        nullable=False,
        default=False,
        index=True,
        comment="삭제 여부 (소프트 삭제)"
    )

    deleted_at = Column(
        "deleted_at",
        nullable=True,
        comment="삭제 시간"
    )

    # Relationships
    user = relationship("User", back_populates="boards")
    comments = relationship(
        "BoardComment",
        back_populates="board",
        cascade="all, delete-orphan",
        order_by="BoardComment.created_at"
    )
    likes = relationship(
        "BoardLike",
        back_populates="board",
        cascade="all, delete-orphan"
    )

    # Indexes
    __table_args__ = (
        Index("idx_board_category_created", "category", "created_at"),
        Index("idx_board_user_created", "user_id", "created_at"),
        Index("idx_board_deleted", "is_deleted", "is_hidden"),
        CheckConstraint("views >= 0", name="check_board_views_positive"),
        CheckConstraint("likes_count >= 0", name="check_board_likes_positive"),
        CheckConstraint("comments_count >= 0", name="check_board_comments_positive"),
    )


class BoardComment(Base, UUIDMixin, TimeStampMixin):
    """
    댓글 모델

    게시글의 댓글 및 대댓글을 저장합니다.

    Attributes:
        id: 댓글 ID (UUID)
        board_id: 게시글 ID
        user_id: 작성자 ID
        parent_id: 부모 댓글 ID (대댓글인 경우)
        content: 내용
        likes_count: 좋아요 수
        is_deleted: 삭제 여부 (소프트 삭제)
        deleted_at: 삭제 시간

    Relationships:
        board: 게시글
        user: 작성자
        parent: 부모 댓글
        replies: 대댓글 목록

    Examples:
        >>> # 댓글
        >>> comment = BoardComment(
        ...     board_id=board_id,
        ...     user_id=user_id,
        ...     content="정말 예쁘네요!"
        ... )
        >>>
        >>> # 대댓글
        >>> reply = BoardComment(
        ...     board_id=board_id,
        ...     user_id=user_id,
        ...     parent_id=comment.id,
        ...     content="감사합니다!"
        ... )
    """
    __tablename__ = "board_comments"

    # 게시글
    board_id = Column(
        UUID(as_uuid=True),
        ForeignKey("boards.id", ondelete="CASCADE"),
        nullable=False,
        index=True,
        comment="게시글 ID"
    )

    # 작성자
    user_id = Column(
        UUID(as_uuid=True),
        ForeignKey("users.id", ondelete="CASCADE"),
        nullable=False,
        index=True,
        comment="작성자 ID"
    )

    # 부모 댓글 (대댓글인 경우)
    parent_id = Column(
        UUID(as_uuid=True),
        ForeignKey("board_comments.id", ondelete="CASCADE"),
        nullable=True,
        index=True,
        comment="부모 댓글 ID (대댓글인 경우)"
    )

    # 내용
    content = Column(
        Text,
        nullable=False,
        comment="댓글 내용"
    )

    # 좋아요 수
    likes_count = Column(
        Integer,
        nullable=False,
        default=0,
        comment="좋아요 수"
    )

    # 삭제 여부
    is_deleted = Column(
        Boolean,
        nullable=False,
        default=False,
        index=True,
        comment="삭제 여부 (소프트 삭제)"
    )

    deleted_at = Column(
        "deleted_at",
        nullable=True,
        comment="삭제 시간"
    )

    # Relationships
    board = relationship("Board", back_populates="comments")
    user = relationship("User", back_populates="board_comments")
    parent = relationship(
        "BoardComment",
        remote_side="BoardComment.id",
        back_populates="replies"
    )
    replies = relationship(
        "BoardComment",
        back_populates="parent",
        cascade="all, delete-orphan"
    )

    # Indexes
    __table_args__ = (
        Index("idx_comment_board_created", "board_id", "created_at"),
        Index("idx_comment_parent", "parent_id", "created_at"),
        CheckConstraint("likes_count >= 0", name="check_comment_likes_positive"),
    )


class BoardLike(Base, UUIDMixin, TimeStampMixin):
    """
    게시글 좋아요 모델

    사용자가 게시글에 좋아요를 누른 정보를 저장합니다.

    Attributes:
        id: 좋아요 ID (UUID)
        board_id: 게시글 ID
        user_id: 사용자 ID

    Relationships:
        board: 게시글
        user: 사용자

    Note:
        한 사용자는 같은 게시글에 한 번만 좋아요를 누를 수 있습니다 (UNIQUE 제약).
    """
    __tablename__ = "board_likes"

    # 게시글
    board_id = Column(
        UUID(as_uuid=True),
        ForeignKey("boards.id", ondelete="CASCADE"),
        nullable=False,
        index=True,
        comment="게시글 ID"
    )

    # 사용자
    user_id = Column(
        UUID(as_uuid=True),
        ForeignKey("users.id", ondelete="CASCADE"),
        nullable=False,
        index=True,
        comment="사용자 ID"
    )

    # Relationships
    board = relationship("Board", back_populates="likes")
    user = relationship("User", back_populates="board_likes")

    # Indexes and Constraints
    __table_args__ = (
        Index("idx_board_like_unique", "board_id", "user_id", unique=True),
    )
