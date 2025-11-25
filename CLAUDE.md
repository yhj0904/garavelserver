# CLAUDE.md

This file provides guidance to Claude Code (claude.ai/code) when working with code in this repository.

## Project Overview

**Garavel Server** is an AI-powered FastAPI web application featuring:
- AI CAPTCHA (OCR, image segmentation, NLP challenges)
- Image AI services (nail AR with MediaPipe, delivery volume estimation with YOLOv8+MiDaS)
- LLM chatbot with function calling for natural language reservations
- Multi-tenant reservation system with role-based access control

**Tech Stack**: FastAPI 0.121.3, Python 3.13, PostgreSQL 16 (pgvector), Redis, SQLAlchemy 2.0 async, Celery, PyTorch, OpenAI GPT-4o

## Implementation Progress Tracking

**IMPORTANT**: This project follows a detailed step-by-step implementation guide documented in `ARCHITECTURE.md` (starting at line ~3945 "단계별 구현 가이드").

### Current Implementation Status

When Claude Code starts a new session, you MUST:
1. Read `ARCHITECTURE.md` to understand the full system architecture
2. Check the "Implementation Status" section below to see what's completed
3. Automatically continue from the next pending step without asking the user

**Completed Steps:**
- ✅ Step 1: Project Structure (directories, requirements.txt, .env.example, .gitignore, README.md)
- ✅ Step 2: Docker Development Environment (Dockerfile, docker-compose.yml, PostgreSQL, Redis, MinIO)
- ✅ Step 3: FastAPI + ORM Setup (config.py, database.py, redis.py, main.py, User/Branch/Staff/Booking models)
- ✅ Step 4: Authentication System (JWT, security.py, auth service/router, User CRUD)
- ✅ Step 4.5: Booking System API (2025-01-24 완료)
  - Models: User, Branch, Staff, Booking, Review, Favorite, Notification, Inventory
  - Schemas: BookingCreate, BookingUpdate, BookingResponse, BookingListResponse
  - Service: BookingService with full CRUD + availability check
  - Router: 6 endpoints (create, list, detail, update, cancel, check availability)
  - Features: 예약 충돌 검사, 자동 가격 계산, 페이지네이션, 권한 제어

**Current Step:**
- ⏳ Step 5: Branch/Staff API Implementation (지점 조회, 직원 목록)

**Pending Steps:**
- ⏸️ Step 6: AI CAPTCHA Implementation
- ⏸️ Step 7: Image AI Services (Nail AR, Box Volume)
- ⏸️ Step 8: LLM Chatbot with Function Calling
- ⏸️ Step 9: Admin Dashboard & Notifications

### How to Update Progress

After completing a step, you MUST update BOTH documents:

**1. Update CLAUDE.md (this file):**
- Move the completed step to "Completed Steps" with ✅
- Update "Current Step" to the next pending step with ⏳

**2. Update ARCHITECTURE.md:**
- Navigate to the "단계별 구현 가이드" section (line ~3945)
- Find the corresponding step and mark it with "✅ 완료" at the beginning
- Add implementation notes if there were any deviations or important decisions
- Example format:
  ```
  ### ✅ 완료 - Step 1: 프로젝트 구조 생성
  (2025-01-24 완료)
  - Created all directories
  - Added requirements.txt with exact versions
  - Notes: Used pgvector/pgvector:pg16 for PostgreSQL
  ```

This dual-update system ensures:
- CLAUDE.md tracks high-level progress for quick reference
- ARCHITECTURE.md maintains detailed implementation history with context

### Implementation Guidelines

When implementing each step:
- Follow the exact code examples in `ARCHITECTURE.md`
- Use async/await patterns for all database operations
- Implement proper error handling and logging
- Add Slack notifications for critical events
- Write tests alongside implementation
- **ALWAYS update both CLAUDE.md and ARCHITECTURE.md after completing a step**

## Development Setup

### Virtual Environment
The project uses a Python virtual environment located in `.venv/`:
```bash
# Activate virtual environment
source .venv/bin/activate

# Deactivate when done
deactivate
```

### Dependencies
Key dependencies (managed via pip):
- fastapi (0.121.3) - Web framework
- uvicorn (0.38.0) - ASGI server
- pydantic (2.12.4) - Data validation

Install dependencies:
```bash
pip install fastapi uvicorn pydantic
```

## Running the Application

