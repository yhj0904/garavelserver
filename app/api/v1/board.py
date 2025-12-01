"""
Board API Router

게시판 관련 REST API 엔드포인트를 제공합니다.

Features:
    - 게시글 CRUD (POST, GET, PATCH, DELETE)
    - 댓글 CRUD
    - 좋아요 기능
    - 게시판 통계
    - 관리자 기능 (고정, 숨김)
"""
from typing import Optional
from uuid import UUID

from fastapi import APIRouter, Depends, HTTPException, status, Query
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.database import get_db
from app.core.deps import get_current_user
from app.models.user import User
from app.models.board import BoardCategory
from app.services.board import BoardService
from app.schemas.board import (
    BoardCreate,
    BoardUpdate,
    BoardResponse,
    BoardListResponse,
    BoardStats,
    CommentCreate,
    CommentUpdate,
    CommentResponse,
    BoardPinRequest,
    BoardHideRequest
)

router = APIRouter()


def _map_board_to_response(board) -> BoardResponse:
    """
    Board 모델을 BoardResponse 스키마로 변환

    Args:
        board: Board 모델 인스턴스

    Returns:
        BoardResponse: 변환된 응답 스키마
    """
    return BoardResponse(
        id=board.id,
        category=board.category,
        user_id=board.user_id,
        user_name=board.user.name if board.user else "Unknown",
        user_nickname=board.user.nickname if board.user else None,
        title=board.title,
        content=board.content,
        images=board.images or [],
        attachments=board.attachments or [],
        tags=board.tags or [],
        views=board.views,
        likes_count=board.likes_count,
        comments_count=board.comments_count,
        is_pinned=board.is_pinned,
        is_hidden=board.is_hidden,
        created_at=board.created_at,
        updated_at=board.updated_at
    )


def _map_comment_to_response(comment, include_replies: bool = True) -> CommentResponse:
    """
    BoardComment 모델을 CommentResponse 스키마로 변환

    Args:
        comment: BoardComment 모델 인스턴스
        include_replies: 대댓글 포함 여부

    Returns:
        CommentResponse: 변환된 응답 스키마
    """
    response = CommentResponse(
        id=comment.id,
        board_id=comment.board_id,
        user_id=comment.user_id,
        user_name=comment.user.name if comment.user else "Unknown",
        user_nickname=comment.user.nickname if comment.user else None,
        parent_id=comment.parent_id,
        content=comment.content,
        likes_count=comment.likes_count,
        is_deleted=comment.is_deleted,
        created_at=comment.created_at,
        updated_at=comment.updated_at,
        replies=[]
    )

    # 대댓글 추가
    if include_replies and hasattr(comment, 'replies'):
        response.replies = [
            _map_comment_to_response(reply, include_replies=False)
            for reply in comment.replies
            if not reply.is_deleted
        ]

    return response


@router.post(
    "",
    response_model=BoardResponse,
    status_code=status.HTTP_201_CREATED,
    summary="게시글 작성",
    description="""
    새로운 게시글을 작성합니다.

    ## 카테고리
    - **notice**: 공지사항 (관리자만)
    - **gallery**: 갤러리 (네일 디자인 등)
    - **free**: 자유게시판
    - **qna**: 질문/답변
    - **review**: 후기
    - **event**: 이벤트

    ## 제약사항
    - 제목: 5-200자
    - 내용: 10자 이상
    - 이미지: 최대 10개
    - 태그: 최대 10개

    ## 권한
    - 인증된 사용자
    - 공지사항은 관리자만 작성 가능
    """
)
async def create_board(
    board_data: BoardCreate,
    current_user: User = Depends(get_current_user),
    db: AsyncSession = Depends(get_db)
):
    """
    게시글 작성 엔드포인트

    Args:
        board_data: 게시글 작성 데이터
        current_user: 현재 로그인한 사용자
        db: 데이터베이스 세션

    Returns:
        BoardResponse: 생성된 게시글 정보

    Raises:
        HTTPException 403: 공지사항은 관리자만 작성 가능
    """
    service = BoardService(db)
    board = await service.create_board(current_user.id, board_data)
    return _map_board_to_response(board)


@router.get(
    "",
    response_model=BoardListResponse,
    summary="게시글 목록 조회",
    description="""
    게시글 목록을 조회합니다.

    ## 기능
    - 페이지네이션 지원 (page, size)
    - 카테고리별 필터링 (category)
    - 작성자별 필터링 (user_id)
    - 검색 기능 (search: 제목+내용)
    - 태그 필터링 (tag)
    - 정렬 (created_at, views, likes_count)

    ## 정렬 순서
    1. 고정 게시글 우선 (is_pinned = True)
    2. 선택한 정렬 기준

    ## 응답
    - 고정 게시글은 항상 최상단에 표시
    - 삭제/숨김 처리된 게시글은 제외
    """
)
async def get_boards(
    page: int = Query(1, ge=1, description="페이지 번호"),
    size: int = Query(20, ge=1, le=100, description="페이지 크기"),
    category: Optional[BoardCategory] = Query(None, description="카테고리 필터"),
    user_id: Optional[UUID] = Query(None, description="작성자 ID 필터"),
    search: Optional[str] = Query(None, description="검색어 (제목+내용)"),
    tag: Optional[str] = Query(None, description="태그 필터"),
    sort_by: str = Query("created_at", description="정렬 기준 (created_at, views, likes_count)"),
    db: AsyncSession = Depends(get_db)
):
    """
    게시글 목록 조회 엔드포인트

    Args:
        page: 페이지 번호
        size: 페이지 크기
        category: 카테고리 필터 (선택)
        user_id: 작성자 ID 필터 (선택)
        search: 검색어 (선택)
        tag: 태그 필터 (선택)
        sort_by: 정렬 기준
        db: 데이터베이스 세션

    Returns:
        BoardListResponse: 페이지네이션된 게시글 목록
    """
    service = BoardService(db)
    skip = (page - 1) * size

    boards, total = await service.get_boards(
        category=category,
        user_id=user_id,
        search=search,
        tag=tag,
        skip=skip,
        limit=size,
        sort_by=sort_by
    )

    return BoardListResponse(
        total=total,
        page=page,
        size=size,
        items=[_map_board_to_response(board) for board in boards]
    )


@router.get(
    "/stats",
    response_model=BoardStats,
    summary="게시판 통계 조회",
    description="""
    게시판의 통계 정보를 조회합니다.

    ## 제공 정보
    - 전체 게시글 수
    - 카테고리별 게시글 수
    - 총 조회수
    - 총 좋아요 수
    - 총 댓글 수
    - 인기 태그 Top 10
    - 최근 게시글 5개

    ## 권한
    - 인증 불필요 (공개 API)
    """
)
async def get_board_stats(
    category: Optional[BoardCategory] = Query(None, description="카테고리 필터 (전체 통계는 생략)"),
    db: AsyncSession = Depends(get_db)
):
    """
    게시판 통계 조회 엔드포인트

    Args:
        category: 카테고리 필터 (선택)
        db: 데이터베이스 세션

    Returns:
        BoardStats: 게시판 통계 정보
    """
    service = BoardService(db)
    stats = await service.get_stats(category=category)

    return BoardStats(
        total_posts=stats["total_posts"],
        by_category=stats["by_category"],
        total_views=stats["total_views"],
        total_likes=stats["total_likes"],
        total_comments=stats["total_comments"],
        popular_tags=stats["popular_tags"],
        recent_posts=[_map_board_to_response(board) for board in stats["recent_posts"]]
    )