### Current Setup (Hybrid Architecture)
The project uses a hybrid development setup:
- **FastAPI**: Runs locally via uvicorn (auto-reload enabled)
- **Infrastructure**: Runs in Docker containers
  - PostgreSQL 16 with pgvector (port 5432)
  - Redis 7 (port 6379)
  - MinIO (ports 9000-9001)

### Start Infrastructure
```bash
# Start Docker services
docker-compose up -d

# Check services are running
docker-compose ps
```

### Start Development Server
```bash
# Activate virtual environment
source .venv/bin/activate

# Run FastAPI with auto-reload
uvicorn main:app --reload --host 0.0.0.0 --port 8000
```

### Access Points
- **API Server**: http://localhost:8000
- **API Documentation**: http://localhost:8000/docs (Swagger UI)
- **Alternative Docs**: http://localhost:8000/redoc
- **MinIO Console**: http://localhost:9001 (admin/minioadmin)

### Environment Configuration
Current `.env` setup for local development:
```bash
ENV=development
DEBUG=True
HOST=0.0.0.0
PORT=8000

# PostgreSQL (Docker)
POSTGRES_SERVER=localhost
POSTGRES_PORT=5432
POSTGRES_USER=garavel
POSTGRES_PASSWORD=garavel123
POSTGRES_DB=garavel

# Redis (Docker)
REDIS_HOST=localhost
REDIS_PORT=6379

# JWT
SECRET_KEY=your-secret-key-here
ACCESS_TOKEN_EXPIRE_MINUTES=30
REFRESH_TOKEN_EXPIRE_DAYS=7
```

## Testing

### Manual Testing
The project includes `test_main.http` for manual API testing with HTTP client tools (e.g., IntelliJ IDEA HTTP Client, REST Client for VS Code).

Available endpoints:
- `GET /` - Root endpoint, returns `{"message": "Hello World"}`
- `GET /hello/{name}` - Parameterized greeting endpoint

### Running Tests
Currently no automated test framework is configured. To add pytest:
```bash
pip install pytest pytest-asyncio httpx
pytest
```

## Code Architecture

### Main Application (main.py:1-14)
- Single-file FastAPI application
- Uses async/await for endpoint handlers
- FastAPI instance created as `app` variable
- All routes defined using decorators (`@app.get()`, etc.)

### Project Structure
```
garavelserver/
├── .venv/                          # Python virtual environment
├── main.py                         # Main FastAPI application with lifespan events
├── .env                            # Environment variables (local dev)
├── docker-compose.yml              # PostgreSQL, Redis, MinIO containers
├── requirements.txt                # Python dependencies
├── ARCHITECTURE.md                 # Full system architecture & implementation guide
├── CLAUDE.md                       # This file - Claude Code guidance
├── README.md                       # Project documentation
│
├── app/
│   ├── __init__.py
│   ├── api/
│   │   └── v1/
│   │       ├── __init__.py
│   │       ├── auth.py             # ✅ Authentication endpoints
│   │       └── booking.py          # ✅ Booking CRUD endpoints
│   │
│   ├── core/
│   │   ├── __init__.py
│   │   ├── config.py               # ✅ Settings (Pydantic Settings)
│   │   ├── database.py             # ✅ SQLAlchemy async engine & session
│   │   ├── redis.py                # ✅ Redis connection manager
│   │   └── security.py             # ✅ JWT, password hashing
│   │
│   ├── models/
│   │   ├── __init__.py             # ✅ All models exported
│   │   ├── base.py                 # ✅ Base model, mixins
│   │   ├── user.py                 # ✅ User model with roles
│   │   ├── branch.py               # ✅ Branch model
│   │   ├── staff.py                # ✅ Staff model
│   │   └── booking.py              # ✅ Booking + related models
│   │
│   ├── schemas/
│   │   ├── __init__.py
│   │   ├── user.py                 # ✅ User request/response schemas
│   │   ├── auth.py                 # ✅ Login, register, token schemas
│   │   └── booking.py              # ✅ Booking schemas with validation
│   │
│   └── services/
│       ├── __init__.py
│       ├── auth.py                 # ✅ Authentication business logic
│       └── booking.py              # ✅ Booking business logic
│
└── alembic/                        # Database migrations (to be created)
```

## Implemented API Endpoints

### Authentication (`/api/v1/auth`) - ✅ Completed
- `POST /api/v1/auth/register` - User registration
- `POST /api/v1/auth/login` - User login (returns access + refresh tokens)
- `POST /api/v1/auth/refresh` - Refresh access token
- `GET /api/v1/auth/me` - Get current user profile