@router.get(
    "/{board_id}",
    response_model=BoardResponse,
    summary="게시글 상세 조회",
    description="""
    특정 게시글의 상세 정보를 조회합니다.

    ## 작동 방식
    - 조회 시 조회수 자동 증가
    - 작성자 정보 포함

    ## 권한
    - 인증 불필요 (공개 API)
    """
)
async def get_board(
    board_id: UUID,
    db: AsyncSession = Depends(get_db)
):
    """
    게시글 상세 조회 엔드포인트

    Args:
        board_id: 게시글 ID
        db: 데이터베이스 세션

    Returns:
        BoardResponse: 게시글 상세 정보

    Raises:
        HTTPException 404: 게시글을 찾을 수 없음
    """
    service = BoardService(db)
    board = await service.get_board(board_id, increment_view=True)

    if not board:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="게시글을 찾을 수 없습니다"
        )

    return _map_board_to_response(board)


@router.patch(
    "/{board_id}",
    response_model=BoardResponse,
    summary="게시글 수정",
    description="""
    게시글을 수정합니다.

    ## 수정 가능 항목
    - 제목 (title)
    - 내용 (content)
    - 이미지 (images)
    - 첨부파일 (attachments)
    - 태그 (tags)

    ## 제약사항
    - 본인의 게시글만 수정 가능
    - 카테고리는 수정 불가

    ## 권한
    - 인증된 사용자 (본인만)
    """
)
async def update_board(
    board_id: UUID,
    update_data: BoardUpdate,
    current_user: User = Depends(get_current_user),
    db: AsyncSession = Depends(get_db)
):
    """
    게시글 수정 엔드포인트

    Args:
        board_id: 게시글 ID
        update_data: 수정할 데이터
        current_user: 현재 로그인한 사용자
        db: 데이터베이스 세션

    Returns:
        BoardResponse: 수정된 게시글 정보

    Raises:
        HTTPException 403: 본인의 게시글이 아님
        HTTPException 404: 게시글을 찾을 수 없음
    """
    service = BoardService(db)
    board = await service.update_board(board_id, current_user.id, update_data)
    return _map_board_to_response(board)


@router.delete(
    "/{board_id}",
    response_model=BoardResponse,
    summary="게시글 삭제",
    description="""
    게시글을 삭제합니다.

    ## 작동 방식
    - 소프트 삭제 (is_deleted = True)
    - 실제 데이터는 유지됨
    - 목록 조회에서 제외됨

    ## 제약사항
    - 본인의 게시글만 삭제 가능
    - 관리자는 모든 게시글 삭제 가능

    ## 권한
    - 인증된 사용자 (본인 또는 관리자)
    """
)
async def delete_board(
    board_id: UUID,
    current_user: User = Depends(get_current_user),
    db: AsyncSession = Depends(get_db)
):
    """
    게시글 삭제 엔드포인트

    Args:
        board_id: 게시글 ID
        current_user: 현재 로그인한 사용자
        db: 데이터베이스 세션

    Returns:
        BoardResponse: 삭제된 게시글 정보

    Raises:
        HTTPException 403: 본인의 게시글이 아님
        HTTPException 404: 게시글을 찾을 수 없음
    """
    service = BoardService(db)
    board = await service.delete_board(board_id, current_user.id)
    return _map_board_to_response(board)


@router.post(
    "/{board_id}/like",
    response_model=BoardResponse,
    summary="게시글 좋아요",
    description="""
    게시글에 좋아요를 추가합니다.

    ## 작동 방식
    - 좋아요 수 증가
    - 중복 좋아요 방지

    ## 권한
    - 인증된 사용자
    """
)
async def like_board(
    board_id: UUID,
    current_user: User = Depends(get_current_user),
    db: AsyncSession = Depends(get_db)
):
    """
    게시글 좋아요 엔드포인트

    Args:
        board_id: 게시글 ID
        current_user: 현재 로그인한 사용자
        db: 데이터베이스 세션

    Returns:
        BoardResponse: 좋아요가 추가된 게시글 정보

    Raises:
        HTTPException 400: 이미 좋아요를 누름
        HTTPException 404: 게시글을 찾을 수 없음
    """
    service = BoardService(db)
    board = await service.like_board(board_id, current_user.id)
    return _map_board_to_response(board)