### Booking (`/api/v1/bookings`) - ✅ Completed
- `POST /api/v1/bookings` - Create new booking
  - Validates branch/staff existence
  - Checks time slot availability
  - Calculates price automatically
- `GET /api/v1/bookings` - List user's bookings
  - Pagination (page, size)
  - Status filter (PENDING, CONFIRMED, CANCELLED, etc.)
- `GET /api/v1/bookings/{id}` - Get booking details
- `PATCH /api/v1/bookings/{id}` - Update booking
  - Re-validates availability on time change
  - Prevents updates on CANCELLED/COMPLETED bookings
- `DELETE /api/v1/bookings/{id}` - Cancel booking
  - Soft delete (changes status to CANCELLED)
- `GET /api/v1/bookings/availability/check` - Check availability
  - Query params: branch_id, scheduled_at, duration_minutes, staff_id (optional)

### Pending Implementation
- Branch API - List/detail branches
- Staff API - List staff by branch
- Admin API - Manage bookings, users

## Development Workflow

When adding new endpoints:
1. Create Pydantic schemas in `app/schemas/`
2. Implement business logic in `app/services/`
3. Create API router in `app/api/v1/`
4. Register router in `main.py`
5. Test via `/docs` (Swagger UI)
6. Follow async/await pattern for all database operations

## API Documentation Standards

### Swagger/OpenAPI Documentation
Every API endpoint MUST include comprehensive Swagger documentation:

```python
@app.post(
    "/api/v1/bookings",
    response_model=BookingResponse,
    status_code=status.HTTP_201_CREATED,
    summary="예약 생성",
    description="새로운 예약을 생성합니다. 사용자 인증이 필요하며, 선택한 시간대가 가능한지 검증합니다.",
    response_description="생성된 예약 정보",
    responses={
        201: {
            "description": "예약 생성 성공",
            "content": {
                "application/json": {
                    "example": {
                        "id": "550e8400-e29b-41d4-a716-446655440000",
                        "booking_number": "B20250115001",
                        "status": "confirmed"
                    }
                }
            }
        },
        400: {"description": "잘못된 요청 (유효하지 않은 시간대 등)"},
        401: {"description": "인증되지 않은 사용자"},
        409: {"description": "시간대 충돌"}
    },
    tags=["bookings"]
)
async def create_booking(
    booking_data: BookingCreateRequest,
    current_user: User = Depends(get_current_user),
    db: AsyncSession = Depends(get_db)
) -> BookingResponse:
    """
    예약을 생성합니다.

    Args:
        booking_data: 예약 생성 요청 데이터
        current_user: 현재 인증된 사용자
        db: 데이터베이스 세션

    Returns:
        BookingResponse: 생성된 예약 정보

    Raises:
        HTTPException: 400 (잘못된 요청), 401 (미인증), 409 (시간대 충돌)
    """
    # Implementation...
```

### Pydantic Model Documentation
All request/response models MUST include field descriptions:

```python
class BookingCreateRequest(BaseModel):
    """예약 생성 요청 모델"""

    branch_id: UUID = Field(..., description="지점 ID")
    service_type: str = Field(..., description="서비스 타입 (nail_art, gel_nail 등)")
    scheduled_date: str = Field(
        ...,
        description="예약 날짜 (YYYY-MM-DD)",
        example="2025-01-20",
        regex="^\d{4}-\d{2}-\d{2}$"
    )
    scheduled_time: str = Field(
        ...,
        description="예약 시간 (HH:MM)",
        example="14:00",
        regex="^([01]\d|2[0-3]):([0-5]\d)$"
    )
    staff_id: Optional[UUID] = Field(None, description="직원 ID (선택사항)")
    customer_requests: Optional[str] = Field(
        None,
        description="고객 요청사항",
        max_length=500
    )

    class Config:
        schema_extra = {
            "example": {
                "branch_id": "550e8400-e29b-41d4-a716-446655440000",
                "service_type": "nail_art",
                "scheduled_date": "2025-01-20",
                "scheduled_time": "14:00",
                "staff_id": None,
                "customer_requests": "빨간색 젤네일 원합니다"
            }
        }
```

## Code Documentation Standards

### Function/Method Documentation
Every function and method MUST include comprehensive docstrings:

```python
async def get_available_slots(
    branch_id: UUID,
    date: str,
    service_type: str,
    db: AsyncSession
) -> List[TimeSlot]:
    """
    특정 지점의 예약 가능한 시간대를 조회합니다.

    이 함수는 지점의 영업시간, 직원 스케줄, 기존 예약을 고려하여
    예약 가능한 시간대를 계산합니다.

    Args:
        branch_id: 지점 ID
        date: 조회할 날짜 (YYYY-MM-DD 형식)
        service_type: 서비스 타입
        db: 데이터베이스 세션

    Returns:
        List[TimeSlot]: 예약 가능한 시간대 리스트

    Raises:
        ValueError: 잘못된 날짜 형식
        BranchNotFoundError: 지점을 찾을 수 없음

    Example:
        >>> slots = await get_available_slots(
        ...     branch_id=UUID("550e8400..."),
        ...     date="2025-01-20",
        ...     service_type="nail_art",
        ...     db=session
        ... )
        >>> print(slots[0].time)
        "09:00"
    """
    # Implementation...
```

### Class Documentation
Every class MUST include class-level docstrings:

```python
class BookingService:
    """
    예약 관련 비즈니스 로직을 처리하는 서비스 클래스

    이 클래스는 예약 생성, 수정, 취소 등의 복잡한 비즈니스 로직을
    처리하며, 트랜잭션 관리와 알림 발송을 담당합니다.

    Attributes:
        db: 데이터베이스 세션
        redis: Redis 클라이언트
        notification_service: 알림 서비스

    Example:
        >>> service = BookingService(db, redis, notification_service)
        >>> booking = await service.create_booking(data, user)
    """

    def __init__(self, db: AsyncSession, redis: Redis, notification_service: NotificationService):
        """
        BookingService 초기화

        Args:
            db: 데이터베이스 세션
            redis: Redis 클라이언트
            notification_service: 알림 서비스
        """
        self.db = db
        self.redis = redis
        self.notification_service = notification_service
```

### Inline Comments
복잡한 로직에는 반드시 한글 주석을 추가:

```python
async def calculate_price(booking: Booking) -> float:
    """가격 계산 로직"""

    # 기본 서비스 가격 조회
    base_price = await get_service_price(booking.service_type)

    # 주말/공휴일 할증 적용 (토/일 10% 할증)
    if booking.scheduled_date.weekday() in [5, 6]:
        base_price *= 1.1

    # 회원 등급별 할인 적용
    discount_rate = MEMBERSHIP_DISCOUNTS.get(booking.user.membership_level, 0)
    discounted_price = base_price * (1 - discount_rate)

    # 프로모션 코드 적용 (있는 경우)
    if booking.promo_code:
        promo_discount = await validate_promo_code(booking.promo_code)
        discounted_price *= (1 - promo_discount)

    # 최종 가격 반올림 (100원 단위)
    final_price = round(discounted_price / 100) * 100

    return final_price
```

### Error Documentation
에러 처리 시 명확한 에러 메시지와 로깅:

```python
class BookingError(Exception):
    """예약 관련 기본 예외 클래스"""
    pass

class TimeSlotConflictError(BookingError):
    """예약 시간대 충돌 예외"""

    def __init__(self, slot_time: str, staff_name: str):
        self.slot_time = slot_time
        self.staff_name = staff_name
        super().__init__(
            f"시간대 충돌: {slot_time}에 {staff_name} 직원이 이미 예약되어 있습니다"
        )

# 사용 예시
try:
    await booking_service.create_booking(data)
except TimeSlotConflictError as e:
    logger.error(f"예약 실패: {e}")
    raise HTTPException(
        status_code=409,
        detail={
            "error": "TIME_SLOT_CONFLICT",
            "message": str(e),
            "slot_time": e.slot_time,
            "staff_name": e.staff_name
        }
    )
```

## Documentation Checklist

모든 API 구현 시 다음 항목을 확인:

- [ ] **Swagger Documentation**
  - [ ] Summary와 description 작성
  - [ ] 모든 response status code 문서화
  - [ ] Request/Response 예시 포함
  - [ ] Tags 설정

- [ ] **Code Documentation**
  - [ ] 함수/메서드 docstring (Args, Returns, Raises, Example)
  - [ ] 클래스 docstring
  - [ ] 복잡한 로직에 한글 주석
  - [ ] 상수/설정값에 대한 설명

- [ ] **Model Documentation**
  - [ ] 모든 필드에 description
  - [ ] Field validation 규칙 명시
  - [ ] Config.schema_extra에 예시 포함

- [ ] **Error Documentation**
  - [ ] Custom exception 클래스 문서화
  - [ ] 에러 메시지 한글화
  - [ ] 에러 로깅 구현