@router.delete(
    "/{board_id}/like",
    response_model=BoardResponse,
    summary="게시글 좋아요 취소",
    description="""
    게시글의 좋아요를 취소합니다.

    ## 작동 방식
    - 좋아요 수 감소
    - 좋아요를 누르지 않았으면 에러

    ## 권한
    - 인증된 사용자
    """
)
async def unlike_board(
    board_id: UUID,
    current_user: User = Depends(get_current_user),
    db: AsyncSession = Depends(get_db)
):
    """
    게시글 좋아요 취소 엔드포인트

    Args:
        board_id: 게시글 ID
        current_user: 현재 로그인한 사용자
        db: 데이터베이스 세션

    Returns:
        BoardResponse: 좋아요가 취소된 게시글 정보

    Raises:
        HTTPException 400: 좋아요를 누르지 않음
        HTTPException 404: 게시글을 찾을 수 없음
    """
    service = BoardService(db)
    board = await service.unlike_board(board_id, current_user.id)
    return _map_board_to_response(board)


@router.patch(
    "/{board_id}/pin",
    response_model=BoardResponse,
    summary="게시글 고정/고정 해제",
    description="""
    게시글을 상단에 고정하거나 고정을 해제합니다.

    ## 작동 방식
    - 고정된 게시글은 목록 최상단에 표시
    - 정렬 순서와 관계없이 최상단 유지

    ## 권한
    - 관리자만 가능 (branch_manager, master)
    """
)
async def toggle_pin_board(
    board_id: UUID,
    pin_request: BoardPinRequest,
    current_user: User = Depends(get_current_user),
    db: AsyncSession = Depends(get_db)
):
    """
    게시글 고정/고정 해제 엔드포인트

    Args:
        board_id: 게시글 ID
        pin_request: 고정 요청 데이터
        current_user: 현재 로그인한 관리자
        db: 데이터베이스 세션

    Returns:
        BoardResponse: 수정된 게시글 정보

    Raises:
        HTTPException 403: 관리자 권한 없음
        HTTPException 404: 게시글을 찾을 수 없음
    """
    service = BoardService(db)
    board = await service.toggle_pin(board_id, current_user.id, pin_request.is_pinned)
    return _map_board_to_response(board)


@router.patch(
    "/{board_id}/hide",
    response_model=BoardResponse,
    summary="게시글 숨김/숨김 해제",
    description="""
    게시글을 숨기거나 숨김을 해제합니다.

    ## 작동 방식
    - 숨김 처리된 게시글은 목록에서 제외
    - 부적절한 게시글 관리용

    ## 권한
    - 관리자만 가능 (branch_manager, master)
    """
)
async def toggle_hide_board(
    board_id: UUID,
    hide_request: BoardHideRequest,
    current_user: User = Depends(get_current_user),
    db: AsyncSession = Depends(get_db)
):
    """
    게시글 숨김/숨김 해제 엔드포인트

    Args:
        board_id: 게시글 ID
        hide_request: 숨김 요청 데이터
        current_user: 현재 로그인한 관리자
        db: 데이터베이스 세션

    Returns:
        BoardResponse: 수정된 게시글 정보

    Raises:
        HTTPException 403: 관리자 권한 없음
        HTTPException 404: 게시글을 찾을 수 없음
    """
    service = BoardService(db)
    board = await service.toggle_hide(board_id, current_user.id, hide_request.is_hidden)
    return _map_board_to_response(board)


# ============================================
# 댓글 API
# ============================================

@router.get(
    "/{board_id}/comments",
    response_model=list[CommentResponse],
    summary="댓글 목록 조회",
    description="""
    게시글의 댓글 목록을 조회합니다.

    ## 응답 구조
    - 계층형 구조 (최상위 댓글 + 대댓글)
    - 최상위 댓글만 반환, 대댓글은 replies에 포함
    - 삭제된 댓글은 "삭제된 댓글입니다"로 표시

    ## 권한
    - 인증 불필요 (공개 API)
    """
)
async def get_board_comments(
    board_id: UUID,
    db: AsyncSession = Depends(get_db)
):
    """
    댓글 목록 조회 엔드포인트

    Args:
        board_id: 게시글 ID
        db: 데이터베이스 세션

    Returns:
        List[CommentResponse]: 댓글 목록 (계층형)
    """
    service = BoardService(db)
    comments = await service.get_comments(board_id)
    return [_map_comment_to_response(comment) for comment in comments]


@router.post(
    "/{board_id}/comments",
    response_model=CommentResponse,
    status_code=status.HTTP_201_CREATED,
    summary="댓글 작성",
    description="""
    게시글에 댓글을 작성합니다.

    ## 기능
    - 일반 댓글 작성 (parent_id = None)
    - 대댓글 작성 (parent_id 지정)

    ## 제약사항
    - 내용: 2-1000자

    ## 권한
    - 인증된 사용자
    """
)
async def create_comment(
    board_id: UUID,
    comment_data: CommentCreate,
    current_user: User = Depends(get_current_user),
    db: AsyncSession = Depends(get_db)
):
    """
    댓글 작성 엔드포인트

    Args:
        board_id: 게시글 ID
        comment_data: 댓글 작성 데이터
        current_user: 현재 로그인한 사용자
        db: 데이터베이스 세션

    Returns:
        CommentResponse: 생성된 댓글 정보

    Raises:
        HTTPException 404: 게시글 또는 부모 댓글을 찾을 수 없음
    """
    service = BoardService(db)
    comment = await service.create_comment(board_id, current_user.id, comment_data)
    return _map_comment_to_response(comment, include_replies=False)


@router.patch(
    "/comments/{comment_id}",
    response_model=CommentResponse,
    summary="댓글 수정",
    description="""
    댓글을 수정합니다.

    ## 제약사항
    - 본인의 댓글만 수정 가능

    ## 권한
    - 인증된 사용자 (본인만)
    """
)
async def update_comment(
    comment_id: UUID,
    update_data: CommentUpdate,
    current_user: User = Depends(get_current_user),
    db: AsyncSession = Depends(get_db)
):
    """
    댓글 수정 엔드포인트

    Args:
        comment_id: 댓글 ID
        update_data: 수정할 데이터
        current_user: 현재 로그인한 사용자
        db: 데이터베이스 세션

    Returns:
        CommentResponse: 수정된 댓글 정보

    Raises:
        HTTPException 403: 본인의 댓글이 아님
        HTTPException 404: 댓글을 찾을 수 없음
    """
    service = BoardService(db)
    comment = await service.update_comment(comment_id, current_user.id, update_data)
    return _map_comment_to_response(comment, include_replies=False)


@router.delete(
    "/comments/{comment_id}",
    response_model=CommentResponse,
    summary="댓글 삭제",
    description="""
    댓글을 삭제합니다.

    ## 작동 방식
    - 소프트 삭제 (is_deleted = True)
    - 내용이 "삭제된 댓글입니다"로 변경
    - 대댓글이 있는 경우 구조 유지

    ## 제약사항
    - 본인의 댓글만 삭제 가능
    - 관리자는 모든 댓글 삭제 가능

    ## 권한
    - 인증된 사용자 (본인 또는 관리자)
    """
)
async def delete_comment(
    comment_id: UUID,
    current_user: User = Depends(get_current_user),
    db: AsyncSession = Depends(get_db)
):
    """
    댓글 삭제 엔드포인트

    Args:
        comment_id: 댓글 ID
        current_user: 현재 로그인한 사용자
        db: 데이터베이스 세션

    Returns:
        CommentResponse: 삭제된 댓글 정보

    Raises:
        HTTPException 403: 본인의 댓글이 아님
        HTTPException 404: 댓글을 찾을 수 없음
    """
    service = BoardService(db)
    comment = await service.delete_comment(comment_id, current_user.id)
    return _map_comment_to_response(comment, include_replies=False)
