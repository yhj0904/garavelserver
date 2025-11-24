# 🏗️ Garavel Server - 전체 시스템 아키텍처 문서

## 📋 목차
1. [프로젝트 개요](#프로젝트-개요)
2. [시스템 아키텍처](#시스템-아키텍처)
3. [기술 스택](#기술-스택)
4. [데이터베이스 선택: MySQL vs PostgreSQL](#데이터베이스-선택-mysql-vs-postgresql)
5. [FastAPI ORM 전략](#fastapi-orm-전략)
6. [데이터베이스 설계](#데이터베이스-설계)
7. [AI 서비스 상세 설계](#ai-서비스-상세-설계)
8. [API 설계](#api-설계)
9. [외부 서비스 통합](#외부-서비스-통합)
10. [프로젝트 구조](#프로젝트-구조)
11. [배포 아키텍처](#배포-아키텍처)
12. [CI/CD 파이프라인](#cicd-파이프라인)
13. [부하 테스트 (k6)](#부하-테스트-k6)
14. [보안 전략](#보안-전략)
15. [개발 로드맵](#개발-로드맵)

---

## 프로젝트 개요

### 핵심 목표
AI 기반 CAPTCHA, 이미지 세그멘테이션, LLM 챗봇을 활용한 예약 시스템 플랫폼

### 주요 기능
1. **AI CAPTCHA**: OCR, 이미지 세그멘테이션, NLP 기반 멀티스텝 인증
2. **이미지 AI**: 네일 AR, 배차 부피/무게 추정
3. **LLM 챗봇**: Function calling 기반 자연어 예약 시스템
4. **예약 시스템**: 사용자/마스터/지점 관리자용 멀티테넌트 시스템

---

## 시스템 아키텍처

### 1. 전체 시스템 구조

```
┌─────────────────────────────────────────────────────────────────┐
│                         Client Layer                             │
│  ┌──────────────┐  ┌──────────────┐  ┌──────────────┐          │
│  │  User Web    │  │  Admin Web   │  │  Branch Web  │          │
│  │  (React/Vue) │  │  (React/Vue) │  │  (React/Vue) │          │
│  └──────────────┘  └──────────────┘  └──────────────┘          │
└────────────────────────────┬────────────────────────────────────┘
                             │ HTTPS/WebSocket
┌────────────────────────────┴────────────────────────────────────┐
│                      API Gateway Layer                           │
│                    (FastAPI + Nginx)                             │
│  ┌────────────────────────────────────────────────────────────┐ │
│  │  Rate Limiting │ JWT Auth │ CORS │ Request Logging         │ │
│  └────────────────────────────────────────────────────────────┘ │
└────────────────────────────┬────────────────────────────────────┘
                             │
┌────────────────────────────┴────────────────────────────────────┐
│                    Application Layer (FastAPI)                   │
├──────────────┬───────────────┬───────────────┬──────────────────┤
│  예약 서비스  │ AI CAPTCHA    │ 이미지 AI     │ LLM 챗봇 서비스  │
│              │   서비스       │   서비스      │                  │
│ ┌──────────┐ │ ┌───────────┐ │ ┌───────────┐ │ ┌─────────────┐ │
│ │Booking   │ │ │OCR        │ │ │Nail AR    │ │ │Intent       │ │
│ │Management│ │ │Challenge  │ │ │Segmenter  │ │ │Parser       │ │
│ ├──────────┤ │ ├───────────┤ │ ├───────────┤ │ ├─────────────┤ │
│ │User      │ │ │Segment    │ │ │Volume     │ │ │Function     │ │
│ │Management│ │ │Challenge  │ │ │Estimator  │ │ │Registry     │ │
│ ├──────────┤ │ ├───────────┤ │ ├───────────┤ │ ├─────────────┤ │
│ │Branch    │ │ │NLP        │ │ │Model      │ │ │Context      │ │
│ │Management│ │ │Challenge  │ │ │Manager    │ │ │Manager      │ │
│ ├──────────┤ │ ├───────────┤ │ └───────────┘ │ └─────────────┘ │
│ │Payment   │ │ │Session    │ │               │                  │
│ │Service   │ │ │Manager    │ │               │                  │
│ └──────────┘ │ └───────────┘ │               │                  │
└──────────────┴───────────────┴───────────────┴──────────────────┘
                             │
┌────────────────────────────┴────────────────────────────────────┐
│                      Data Layer                                  │
├──────────────┬───────────────┬───────────────┬──────────────────┤
│  PostgreSQL  │  Redis Cache  │  S3/Minio     │  Vector DB       │
│              │               │  (File Store) │  (Qdrant/Chroma) │
│  - Users     │  - Sessions   │  - Images     │  - Embeddings    │
│  - Bookings  │  - CAPTCHA    │  - ML Models  │  - Chat History  │
│  - Branches  │  - Rate Limit │  - Documents  │                  │
│  - Reviews   │  - Cache      │               │                  │
└──────────────┴───────────────┴───────────────┴──────────────────┘
                             │
┌────────────────────────────┴────────────────────────────────────┐
│                   Background Job Layer                           │
│                   (Celery + Redis Queue)                         │
│  ┌────────────────────────────────────────────────────────────┐ │
│  │  Image Processing │ Email/SMS │ ML Inference │ Report Gen  │ │
│  └────────────────────────────────────────────────────────────┘ │
└──────────────────────────────────────────────────────────────────┘
```

### 2. 마이크로서비스 간 통신 패턴

```
┌─────────────┐      REST API      ┌─────────────┐
│   Client    │ ──────────────────▶ │ API Gateway │
└─────────────┘                     └──────┬──────┘
                                           │
                    ┌──────────────────────┼──────────────────────┐
                    │                      │                      │
              ┌─────▼─────┐         ┌─────▼─────┐         ┌─────▼─────┐
              │  Booking  │         │    AI     │         │    LLM    │
              │  Service  │         │  Service  │         │  Service  │
              └─────┬─────┘         └─────┬─────┘         └─────┬─────┘
                    │                     │                     │
                    │     Async Queue     │                     │
                    │◀──────────────────▶│                     │
                    │                     │                     │
                    └─────────────────────┴─────────────────────┘
                                          │
                                    ┌─────▼─────┐
                                    │   Redis   │
                                    │   Queue   │
                                    └───────────┘
```

---

## 기술 스택

### Backend Core
```yaml
Framework: FastAPI 0.121.3
Runtime: Python 3.13
ASGI Server: Uvicorn 0.38.0
ORM: SQLAlchemy 2.0.36
Migration: Alembic 1.14.0
Validation: Pydantic 2.12.4
```

### Database & Cache
```yaml
Primary DB: PostgreSQL 16
  - Extensions: pgvector, postgis
Cache: Redis 7.2
  - Use Cases: Session, Rate Limiting, Cache, Queue
Vector DB: Qdrant 1.7
  - Purpose: LLM Embeddings, Semantic Search
File Storage: MinIO / AWS S3
  - Purpose: Images, ML Models, Documents
```

### AI/ML Stack
```yaml
Deep Learning:
  - PyTorch: 2.5.1
  - TorchVision: 0.20.1

Computer Vision:
  - YOLOv8 (ultralytics): 8.3.63
  - OpenCV: 4.10.0
  - Pillow: 11.1.0
  - MediaPipe: 0.10.9

OCR:
  - EasyOCR: 1.7.2
  - PaddleOCR: 2.7.3
  - Tesseract: 5.3.3

Segmentation:
  - SAM (Segment Anything Model)
  - Detectron2: 0.6
  - U-Net (custom)

Depth Estimation:
  - MiDaS: 3.1
  - DPT (Dense Prediction Transformer)

LLM & NLP:
  - Transformers: 4.48.2
  - OpenAI SDK: 1.59.5
  - Anthropic SDK: 0.43.3
  - LangChain: 0.1.0
  - Sentence Transformers: 2.3.1
```

### Background Jobs
```yaml
Queue: Celery 5.4.0
Broker: Redis
Worker Pools: gevent / threads
Monitoring: Flower
```

### Authentication & Security
```yaml
JWT: python-jose 3.3.0
OAuth2: authlib 1.3.0
Password Hashing: passlib + bcrypt
CAPTCHA: custom AI-based
Rate Limiting: slowapi 0.1.9
```

### DevOps & Monitoring
```yaml
Containerization: Docker + Docker Compose
Orchestration: Kubernetes (Optional)
Reverse Proxy: Nginx
Monitoring: Prometheus + Grafana
Logging: ELK Stack (Elasticsearch, Logstash, Kibana)
APM: Sentry
```

---

## 데이터베이스 선택: MySQL vs PostgreSQL

### 🔍 비교 분석

이 프로젝트에서는 **PostgreSQL**을 권장합니다. 주요 이유:

| 항목 | PostgreSQL ✅ | MySQL |
|------|-------------|-------|
| **JSON 지원** | JSONB (바이너리, 인덱싱 가능) | JSON (텍스트, 느림) |
| **Vector 검색** | pgvector 확장 (LLM 임베딩) | ❌ 없음 |
| **전문 검색** | 내장 Full-text search | 기본 기능만 제공 |
| **복잡한 쿼리** | Window function, CTE 우수 | 제한적 |
| **확장성** | PostGIS (지도), pgvector | 제한적 |
| **트랜잭션** | ACID 완벽 지원 | InnoDB만 지원 |
| **동시성** | MVCC (읽기 잠금 없음) | 행 잠금 (경합 발생) |
| **라이선스** | PostgreSQL License (MIT 유사) | GPL (상업용 주의) |

### 📊 본 프로젝트에서 PostgreSQL이 필수인 이유

#### 1. **pgvector: LLM 임베딩 검색**
```sql
-- 챗봇 대화 히스토리를 벡터로 저장하고 유사도 검색
CREATE TABLE chat_messages (
    id UUID PRIMARY KEY,
    message TEXT,
    embedding vector(1536),  -- OpenAI embedding
    ...
);

-- 유사한 대화 찾기 (의미 기반 검색)
SELECT message,
       1 - (embedding <=> '[0.1, 0.2, ...]'::vector) as similarity
FROM chat_messages
ORDER BY embedding <=> '[0.1, 0.2, ...]'::vector
LIMIT 5;
```
**MySQL에서는 불가능!**

#### 2. **JSONB: AI 결과 저장**
```sql
-- 예약 메타데이터에 AI 처리 결과 저장
CREATE TABLE bookings (
    id UUID,
    metadata JSONB  -- {nail_design_id, volume_estimate, ai_confidence, etc.}
);

-- JSONB 인덱스로 빠른 검색
CREATE INDEX idx_metadata_gin ON bookings USING GIN (metadata);

-- JSON 쿼리
SELECT * FROM bookings
WHERE metadata @> '{"nail_design_id": "design_123"}';
```
MySQL JSON은 인덱싱이 느리고 제한적입니다.

#### 3. **PostGIS: 지점 위치 기반 검색**
```sql
-- 지점 테이블에 위치 정보
CREATE TABLE branches (
    id UUID,
    name VARCHAR(100),
    location GEOGRAPHY(POINT, 4326)  -- 위도, 경도
);

-- 내 위치에서 5km 이내 지점 찾기
SELECT name,
       ST_Distance(location, ST_MakePoint(127.0, 37.5)::geography) / 1000 as distance_km
FROM branches
WHERE ST_DWithin(location, ST_MakePoint(127.0, 37.5)::geography, 5000)
ORDER BY distance_km;
```

### ✅ 최종 결정: PostgreSQL 16 + 확장

```yaml
Database: PostgreSQL 16
Extensions:
  - pgvector: LLM 임베딩 벡터 검색
  - PostGIS: 지리 정보 (지점 검색)
  - pg_trgm: 텍스트 유사도 검색 (한글 검색)
  - uuid-ossp: UUID 생성

Docker Image: pgvector/pgvector:pg16
```

### 🔄 MySQL을 선택할 경우

만약 MySQL을 사용해야 한다면:
- **버전**: MySQL 8.0 이상
- **제약사항**:
  - LLM 임베딩은 별도 Vector DB (Qdrant/Milvus) 필수
  - 지도 검색은 수동 계산 또는 Elasticsearch 연동
  - JSON 쿼리 성능 저하 (캐싱 필수)
- **ORM 설정** 변경:
  ```python
  # app/core/database.py
  DATABASE_URL = "mysql+aiomysql://user:pass@localhost/garavel"
  ```

**결론**: PostgreSQL 강력 권장 ✅

---

## FastAPI ORM 전략

### 🎯 ORM은 필수입니다!

FastAPI에서 **ORM을 사용하지 않으면** 다음 문제가 발생합니다:
- SQL 인젝션 취약점
- 코드 중복 (반복적인 SQL 작성)
- 타입 안정성 부족
- 마이그레이션 관리 불가
- 테스트 어려움

### 📦 선택된 ORM 스택

```yaml
ORM: SQLAlchemy 2.0.36 (async)
  - 장점: 가장 성숙한 Python ORM, async 지원
  - 패턴: Declarative Base + async Session

Migration: Alembic 1.14.0
  - 자동 마이그레이션 생성
  - 버전 관리

Validation: Pydantic 2.12.4
  - Request/Response 검증
  - ORM 모델과 분리
```

### 🏗️ ORM 아키텍처

```
┌─────────────────────────────────────────────┐
│         FastAPI Endpoint (API Layer)        │
│  - 요청 검증 (Pydantic Schema)               │
│  - 응답 직렬화                               │
└─────────────────┬───────────────────────────┘
                  │
                  ▼
┌─────────────────────────────────────────────┐
│      Service Layer (비즈니스 로직)           │
│  - booking_service.py                       │
│  - user_service.py                          │
└─────────────────┬───────────────────────────┘
                  │
                  ▼
┌─────────────────────────────────────────────┐
│    Repository Layer (데이터 접근) [선택사항] │
│  - booking_repository.py                    │
└─────────────────┬───────────────────────────┘
                  │
                  ▼
┌─────────────────────────────────────────────┐
│      ORM Models (SQLAlchemy)                │
│  - app/models/booking.py                    │
│  - app/models/user.py                       │
└─────────────────┬───────────────────────────┘
                  │
                  ▼
┌─────────────────────────────────────────────┐
│         PostgreSQL Database                 │
└─────────────────────────────────────────────┘
```

### 💻 구현 예시

#### 1. ORM 모델 정의
```python
# app/models/booking.py
from sqlalchemy import Column, String, DateTime, Numeric, ForeignKey, Enum
from sqlalchemy.dialects.postgresql import UUID, JSONB
from sqlalchemy.orm import relationship
from app.models.base import Base
import uuid
import enum

class BookingStatus(str, enum.Enum):
    PENDING = "pending"
    CONFIRMED = "confirmed"
    COMPLETED = "completed"
    CANCELLED = "cancelled"

class Booking(Base):
    __tablename__ = "bookings"

    id = Column(UUID(as_uuid=True), primary_key=True, default=uuid.uuid4)
    user_id = Column(UUID(as_uuid=True), ForeignKey("users.id"), nullable=False)
    branch_id = Column(UUID(as_uuid=True), ForeignKey("branches.id"), nullable=False)

    service_type = Column(String(50), nullable=False)
    scheduled_at = Column(DateTime(timezone=True), nullable=False)
    duration_minutes = Column(Integer, nullable=False)

    status = Column(Enum(BookingStatus), default=BookingStatus.PENDING)
    price = Column(Numeric(10, 2), nullable=False)

    # AI 결과 저장 (JSONB)
    metadata = Column(JSONB, default={})

    created_at = Column(DateTime(timezone=True), server_default=func.now())
    updated_at = Column(DateTime(timezone=True), onupdate=func.now())

    # Relationships
    user = relationship("User", back_populates="bookings")
    branch = relationship("Branch", back_populates="bookings")

    __table_args__ = (
        Index('idx_bookings_user', 'user_id'),
        Index('idx_bookings_scheduled', 'scheduled_at'),
    )
```

#### 2. Pydantic 스키마 (Request/Response)
```python
# app/schemas/booking.py
from pydantic import BaseModel, Field, validator
from datetime import datetime
from uuid import UUID

class BookingCreate(BaseModel):
    """예약 생성 요청"""
    branch_id: UUID
    service_type: str = Field(..., regex="^(nail|delivery)$")
    scheduled_at: datetime
    staff_id: UUID | None = None
    metadata: dict = {}

    @validator('scheduled_at')
    def validate_future_date(cls, v):
        if v < datetime.utcnow():
            raise ValueError('예약 시간은 현재보다 미래여야 합니다')
        return v

class BookingResponse(BaseModel):
    """예약 응답"""
    id: UUID
    user_id: UUID
    branch_name: str
    service_type: str
    scheduled_at: datetime
    status: str
    price: float
    created_at: datetime

    class Config:
        from_attributes = True  # SQLAlchemy 모델 → Pydantic 변환
```

#### 3. Service Layer
```python
# app/services/booking_service.py
from sqlalchemy.ext.asyncio import AsyncSession
from sqlalchemy import select
from app.models.booking import Booking
from app.schemas.booking import BookingCreate

class BookingService:
    def __init__(self, db: AsyncSession):
        self.db = db

    async def create_booking(self, user_id: UUID, data: BookingCreate) -> Booking:
        """예약 생성"""
        # 1. 시간 중복 체크
        is_available = await self._check_availability(
            data.branch_id,
            data.scheduled_at
        )
        if not is_available:
            raise ValueError("해당 시간은 예약이 불가능합니다")

        # 2. ORM 객체 생성
        booking = Booking(
            user_id=user_id,
            branch_id=data.branch_id,
            service_type=data.service_type,
            scheduled_at=data.scheduled_at,
            duration_minutes=60,  # 기본값
            price=50000,
            metadata=data.metadata
        )

        # 3. DB 저장
        self.db.add(booking)
        await self.db.commit()
        await self.db.refresh(booking)

        return booking

    async def get_user_bookings(self, user_id: UUID) -> list[Booking]:
        """사용자 예약 목록"""
        stmt = (
            select(Booking)
            .where(Booking.user_id == user_id)
            .order_by(Booking.scheduled_at.desc())
        )
        result = await self.db.execute(stmt)
        return result.scalars().all()
```

#### 4. API Endpoint
```python
# app/api/v1/bookings.py
from fastapi import APIRouter, Depends
from sqlalchemy.ext.asyncio import AsyncSession
from app.core.database import get_db
from app.services.booking_service import BookingService
from app.schemas.booking import BookingCreate, BookingResponse

router = APIRouter(prefix="/bookings", tags=["bookings"])

@router.post("/", response_model=BookingResponse)
async def create_booking(
    data: BookingCreate,
    current_user_id: UUID = Depends(get_current_user),
    db: AsyncSession = Depends(get_db)
):
    """예약 생성"""
    service = BookingService(db)
    booking = await service.create_booking(current_user_id, data)

    return BookingResponse(
        id=booking.id,
        user_id=booking.user_id,
        branch_name=booking.branch.name,  # Relationship 활용
        service_type=booking.service_type,
        scheduled_at=booking.scheduled_at,
        status=booking.status.value,
        price=float(booking.price),
        created_at=booking.created_at
    )
```

#### 5. Database Session 관리
```python
# app/core/database.py
from sqlalchemy.ext.asyncio import create_async_engine, AsyncSession
from sqlalchemy.orm import sessionmaker
from app.config import settings

# Async Engine
engine = create_async_engine(
    settings.DATABASE_URL,
    echo=True,  # 개발 환경에서만
    pool_pre_ping=True,
    pool_size=20,
    max_overflow=10
)

# Async Session Factory
AsyncSessionLocal = sessionmaker(
    engine,
    class_=AsyncSession,
    expire_on_commit=False
)

# Dependency Injection
async def get_db() -> AsyncSession:
    async with AsyncSessionLocal() as session:
        try:
            yield session
        finally:
            await session.close()
```

#### 6. Alembic 마이그레이션
```bash
# 초기화
alembic init alembic

# 마이그레이션 생성 (자동으로 모델 변경사항 감지)
alembic revision --autogenerate -m "Add bookings table"

# 마이그레이션 실행
alembic upgrade head

# 롤백
alembic downgrade -1
```

```python
# alembic/versions/xxx_add_bookings_table.py (자동 생성됨)
def upgrade():
    op.create_table(
        'bookings',
        sa.Column('id', postgresql.UUID(), nullable=False),
        sa.Column('user_id', postgresql.UUID(), nullable=False),
        sa.Column('service_type', sa.String(50), nullable=False),
        sa.Column('metadata', postgresql.JSONB(), nullable=True),
        sa.PrimaryKeyConstraint('id'),
        sa.ForeignKeyConstraint(['user_id'], ['users.id'])
    )
    op.create_index('idx_bookings_user', 'bookings', ['user_id'])
```

### 🎯 ORM 사용의 이점

1. **타입 안정성**: IDE 자동완성, 타입 체크
2. **SQL 인젝션 방지**: 파라미터화된 쿼리
3. **Relationship 자동 로딩**: `booking.user.name`
4. **마이그레이션 자동화**: 스키마 변경 추적
5. **테스트 용이**: In-memory SQLite로 테스트

### ⚠️ 주의사항

```python
# ❌ 나쁜 예: N+1 쿼리 문제
bookings = await db.execute(select(Booking))
for booking in bookings.scalars():
    print(booking.user.name)  # 각 booking마다 쿼리 실행!

# ✅ 좋은 예: Eager Loading
stmt = select(Booking).options(joinedload(Booking.user))
bookings = await db.execute(stmt)
for booking in bookings.scalars():
    print(booking.user.name)  # 1개의 JOIN 쿼리로 해결
```

---

## 데이터베이스 설계

### ERD (Entity Relationship Diagram)

```
┌─────────────────┐         ┌─────────────────┐
│     Users       │         │    Branches     │
├─────────────────┤         ├─────────────────┤
│ PK id           │         │ PK id           │
│    email        │         │    name         │
│    password_hash│         │    address      │
│    name         │    ┌────│    lat, lng     │
│    phone        │    │    │    business_type│
│    role         │    │    │    master_id FK │
│    created_at   │    │    │    status       │
└────────┬────────┘    │    └────────┬────────┘
         │             │             │
         │             │             │
         │  ┌──────────┴────────┐    │
         │  │                   │    │
         │  │  ┌────────────────▼────▼────┐
         │  │  │     Bookings            │
         │  │  ├─────────────────────────┤
         │  │  │ PK id                   │
         └──┼──│ user_id FK              │
            │  │ branch_id FK            │
            │  │ service_type            │
            │  │ staff_id FK             │
            │  │ scheduled_at            │
            │  │ status                  │
            │  │ price                   │
            │  │ metadata JSON           │
            │  └────────┬────────────────┘
            │           │
            │  ┌────────▼────────────────┐
            │  │  BookingImages          │
            │  ├─────────────────────────┤
            │  │ PK id                   │
            │  │ booking_id FK           │
            │  │ image_url               │
            │  │ processed_url           │
            │  │ ai_result JSON          │
            │  └─────────────────────────┘
            │
   ┌────────▼────────┐       ┌─────────────────┐
   │    Reviews      │       │  CaptchaSessions│
   ├─────────────────┤       ├─────────────────┤
   │ PK id           │       │ PK session_id   │
   │ booking_id FK   │       │    user_ip      │
   │ user_id FK      │       │    challenges   │
   │ rating          │       │    answers      │
   │ content         │       │    score        │
   │ tags JSON       │       │    created_at   │
   │ likes_count     │       │    expires_at   │
   └─────────────────┘       └─────────────────┘

┌─────────────────┐       ┌─────────────────┐
│     Staff       │       │  ChatMessages   │
├─────────────────┤       ├─────────────────┤
│ PK id           │       │ PK id           │
│ branch_id FK    │       │ user_id FK      │
│ name            │       │ message         │
│ specialty       │       │ role            │
│ available_hours │       │ function_call   │
│ status          │       │ timestamp       │
└─────────────────┘       └─────────────────┘

┌─────────────────┐       ┌─────────────────┐
│   Inventory     │       │  Notifications  │
├─────────────────┤       ├─────────────────┤
│ PK id           │       │ PK id           │
│ branch_id FK    │       │ user_id FK      │
│ item_type       │       │ type            │
│ item_name       │       │ title           │
│ quantity        │       │ message         │
│ metadata JSON   │       │ is_read         │
└─────────────────┘       └─────────────────┘
```

### 주요 테이블 스키마

#### Users Table
```sql
CREATE TABLE users (
    id UUID PRIMARY KEY DEFAULT gen_random_uuid(),
    email VARCHAR(255) UNIQUE NOT NULL,
    password_hash VARCHAR(255),  -- NULL for OAuth users
    name VARCHAR(100) NOT NULL,
    phone VARCHAR(20),
    role VARCHAR(20) NOT NULL,  -- 'user', 'branch_admin', 'master_admin'
    oauth_provider VARCHAR(50),  -- 'google', 'kakao', 'naver', NULL
    oauth_id VARCHAR(255),
    profile_image_url TEXT,
    is_verified BOOLEAN DEFAULT FALSE,
    is_active BOOLEAN DEFAULT TRUE,
    created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
    updated_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
    last_login_at TIMESTAMP,

    CONSTRAINT unique_oauth UNIQUE (oauth_provider, oauth_id)
);

CREATE INDEX idx_users_email ON users(email);
CREATE INDEX idx_users_role ON users(role);
```

#### Bookings Table
```sql
CREATE TABLE bookings (
    id UUID PRIMARY KEY DEFAULT gen_random_uuid(),
    user_id UUID NOT NULL REFERENCES users(id),
    branch_id UUID NOT NULL REFERENCES branches(id),
    service_type VARCHAR(50) NOT NULL,  -- 'nail', 'delivery', etc.
    staff_id UUID REFERENCES staff(id),
    scheduled_at TIMESTAMP NOT NULL,
    duration_minutes INTEGER NOT NULL,
    status VARCHAR(20) NOT NULL,  -- 'pending', 'confirmed', 'completed', 'cancelled'
    price DECIMAL(10, 2) NOT NULL,
    payment_status VARCHAR(20) DEFAULT 'unpaid',

    -- AI 결과 저장
    metadata JSONB,  -- {nail_design_id, volume_estimate, etc.}

    created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
    updated_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
    cancelled_at TIMESTAMP,
    cancel_reason TEXT,

    CONSTRAINT check_status CHECK (status IN ('pending', 'confirmed', 'completed', 'cancelled'))
);

CREATE INDEX idx_bookings_user ON bookings(user_id);
CREATE INDEX idx_bookings_branch ON bookings(branch_id);
CREATE INDEX idx_bookings_scheduled ON bookings(scheduled_at);
CREATE INDEX idx_bookings_status ON bookings(status);
```

#### CaptchaSessions Table
```sql
CREATE TABLE captcha_sessions (
    session_id VARCHAR(64) PRIMARY KEY,
    user_ip VARCHAR(45) NOT NULL,

    -- Challenge 데이터
    challenges JSONB NOT NULL,  -- [{type, question, answer, timestamp}]
    current_step INTEGER DEFAULT 0,

    -- 검증 결과
    answers JSONB DEFAULT '[]',
    score INTEGER DEFAULT 0,
    is_passed BOOLEAN DEFAULT FALSE,

    -- 보안
    attempt_count INTEGER DEFAULT 0,

    created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
    expires_at TIMESTAMP NOT NULL,
    completed_at TIMESTAMP
);

CREATE INDEX idx_captcha_expires ON captcha_sessions(expires_at);
CREATE INDEX idx_captcha_ip ON captcha_sessions(user_ip);
```

#### ChatMessages Table
```sql
CREATE TABLE chat_messages (
    id UUID PRIMARY KEY DEFAULT gen_random_uuid(),
    user_id UUID REFERENCES users(id),
    session_id VARCHAR(64) NOT NULL,

    role VARCHAR(20) NOT NULL,  -- 'user', 'assistant', 'system'
    message TEXT NOT NULL,

    -- LLM Function Calling
    function_call JSONB,  -- {name, arguments}
    function_response JSONB,

    -- Embeddings for semantic search
    embedding vector(1536),  -- OpenAI embedding dimension

    timestamp TIMESTAMP DEFAULT CURRENT_TIMESTAMP,

    CONSTRAINT check_role CHECK (role IN ('user', 'assistant', 'system'))
);

CREATE INDEX idx_chat_session ON chat_messages(session_id);
CREATE INDEX idx_chat_user ON chat_messages(user_id);
CREATE INDEX idx_chat_timestamp ON chat_messages(timestamp);

-- Vector similarity search
CREATE INDEX idx_chat_embedding ON chat_messages
    USING ivfflat (embedding vector_cosine_ops)
    WITH (lists = 100);
```

---

## AI 서비스 상세 설계

### 1. AI CAPTCHA 시스템

#### 아키텍처
```
┌──────────────────────────────────────────────────────────┐
│                   CAPTCHA Flow                           │
└──────────────────────────────────────────────────────────┘

Client                    Server                   ML Engine
  │                         │                          │
  │  1. POST /captcha/start │                          │
  ├────────────────────────▶│                          │
  │                         │  Generate Challenge #1   │
  │                         ├─────────────────────────▶│
  │                         │  (OCR Image + Text)      │
  │                         │◀─────────────────────────┤
  │   session_id + image    │                          │
  │◀────────────────────────┤                          │
  │                         │                          │
  │  2. POST /captcha/validate                         │
  │     {session_id, answer}│                          │
  ├────────────────────────▶│                          │
  │                         │  Verify Answer           │
  │                         │  Update Score            │
  │                         │                          │
  │                         │  Generate Challenge #2   │
  │                         ├─────────────────────────▶│
  │                         │  (Segmentation Image)    │
  │                         │◀─────────────────────────┤
  │   next challenge        │                          │
  │◀────────────────────────┤                          │
  │                         │                          │
  │  3. POST /captcha/validate                         │
  │     {session_id, answer}│                          │
  ├────────────────────────▶│                          │
  │                         │  Verify Answer           │
  │                         │  Generate Challenge #3   │
  │                         │  (NLP Question)          │
  │   final challenge       │                          │
  │◀────────────────────────┤                          │
  │                         │                          │
  │  4. POST /captcha/validate                         │
  ├────────────────────────▶│                          │
  │                         │  Calculate Final Score   │
  │                         │  Check if passed (>70%)  │
  │   {passed: true, token} │                          │
  │◀────────────────────────┤                          │
```

#### Challenge 구현 상세

**Challenge 1: OCR (영수증 금액 읽기)**
```python
# app/captcha/ocr_challenge.py
import easyocr
from PIL import Image, ImageDraw, ImageFont
import random

class OCRChallenge:
    def __init__(self):
        self.reader = easyocr.Reader(['ko', 'en'])

    def generate(self) -> dict:
        """
        영수증 이미지 생성 및 정답 추출
        """
        # 1. 랜덤 금액 생성
        total_amount = random.randint(10000, 999999)

        # 2. 영수증 이미지 생성
        receipt_image = self._create_receipt_image(total_amount)

        # 3. S3에 업로드
        image_url = upload_to_s3(receipt_image, 'captcha/receipts/')

        return {
            'type': 'ocr',
            'question': '아래 영수증에서 합계 금액만 숫자로 적어주세요.',
            'image_url': image_url,
            'answer': str(total_amount),
            'tolerance': 0  # 정확히 일치해야 함
        }

    def _create_receipt_image(self, total: int) -> Image:
        """
        실제 영수증처럼 보이는 이미지 생성
        """
        img = Image.new('RGB', (400, 600), color='white')
        draw = ImageDraw.Draw(img)
        font = ImageFont.truetype('NanumGothic.ttf', 20)

        # 상호명
        draw.text((150, 50), '카페 스니퍼', fill='black', font=font)
        draw.line([(50, 80), (350, 80)], fill='black', width=2)

        # 품목들 (노이즈)
        items = [
            ('아메리카노', 4500),
            ('카페라떼', 5000),
            ('크로와상', 3500),
        ]
        y_pos = 120
        for item, price in items:
            draw.text((80, y_pos), f'{item}  {price:,}원', fill='black', font=font)
            y_pos += 40

        # 합계 (강조)
        draw.line([(50, y_pos), (350, y_pos)], fill='black', width=2)
        y_pos += 20
        bold_font = ImageFont.truetype('NanumGothicBold.ttf', 24)
        draw.text((80, y_pos), f'합계: {total:,}원', fill='red', font=bold_font)

        # 노이즈 추가 (OCR 난이도 증가)
        img = self._add_noise(img)

        return img

    def validate(self, user_answer: str, correct_answer: str) -> bool:
        """
        사용자 답변 검증
        """
        # 숫자만 추출
        user_num = ''.join(filter(str.isdigit, user_answer))
        correct_num = ''.join(filter(str.isdigit, correct_answer))

        return user_num == correct_num
```

**Challenge 2: Segmentation (차량 개수 세기)**
```python
# app/captcha/segmentation_challenge.py
from ultralytics import YOLO
import random

class SegmentationChallenge:
    def __init__(self):
        self.model = YOLO('yolov8n.pt')  # Pre-trained model

    def generate(self) -> dict:
        """
        랜덤 교통 이미지에서 차량 개수 세기
        """
        # 1. 공개 데이터셋에서 랜덤 이미지 선택
        image_path = self._get_random_traffic_image()

        # 2. YOLOv8로 차량 검출
        results = self.model(image_path)

        # 3. 차량 개수 카운트
        car_count = 0
        for box in results[0].boxes:
            if box.cls in [2, 5, 7]:  # car, bus, truck
                car_count += 1

        # 4. 바운딩 박스 없는 원본 이미지 업로드
        image_url = upload_to_s3(image_path, 'captcha/traffic/')

        return {
            'type': 'segmentation',
            'question': '아래 사진에서 자동차(승용차, 버스, 트럭 포함)가 몇 대 보이나요?',
            'image_url': image_url,
            'answer': str(car_count),
            'tolerance': 1  # ±1 허용
        }

    def validate(self, user_answer: str, correct_answer: str, tolerance: int) -> bool:
        try:
            user_num = int(user_answer)
            correct_num = int(correct_answer)
            return abs(user_num - correct_num) <= tolerance
        except ValueError:
            return False
```

**Challenge 3: NLP (컨텍스트 이해)**
```python
# app/captcha/nlp_challenge.py

class NLPChallenge:
    def generate(self, session_history: list) -> dict:
        """
        이전 문제들의 컨텍스트를 활용한 질문
        """
        total_challenges = len(session_history)

        questions = [
            {
                'question': f'지금까지 푼 문제는 총 몇 개였나요?',
                'answer': str(total_challenges)
            },
            {
                'question': '첫 번째 문제는 무엇에 관한 문제였나요? (영수증/교통사진)',
                'answer': 'ocr' if session_history[0]['type'] == 'ocr' else 'segmentation'
            },
            {
                'question': '이 대화는 무엇을 확인하기 위한 것인가요? (한글로 답변)',
                'answer': ['사람', '인간', '봇이 아님', '사람 확인']
            }
        ]

        selected = random.choice(questions)

        return {
            'type': 'nlp',
            **selected,
            'tolerance': 0
        }

    def validate(self, user_answer: str, correct_answer: str | list) -> bool:
        user_lower = user_answer.lower().strip()

        if isinstance(correct_answer, list):
            return any(ans in user_lower for ans in correct_answer)
        else:
            return user_lower == correct_answer.lower()
```

#### Session Manager
```python
# app/captcha/session_manager.py
import redis
import json
from datetime import datetime, timedelta

class CaptchaSessionManager:
    def __init__(self):
        self.redis = redis.Redis(host='localhost', port=6379, db=0)
        self.ttl = 600  # 10분

    def create_session(self, user_ip: str) -> str:
        """
        새 CAPTCHA 세션 생성
        """
        session_id = generate_secure_token()

        session_data = {
            'session_id': session_id,
            'user_ip': user_ip,
            'challenges': [],
            'answers': [],
            'current_step': 0,
            'score': 0,
            'created_at': datetime.utcnow().isoformat()
        }

        # Redis에 저장
        self.redis.setex(
            f'captcha:{session_id}',
            self.ttl,
            json.dumps(session_data)
        )

        return session_id

    def get_session(self, session_id: str) -> dict | None:
        data = self.redis.get(f'captcha:{session_id}')
        return json.loads(data) if data else None

    def add_challenge(self, session_id: str, challenge: dict):
        session = self.get_session(session_id)
        session['challenges'].append(challenge)
        self.redis.setex(f'captcha:{session_id}', self.ttl, json.dumps(session))

    def submit_answer(self, session_id: str, answer: str) -> dict:
        session = self.get_session(session_id)
        current_step = session['current_step']
        challenge = session['challenges'][current_step]

        # 답변 검증
        is_correct = self._validate(challenge, answer)

        # 점수 계산 (각 문제 33.3점)
        if is_correct:
            session['score'] += 33.3

        session['answers'].append({
            'step': current_step,
            'answer': answer,
            'is_correct': is_correct,
            'timestamp': datetime.utcnow().isoformat()
        })

        session['current_step'] += 1

        # 업데이트
        self.redis.setex(f'captcha:{session_id}', self.ttl, json.dumps(session))

        return {
            'is_correct': is_correct,
            'current_step': session['current_step'],
            'is_complete': session['current_step'] >= 3,
            'score': session['score']
        }
```

---

### 2. 이미지 AI 서비스

#### 네일 AR 시스템

```python
# app/image_ai/nail_ar.py
import mediapipe as mp
import cv2
import numpy as np
from PIL import Image

class NailARService:
    def __init__(self):
        self.mp_hands = mp.solutions.hands
        self.hands = self.mp_hands.Hands(
            static_image_mode=True,
            max_num_hands=2,
            min_detection_confidence=0.5
        )
        self.nail_segmentor = self._load_nail_segmentation_model()

    def process(self, image_path: str, nail_design_id: str) -> dict:
        """
        손 이미지에 네일 디자인 적용

        Returns:
            {
                'success': bool,
                'processed_image_url': str,
                'detected_hands': int,
                'nail_positions': list
            }
        """
        # 1. 이미지 로드
        image = cv2.imread(image_path)
        image_rgb = cv2.cvtColor(image, cv2.COLOR_BGR2RGB)

        # 2. 손 검출
        results = self.hands.process(image_rgb)

        if not results.multi_hand_landmarks:
            return {'success': False, 'error': 'No hands detected'}

        # 3. 각 손가락 끝 추출
        nail_positions = []
        for hand_landmarks in results.multi_hand_landmarks:
            # 손가락 끝 keypoints (4, 8, 12, 16, 20)
            fingertips = [4, 8, 12, 16, 20]

            for tip_id in fingertips:
                landmark = hand_landmarks.landmark[tip_id]
                x = int(landmark.x * image.shape[1])
                y = int(landmark.y * image.shape[0])
                nail_positions.append((x, y))

        # 4. 손톱 영역 세그멘테이션
        nail_masks = self._segment_nails(image, nail_positions)

        # 5. 네일 디자인 오버레이
        nail_design = self._load_nail_design(nail_design_id)
        result_image = self._apply_nail_design(image, nail_masks, nail_design)

        # 6. 결과 저장
        result_url = upload_to_s3(result_image, 'nail_ar/')

        return {
            'success': True,
            'processed_image_url': result_url,
            'detected_hands': len(results.multi_hand_landmarks),
            'nail_positions': nail_positions
        }

    def _segment_nails(self, image: np.ndarray, positions: list) -> list:
        """
        U-Net 기반 손톱 영역 세그멘테이션
        """
        masks = []
        for (x, y) in positions:
            # 손가락 끝 주변 ROI 추출
            roi = image[max(0, y-50):y+50, max(0, x-50):x+50]

            # U-Net 추론
            mask = self.nail_segmentor.predict(roi)
            masks.append(mask)

        return masks

    def _apply_nail_design(self, image, masks, design):
        """
        세그멘테이션 마스크에 네일 디자인 합성
        """
        result = image.copy()
        for mask in masks:
            # Alpha blending
            result = cv2.addWeighted(result, 0.7, design, 0.3, 0, mask=mask)
        return result
```

#### 배차 부피 추정 시스템

```python
# app/image_ai/volume_estimator.py
import torch
from ultralytics import YOLO
import cv2
import numpy as np

class VolumeEstimator:
    def __init__(self):
        self.yolo = YOLO('yolov8n.pt')
        self.depth_model = torch.hub.load('intel-isl/MiDaS', 'MiDaS_small')
        self.depth_transform = torch.hub.load('intel-isl/MiDaS', 'transforms').small_transform

    def estimate(self, image_path: str, reference_object: str = None) -> dict:
        """
        물체 부피 및 무게 추정

        Args:
            image_path: 물체 사진
            reference_object: 기준 물체 (예: 'credit_card', 'a4_paper')

        Returns:
            {
                'objects': [
                    {
                        'class': str,
                        'volume_cm3': float,
                        'estimated_weight_kg': float,
                        'bounding_box': [x1, y1, x2, y2],
                        'confidence': float
                    }
                ],
                'total_volume_cm3': float,
                'total_weight_kg': float,
                'recommended_vehicle': str
            }
        """
        # 1. 물체 검출
        image = cv2.imread(image_path)
        results = self.yolo(image)

        # 2. Depth map 추정
        depth_map = self._estimate_depth(image)

        # 3. 각 물체별 부피 계산
        objects = []
        total_volume = 0
        total_weight = 0

        for box in results[0].boxes:
            x1, y1, x2, y2 = map(int, box.xyxy[0])
            class_id = int(box.cls[0])
            confidence = float(box.conf[0])

            # 부피 계산
            volume_cm3 = self._calculate_volume(
                depth_map, (x1, y1, x2, y2), reference_object
            )

            # 무게 추정 (물체 종류별 평균 밀도 활용)
            weight_kg = self._estimate_weight(class_id, volume_cm3)

            objects.append({
                'class': self.yolo.names[class_id],
                'volume_cm3': round(volume_cm3, 2),
                'estimated_weight_kg': round(weight_kg, 2),
                'bounding_box': [x1, y1, x2, y2],
                'confidence': round(confidence, 2)
            })

            total_volume += volume_cm3
            total_weight += weight_kg

        # 4. 적절한 배차 차량 추천
        vehicle = self._recommend_vehicle(total_volume, total_weight)

        return {
            'objects': objects,
            'total_volume_cm3': round(total_volume, 2),
            'total_weight_kg': round(total_weight, 2),
            'recommended_vehicle': vehicle
        }

    def _estimate_depth(self, image: np.ndarray) -> np.ndarray:
        """MiDaS로 depth map 생성"""
        img_tensor = self.depth_transform(image)
        with torch.no_grad():
            prediction = self.depth_model(img_tensor)
            prediction = torch.nn.functional.interpolate(
                prediction.unsqueeze(1),
                size=image.shape[:2],
                mode='bicubic',
                align_corners=False
            ).squeeze()

        return prediction.cpu().numpy()

    def _calculate_volume(self, depth_map, bbox, reference_object):
        """
        Depth map과 bounding box로 부피 계산
        """
        x1, y1, x2, y2 = bbox
        roi_depth = depth_map[y1:y2, x1:x2]

        # 기준 물체로 스케일 보정
        if reference_object:
            scale = self._get_reference_scale(reference_object)
        else:
            scale = 1.0  # 기본 스케일

        # 부피 = 너비 × 높이 × 평균 깊이
        width = (x2 - x1) * scale
        height = (y2 - y1) * scale
        avg_depth = np.mean(roi_depth) * scale

        volume_cm3 = width * height * avg_depth
        return volume_cm3

    def _estimate_weight(self, class_id: int, volume_cm3: float) -> float:
        """
        물체 종류별 평균 밀도로 무게 추정
        """
        density_db = {
            'cardboard_box': 0.05,  # g/cm³
            'plastic_container': 0.02,
            'wooden_crate': 0.6,
            'metal_box': 2.7,
        }

        # 기본 밀도
        density = 0.5

        weight_kg = (volume_cm3 * density) / 1000
        return weight_kg

    def _recommend_vehicle(self, volume_cm3: float, weight_kg: float) -> str:
        """
        부피/무게에 따른 차량 추천
        """
        if volume_cm3 < 50000 and weight_kg < 20:
            return '오토바이'
        elif volume_cm3 < 200000 and weight_kg < 100:
            return '다마스'
        elif volume_cm3 < 500000 and weight_kg < 500:
            return '1톤 트럭'
        else:
            return '2.5톤 트럭'
```

---

### 3. LLM 챗봇 서비스

#### Function Calling 아키텍처

```python
# app/chatbot/function_registry.py
from typing import Callable, Dict, Any
import inspect

class FunctionRegistry:
    """
    백엔드 함수를 LLM에 노출하는 레지스트리
    """
    def __init__(self):
        self.functions: Dict[str, Callable] = {}
        self.schemas: Dict[str, dict] = {}

    def register(self, name: str = None, description: str = None):
        """
        데코레이터로 함수 등록

        Usage:
            @function_registry.register(
                name='check_reservation',
                description='사용자의 예약을 조회합니다'
            )
            async def check_reservation(user_id: str, date: str):
                ...
        """
        def decorator(func: Callable):
            func_name = name or func.__name__

            # 함수 시그니처에서 스키마 자동 생성
            schema = self._generate_schema(func, description)

            self.functions[func_name] = func
            self.schemas[func_name] = schema

            return func

        return decorator

    def _generate_schema(self, func: Callable, description: str) -> dict:
        """
        함수 시그니처를 OpenAI Function 스키마로 변환
        """
        sig = inspect.signature(func)
        parameters = {
            'type': 'object',
            'properties': {},
            'required': []
        }

        for param_name, param in sig.parameters.items():
            if param_name in ['self', 'cls']:
                continue

            # 타입 힌트에서 JSON 스키마 타입 추론
            param_type = self._python_to_json_type(param.annotation)

            parameters['properties'][param_name] = {
                'type': param_type,
                'description': f'{param_name} 파라미터'
            }

            if param.default == inspect.Parameter.empty:
                parameters['required'].append(param_name)

        return {
            'name': func.__name__,
            'description': description or func.__doc__ or '',
            'parameters': parameters
        }

    def get_openai_functions(self) -> list:
        """OpenAI Function Calling 형식으로 반환"""
        return list(self.schemas.values())

    async def execute(self, function_name: str, arguments: dict) -> Any:
        """함수 실행"""
        if function_name not in self.functions:
            raise ValueError(f'Function {function_name} not found')

        func = self.functions[function_name]

        if inspect.iscoroutinefunction(func):
            return await func(**arguments)
        else:
            return func(**arguments)

# 전역 레지스트리
function_registry = FunctionRegistry()
```

#### LLM 서비스 구현

```python
# app/chatbot/llm_service.py
from openai import AsyncOpenAI
import json

class LLMChatbotService:
    def __init__(self):
        self.client = AsyncOpenAI(api_key=settings.OPENAI_API_KEY)
        self.model = 'gpt-4o'
        self.function_registry = function_registry

    async def process_message(
        self,
        user_id: str,
        message: str,
        session_id: str
    ) -> dict:
        """
        사용자 메시지 처리 및 응답 생성

        Returns:
            {
                'message': str,
                'function_calls': list,
                'requires_user_input': bool
            }
        """
        # 1. 대화 히스토리 로드
        history = await self._load_chat_history(session_id)
        history.append({'role': 'user', 'content': message})

        # 2. LLM에 요청
        response = await self.client.chat.completions.create(
            model=self.model,
            messages=[
                {
                    'role': 'system',
                    'content': self._get_system_prompt()
                },
                *history
            ],
            functions=self.function_registry.get_openai_functions(),
            function_call='auto',
            temperature=0.7
        )

        choice = response.choices[0]

        # 3. Function Calling 처리
        if choice.message.function_call:
            return await self._handle_function_call(
                choice.message.function_call,
                session_id,
                history
            )

        # 4. 일반 응답
        assistant_message = choice.message.content

        # 히스토리 저장
        await self._save_message(session_id, 'assistant', assistant_message)

        return {
            'message': assistant_message,
            'function_calls': [],
            'requires_user_input': False
        }

    async def _handle_function_call(
        self,
        function_call,
        session_id: str,
        history: list
    ) -> dict:
        """
        Function Call 실행 및 결과 처리
        """
        function_name = function_call.name
        arguments = json.loads(function_call.arguments)

        # 1. 백엔드 함수 실행
        try:
            result = await self.function_registry.execute(
                function_name,
                arguments
            )
        except Exception as e:
            result = {'error': str(e)}

        # 2. Function 결과를 LLM에 다시 전달
        history.append({
            'role': 'function',
            'name': function_name,
            'content': json.dumps(result, ensure_ascii=False)
        })

        response = await self.client.chat.completions.create(
            model=self.model,
            messages=history
        )

        final_message = response.choices[0].message.content

        # 3. 저장
        await self._save_message(session_id, 'function', json.dumps({
            'name': function_name,
            'arguments': arguments,
            'result': result
        }))
        await self._save_message(session_id, 'assistant', final_message)

        return {
            'message': final_message,
            'function_calls': [{
                'name': function_name,
                'arguments': arguments,
                'result': result
            }],
            'requires_user_input': False
        }

    def _get_system_prompt(self) -> str:
        return """
당신은 예약 시스템의 AI 어시스턴트입니다.

주요 기능:
1. 예약 조회/생성/수정/취소
2. 지점 정보 안내
3. 후기 조회
4. 실시간 문의 대응

응답 가이드라인:
- 친절하고 전문적인 톤 유지
- 필요한 정보가 부족하면 질문하기
- 예약 확인 시 반드시 날짜와 시간 명시
- 에러 발생 시 사용자 친화적으로 안내
"""
```

#### Tools 구현 예시

```python
# app/chatbot/tools/reservation_tools.py
from app.chatbot.function_registry import function_registry
from app.services.booking_service import BookingService

booking_service = BookingService()

@function_registry.register(
    name='check_reservation',
    description='사용자의 예약을 날짜별로 조회합니다'
)
async def check_reservation(user_id: str, date: str = None):
    """
    예약 조회

    Args:
        user_id: 사용자 ID
        date: 조회할 날짜 (YYYY-MM-DD), None이면 전체 조회
    """
    bookings = await booking_service.get_user_bookings(user_id, date)

    if not bookings:
        return {
            'success': True,
            'count': 0,
            'message': '예약 내역이 없습니다.'
        }

    return {
        'success': True,
        'count': len(bookings),
        'bookings': [
            {
                'id': b.id,
                'branch_name': b.branch.name,
                'service_type': b.service_type,
                'scheduled_at': b.scheduled_at.isoformat(),
                'status': b.status
            }
            for b in bookings
        ]
    }

@function_registry.register(
    name='create_reservation',
    description='새로운 예약을 생성합니다'
)
async def create_reservation(
    user_id: str,
    branch_id: str,
    service_type: str,
    scheduled_at: str,
    staff_id: str = None
):
    """
    예약 생성

    Args:
        user_id: 사용자 ID
        branch_id: 지점 ID
        service_type: 서비스 종류 ('nail', 'delivery' 등)
        scheduled_at: 예약 일시 (ISO 8601)
        staff_id: 담당 직원 ID (optional)
    """
    try:
        booking = await booking_service.create_booking(
            user_id=user_id,
            branch_id=branch_id,
            service_type=service_type,
            scheduled_at=scheduled_at,
            staff_id=staff_id
        )

        return {
            'success': True,
            'booking_id': str(booking.id),
            'message': f'{booking.scheduled_at.strftime("%Y년 %m월 %d일 %H:%M")}에 예약이 완료되었습니다.'
        }

    except ValueError as e:
        return {
            'success': False,
            'error': str(e),
            'message': '예약 생성에 실패했습니다. 다른 시간을 선택해주세요.'
        }

@function_registry.register(
    name='get_available_times',
    description='특정 지점의 예약 가능한 시간대를 조회합니다'
)
async def get_available_times(branch_id: str, date: str):
    """
    예약 가능 시간 조회

    Args:
        branch_id: 지점 ID
        date: 날짜 (YYYY-MM-DD)
    """
    available_slots = await booking_service.get_available_slots(
        branch_id, date
    )

    return {
        'success': True,
        'date': date,
        'available_times': available_slots
    }
```

---

## API 설계

### API 설계 원칙

#### RESTful 원칙
- **자원 기반 URL**: `/api/v1/{resource}/{id}`
- **HTTP 메소드 활용**: GET (조회), POST (생성), PATCH (부분 수정), DELETE (삭제)
- **상태 코드 표준화**: 200 (성공), 201 (생성), 400 (잘못된 요청), 401 (인증 실패), 403 (권한 없음), 404 (없음)
- **페이지네이션**: `?page=1&limit=20&sort=created_at:desc`
- **필터링**: `?status=pending&from_date=2025-01-01`
- **API 버저닝**: `/api/v1/`, `/api/v2/`

#### 인증 및 권한 관리 전략

**역할 기반 접근 제어 (RBAC)**
- **user**: 일반 사용자 (예약, 후기 작성, 게시판 이용)
- **branch_admin**: 지점 관리자 (지점별 예약/재고/직원 관리)
- **master_admin**: 마스터 관리자 (전체 시스템 관리)

**JWT 토큰 구조**
```
Header.Payload.Signature

Payload: {
  "sub": "user_uuid",
  "email": "user@example.com",
  "role": "user|branch_admin|master_admin",
  "branch_id": "uuid (branch_admin인 경우)",
  "exp": 1234567890,
  "iat": 1234567890
}
```

**API 권한 매트릭스**
| API 그룹 | user | branch_admin | master_admin |
|---------|------|--------------|--------------|
| 예약 생성/조회/수정 | 본인 것만 | 해당 지점만 | 전체 |
| 후기 작성/수정 | 본인 것만 | 해당 지점만 | 전체 |
| 재고 조회 | ✅ | ✅ | ✅ |
| 재고 관리 | ❌ | 해당 지점만 | 전체 |
| 직원 관리 | ❌ | 해당 지점만 | 전체 |
| 고객 정보 조회 | 본인만 | 해당 지점 고객 | 전체 |
| 통계/리포트 | ❌ | 해당 지점만 | 전체 |

---

### API 엔드포인트 상세 설계

#### 1. 인증 API (Authentication)

**사용자 인증**
- 일반 사용자 회원가입/로그인: 이메일/패스워드, OAuth (Kakao, Naver, Google)
- AI CAPTCHA 통합: 회원가입 및 로그인 시 봇 방지
- JWT 토큰 기반 인증: Access Token (30분) + Refresh Token (7일)

**관리자 인증**
- 지점 관리자: 마스터가 발급한 초대 코드로 가입
- 마스터 관리자: 별도 승인 프로세스 필요

```yaml
POST /api/v1/auth/register
  Description: 일반 사용자 회원가입
  Request:
    {
      "email": "user@example.com",
      "password": "SecurePass123!",
      "name": "홍길동",
      "phone": "010-1234-5678",
      "birth_date": "1990-01-01",
      "gender": "M",  # M, F, O (Other)
      "marketing_consent": true,
      "captcha_token": "jwt_token_from_captcha"
    }
  Response:
    201 Created:
      {
        "user_id": "550e8400-e29b-41d4-a716-446655440000",
        "email": "user@example.com",
        "name": "홍길동",
        "access_token": "eyJhbGciOiJIUzI1NiIsInR5cCI6IkpXVCJ9...",
        "refresh_token": "eyJhbGciOiJIUzI1NiIsInR5cCI6IkpXVCJ9...",
        "token_type": "Bearer",
        "expires_in": 1800
      }
    400 Bad Request:
      {
        "error": "VALIDATION_ERROR",
        "message": "입력값이 올바르지 않습니다",
        "details": [
          {"field": "email", "message": "이미 사용중인 이메일입니다"},
          {"field": "password", "message": "비밀번호는 8자 이상, 대소문자와 숫자를 포함해야 합니다"}
        ]
      }
    401 Unauthorized:
      {
        "error": "CAPTCHA_FAILED",
        "message": "CAPTCHA 검증에 실패했습니다"
      }

POST /api/v1/auth/login
  Description: 로그인 (CAPTCHA 필수)
  Request:
    {
      "email": "user@example.com",
      "password": "SecurePass123!",
      "captcha_token": "jwt_token_from_captcha",
      "device_info": {
        "device_id": "unique_device_id",
        "device_type": "ios",  # ios, android, web
        "fcm_token": "firebase_cloud_messaging_token"
      }
    }
  Response:
    200 OK:
      {
        "user": {
          "id": "550e8400-e29b-41d4-a716-446655440000",
          "email": "user@example.com",
          "name": "홍길동",
          "role": "user",
          "profile_image_url": "https://s3.../profile.jpg"
        },
        "access_token": "eyJhbGciOiJIUzI1NiIsInR5cCI6IkpXVCJ9...",
        "refresh_token": "eyJhbGciOiJIUzI1NiIsInR5cCI6IkpXVCJ9...",
        "token_type": "Bearer",
        "expires_in": 1800
      }
    401 Unauthorized:
      {
        "error": "INVALID_CREDENTIALS",
        "message": "이메일 또는 비밀번호가 올바르지 않습니다",
        "remaining_attempts": 3
      }
    423 Locked:
      {
        "error": "ACCOUNT_LOCKED",
        "message": "5회 로그인 실패로 계정이 잠겼습니다",
        "locked_until": "2025-01-15T10:30:00Z"
      }

POST /api/v1/auth/oauth/{provider}
  Description: OAuth 로그인 (kakao, naver, google)
  Path Parameters:
    provider: kakao | naver | google
  Request:
    {
      "code": "oauth_authorization_code",
      "redirect_uri": "https://app.garavel.com/oauth/callback",
      "state": "random_state_string"
    }
  Response:
    200 OK: (신규 사용자인 경우 201 Created)
      {
        "user": {
          "id": "550e8400-e29b-41d4-a716-446655440000",
          "email": "user@kakao.com",
          "name": "홍길동",
          "oauth_provider": "kakao",
          "profile_image_url": "https://kakao.../profile.jpg"
        },
        "access_token": "...",
        "refresh_token": "...",
        "is_new_user": false
      }

POST /api/v1/auth/refresh
  Description: Access Token 갱신
  Headers:
    Authorization: Bearer {refresh_token}
  Response:
    200 OK:
      {
        "access_token": "new_access_token",
        "token_type": "Bearer",
        "expires_in": 1800
      }
    401 Unauthorized:
      {
        "error": "INVALID_REFRESH_TOKEN",
        "message": "유효하지 않은 Refresh Token입니다"
      }

POST /api/v1/auth/logout
  Description: 로그아웃
  Headers:
    Authorization: Bearer {access_token}
  Request:
    {
      "refresh_token": "current_refresh_token",
      "device_id": "unique_device_id"  # FCM 토큰 제거용
    }
  Response:
    200 OK:
      {
        "message": "로그아웃되었습니다"
      }

POST /api/v1/auth/password/reset
  Description: 비밀번호 재설정 요청
  Request:
    {
      "email": "user@example.com"
    }
  Response:
    200 OK:
      {
        "message": "비밀번호 재설정 링크를 이메일로 전송했습니다",
        "expires_in": 3600
      }
    429 Too Many Requests:
      {
        "error": "TOO_MANY_REQUESTS",
        "message": "너무 많은 요청입니다. 잠시 후 다시 시도해주세요",
        "retry_after": 60
      }

PATCH /api/v1/auth/password
  Description: 비밀번호 변경
  Headers:
    Authorization: Bearer {access_token}
  Request:
    {
      "current_password": "OldPassword123!",
      "new_password": "NewSecurePass123!",
      "confirm_password": "NewSecurePass123!"
    }
  Response:
    200 OK:
      {
        "message": "비밀번호가 변경되었습니다"
      }

POST /api/v1/auth/verify-email
  Description: 이메일 인증
  Request:
    {
      "token": "email_verification_token"
    }
  Response:
    200 OK:
      {
        "message": "이메일이 인증되었습니다",
        "user_id": "550e8400-e29b-41d4-a716-446655440000"
      }
    410 Gone:
      {
        "error": "TOKEN_EXPIRED",
        "message": "인증 토큰이 만료되었습니다"
      }

POST /api/v1/auth/admin/login
  Description: 관리자 로그인 (CAPTCHA 필수)
  Request:
    {
      "email": "admin@garavel.com",
      "password": "AdminSecurePass123!",
      "captcha_token": "jwt_token_from_captcha",
      "otp_code": "123456"  # 2FA 코드 (마스터 관리자만)
    }
  Response:
    200 OK:
      {
        "admin": {
          "id": "admin_uuid",
          "email": "admin@garavel.com",
          "name": "관리자",
          "role": "master_admin",  # master_admin or branch_admin
          "branch_id": null  # branch_admin인 경우 지점 ID
        },
        "access_token": "...",
        "refresh_token": "...",
        "permissions": [
          "users:read", "users:write", "users:delete",
          "bookings:*", "branches:*", "system:*"
        ]
      }

POST /api/v1/auth/branch-admin/register
  Description: 지점 관리자 등록 (초대 코드 필요)
  Request:
    {
      "invite_code": "INVITE-XXXX-XXXX",
      "email": "branch_admin@example.com",
      "password": "SecurePass123!",
      "name": "김지점장",
      "phone": "010-2345-6789"
    }
  Response:
    201 Created:
      {
        "admin": {
          "id": "admin_uuid",
          "email": "branch_admin@example.com",
          "role": "branch_admin",
          "branch_id": "branch_uuid",
          "branch_name": "강남점"
        },
        "access_token": "...",
        "refresh_token": "..."
      }
    400 Bad Request:
      {
        "error": "INVALID_INVITE_CODE",
        "message": "유효하지 않거나 만료된 초대 코드입니다"
      }
```

---

#### 2. 사용자 관리 API (Users)

**프로필 관리**
- 개인정보 수정, 프로필 이미지 업로드
- 회원 탈퇴, 계정 비활성화

```
GET /api/v1/users/me - 내 정보 조회
PATCH /api/v1/users/me - 내 정보 수정
POST /api/v1/users/me/avatar - 프로필 이미지 업로드
DELETE /api/v1/users/me - 회원 탈퇴
GET /api/v1/users/me/bookings - 내 예약 목록
GET /api/v1/users/me/reviews - 내가 작성한 후기
GET /api/v1/users/me/favorites - 즐겨찾기 목록
GET /api/v1/users/me/notifications - 알림 목록
PATCH /api/v1/users/me/notification-settings - 알림 설정 변경
```

---

#### 3. 지점 관리 API (Branches)

**지점 검색 및 조회**
- 위치 기반 검색 (PostGIS 활용)
- 서비스 타입별 필터링
- 리뷰 평점 및 즐겨찾기 수 표시

```
GET /api/v1/branches - 지점 목록 (위치 기반 정렬)
GET /api/v1/branches/{id} - 지점 상세 정보
GET /api/v1/branches/{id}/services - 지점 서비스 목록
GET /api/v1/branches/{id}/staff - 직원 목록
GET /api/v1/branches/{id}/available-slots - 예약 가능 시간대
GET /api/v1/branches/{id}/reviews - 지점 후기 목록
GET /api/v1/branches/{id}/inventory - 재고 현황 (공개 정보만)
POST /api/v1/branches/{id}/favorite - 즐겨찾기 추가
DELETE /api/v1/branches/{id}/favorite - 즐겨찾기 해제
```

---

#### 4. 예약 API (Bookings)

**예약 생성 및 관리**
- 실시간 예약 가능 확인
- 직원 선택/자동 배정
- 예약 변경 및 취소 (24시간 전까지)

```yaml
POST /api/v1/bookings
  Description: 예약 생성
  Headers:
    Authorization: Bearer {access_token}
  Request:
    {
      "branch_id": "550e8400-e29b-41d4-a716-446655440000",
      "service_type": "nail",  # nail, delivery
      "service_details": {
        "service_id": "service_gel_nail",
        "options": ["remove_existing", "nail_art"],
        "nail_design_id": "design_123"  # optional
      },
      "scheduled_at": "2025-01-20T14:00:00+09:00",
      "duration_minutes": 60,
      "staff_id": "staff_uuid",  # optional, null이면 자동 배정
      "customer_request": "알레르기가 있어서 저자극 제품으로 부탁드려요",
      "metadata": {
        "source": "chatbot",  # web, app, chatbot
        "promotion_code": "NEWYEAR2025"
      }
    }
  Response:
    201 Created:
      {
        "booking_id": "booking_550e8400-e29b-41d4-a716-446655440000",
        "booking_number": "B20250120-0042",
        "status": "pending",  # pending, confirmed, completed, cancelled
        "branch": {
          "id": "branch_uuid",
          "name": "강남점",
          "address": "서울시 강남구 테헤란로 123",
          "phone": "02-1234-5678"
        },
        "staff": {
          "id": "staff_uuid",
          "name": "김미영",
          "title": "수석 네일리스트",
          "profile_image": "https://s3.../staff/kim.jpg"
        },
        "scheduled_at": "2025-01-20T14:00:00+09:00",
        "estimated_end_time": "2025-01-20T15:00:00+09:00",
        "price": {
          "base_price": 50000,
          "options_price": 10000,
          "discount": 5000,
          "total": 55000
        },
        "confirmation_required": true,
        "cancellable_until": "2025-01-19T14:00:00+09:00",
        "created_at": "2025-01-15T10:30:00+09:00"
      }
    400 Bad Request:
      {
        "error": "TIME_SLOT_UNAVAILABLE",
        "message": "해당 시간대는 이미 예약이 차있습니다",
        "available_slots": [
          "2025-01-20T13:00:00+09:00",
          "2025-01-20T15:00:00+09:00",
          "2025-01-20T16:00:00+09:00"
        ]
      }
    402 Payment Required:
      {
        "error": "PREPAYMENT_REQUIRED",
        "message": "이 서비스는 선결제가 필요합니다",
        "payment_url": "https://pay.garavel.com/booking/abc123"
      }

GET /api/v1/bookings
  Description: 예약 목록 조회
  Headers:
    Authorization: Bearer {access_token}
  Query Parameters:
    status: pending,confirmed  # comma separated
    branch_id: uuid
    from_date: 2025-01-01
    to_date: 2025-01-31
    sort: scheduled_at:asc  # scheduled_at:asc/desc, created_at:asc/desc
    page: 1
    limit: 20
  Response:
    200 OK:
      {
        "total": 15,
        "page": 1,
        "limit": 20,
        "bookings": [
          {
            "booking_id": "booking_123",
            "booking_number": "B20250120-0042",
            "branch_name": "강남점",
            "service_type": "nail",
            "scheduled_at": "2025-01-20T14:00:00+09:00",
            "status": "confirmed",
            "status_label": "예약 확정",
            "price": 55000,
            "staff_name": "김미영",
            "can_cancel": true,
            "can_modify": true
          }
        ]
      }

GET /api/v1/bookings/{booking_id}
  Description: 예약 상세 조회
  Headers:
    Authorization: Bearer {access_token}
  Response:
    200 OK:
      {
        "booking_id": "booking_550e8400-e29b-41d4-a716-446655440000",
        "booking_number": "B20250120-0042",
        "status": "confirmed",
        "status_history": [
          {
            "status": "pending",
            "changed_at": "2025-01-15T10:30:00+09:00",
            "changed_by": "system"
          },
          {
            "status": "confirmed",
            "changed_at": "2025-01-15T10:35:00+09:00",
            "changed_by": "branch_admin"
          }
        ],
        "user": {
          "id": "user_uuid",
          "name": "홍길동",
          "phone": "010-1234-5678",
          "email": "user@example.com"
        },
        "branch": {
          "id": "branch_uuid",
          "name": "강남점",
          "address": "서울시 강남구 테헤란로 123",
          "phone": "02-1234-5678",
          "directions": "강남역 3번 출구 도보 5분"
        },
        "service": {
          "type": "nail",
          "name": "젤 네일 + 네일아트",
          "duration_minutes": 60,
          "options": ["remove_existing", "nail_art"],
          "nail_design": {
            "id": "design_123",
            "name": "봄 체리블라썸",
            "image_url": "https://s3.../designs/cherry.jpg"
          }
        },
        "staff": {
          "id": "staff_uuid",
          "name": "김미영",
          "title": "수석 네일리스트",
          "profile_image": "https://s3.../staff/kim.jpg",
          "rating": 4.9,
          "review_count": 234
        },
        "scheduled_at": "2025-01-20T14:00:00+09:00",
        "estimated_end_time": "2025-01-20T15:00:00+09:00",
        "price_details": {
          "base_price": 50000,
          "options": [
            {"name": "기존 제거", "price": 5000},
            {"name": "네일아트", "price": 5000}
          ],
          "discount": {
            "type": "promotion",
            "code": "NEWYEAR2025",
            "amount": 5000
          },
          "total": 55000,
          "prepaid": 0,
          "remaining": 55000
        },
        "customer_request": "알레르기가 있어서 저자극 제품으로 부탁드려요",
        "can_cancel": true,
        "cancellable_until": "2025-01-19T14:00:00+09:00",
        "can_modify": true,
        "created_at": "2025-01-15T10:30:00+09:00",
        "updated_at": "2025-01-15T10:35:00+09:00"
      }

PATCH /api/v1/bookings/{booking_id}
  Description: 예약 수정 (시간, 직원 변경)
  Headers:
    Authorization: Bearer {access_token}
  Request:
    {
      "scheduled_at": "2025-01-20T15:00:00+09:00",  # optional
      "staff_id": "new_staff_uuid",  # optional
      "duration_minutes": 90,  # optional
      "customer_request": "추가 요청사항",  # optional
      "reason": "일정 변경"  # 변경 사유
    }
  Response:
    200 OK:
      {
        "booking_id": "booking_550e8400-e29b-41d4-a716-446655440000",
        "message": "예약이 변경되었습니다",
        "changes": {
          "scheduled_at": {
            "old": "2025-01-20T14:00:00+09:00",
            "new": "2025-01-20T15:00:00+09:00"
          },
          "staff": {
            "old": "김미영",
            "new": "이수진"
          }
        },
        "updated_at": "2025-01-15T11:00:00+09:00"
      }
    409 Conflict:
      {
        "error": "MODIFICATION_NOT_ALLOWED",
        "message": "예약 변경 가능 시간이 지났습니다",
        "policy": "예약 시간 24시간 전까지만 변경 가능"
      }

DELETE /api/v1/bookings/{booking_id}
  Description: 예약 취소
  Headers:
    Authorization: Bearer {access_token}
  Request:
    {
      "reason": "개인 사정",
      "details": "다른 일정이 생겼습니다"  # optional
    }
  Response:
    200 OK:
      {
        "booking_id": "booking_550e8400-e29b-41d4-a716-446655440000",
        "status": "cancelled",
        "cancelled_at": "2025-01-15T11:00:00+09:00",
        "refund": {
          "amount": 55000,
          "method": "원결제수단",
          "estimated_date": "2025-01-18"
        },
        "message": "예약이 취소되었습니다"
      }
    409 Conflict:
      {
        "error": "CANCELLATION_NOT_ALLOWED",
        "message": "예약 취소 가능 시간이 지났습니다",
        "policy": "예약 시간 24시간 전까지만 취소 가능",
        "penalty": {
          "type": "partial_refund",
          "refund_rate": 50,
          "refund_amount": 27500
        }
      }

POST /api/v1/bookings/{booking_id}/confirm
  Description: 예약 확정 (관리자)
  Headers:
    Authorization: Bearer {admin_token}
  Request:
    {
      "confirmation_message": "예약이 확정되었습니다. 기다려주셔서 감사합니다.",
      "send_notification": true
    }
  Response:
    200 OK:
      {
        "booking_id": "booking_550e8400-e29b-41d4-a716-446655440000",
        "status": "confirmed",
        "confirmed_at": "2025-01-15T10:35:00+09:00",
        "confirmed_by": "admin_name",
        "notification_sent": true
      }

POST /api/v1/bookings/{booking_id}/complete
  Description: 예약 완료 처리
  Headers:
    Authorization: Bearer {admin_token}
  Request:
    {
      "actual_duration_minutes": 65,
      "services_provided": ["gel_nail", "nail_art", "hand_care"],
      "additional_charges": [
        {
          "item": "추가 디자인",
          "amount": 5000
        }
      ],
      "staff_notes": "고객님이 매우 만족하셨습니다",
      "images": ["https://s3.../completed/nail1.jpg"]
    }
  Response:
    200 OK:
      {
        "booking_id": "booking_550e8400-e29b-41d4-a716-446655440000",
        "status": "completed",
        "completed_at": "2025-01-20T15:05:00+09:00",
        "final_price": 60000,
        "review_request_sent": true,
        "review_url": "https://garavel.com/review/abc123"
      }

GET /api/v1/bookings/calendar
  Description: 캘린더 뷰용 예약 데이터
  Headers:
    Authorization: Bearer {access_token}
  Query Parameters:
    branch_id: uuid  # 지점 관리자는 필수
    start_date: 2025-01-01
    end_date: 2025-01-31
    staff_id: uuid  # optional
  Response:
    200 OK:
      {
        "calendar_data": [
          {
            "date": "2025-01-20",
            "day_of_week": "월",
            "is_holiday": false,
            "bookings": [
              {
                "booking_id": "booking_123",
                "time": "14:00",
                "duration_minutes": 60,
                "customer_name": "홍길동",
                "service_type": "nail",
                "staff_name": "김미영",
                "status": "confirmed",
                "color": "#4CAF50"  # 상태별 색상
              }
            ],
            "available_slots": [
              "09:00", "10:00", "11:00", "13:00", "16:00", "17:00"
            ]
          }
        ],
        "summary": {
          "total_bookings": 42,
          "confirmed": 38,
          "pending": 4,
          "revenue_estimate": 2100000
        }
      }

POST /api/v1/bookings/check-availability
  Description: 예약 가능 여부 확인
  Request:
    {
      "branch_id": "branch_uuid",
      "service_type": "nail",
      "date": "2025-01-20",
      "duration_minutes": 60,
      "staff_id": "staff_uuid"  # optional
    }
  Response:
    200 OK:
      {
        "date": "2025-01-20",
        "available": true,
        "available_slots": [
          {
            "time": "09:00",
            "staff": [
              {"id": "staff_1", "name": "김미영"},
              {"id": "staff_2", "name": "이수진"}
            ]
          },
          {
            "time": "10:00",
            "staff": [{"id": "staff_1", "name": "김미영"}]
          }
        ],
        "next_available_date": null
      }
```

---

#### 5. 후기 API (Reviews)

**후기 작성 및 관리**
- 예약 완료 후에만 작성 가능
- 이미지 업로드 (최대 5장)
- 태그 시스템 (#친절한직원 #깔끔한시설)
- 좋아요 기능

```yaml
POST /api/v1/reviews
  Description: 후기 작성 (예약 완료 후에만 가능)
  Request:
    {
      "booking_id": "550e8400-e29b-41d4-a716-446655440000",
      "rating": 5,  # 1-5
      "content": "너무 만족스러운 서비스였습니다. 직원분들도 친절하시고...",
      "tags": ["친절한직원", "깔끔한시설", "예약편리"],
      "service_rating": {
        "quality": 5,
        "cleanliness": 5,
        "staff": 5,
        "value": 4
      },
      "images": [
        {
          "url": "https://s3.../reviews/image1.jpg",
          "caption": "깔끔한 매장 전경"
        }
      ],
      "is_anonymous": false
    }
  Response:
    201 Created:
      {
        "id": "rev_123e4567-e89b-12d3-a456-426614174000",
        "booking": {
          "id": "550e8400-e29b-41d4-a716-446655440000",
          "service": "네일아트",
          "branch": "강남점",
          "date": "2025-01-10"
        },
        "user": {
          "id": "user_123",
          "nickname": "happy***",
          "profile_image": null
        },
        "rating": 5,
        "content": "너무 만족스러운 서비스였습니다...",
        "tags": ["친절한직원", "깔끔한시설", "예약편리"],
        "images": [...],
        "likes_count": 0,
        "is_liked": false,
        "created_at": "2025-01-15T10:30:00Z"
      }
    400 Bad Request:
      {
        "error": "BOOKING_NOT_COMPLETED",
        "message": "아직 완료되지 않은 예약입니다"
      }
    409 Conflict:
      {
        "error": "REVIEW_ALREADY_EXISTS",
        "message": "이미 후기를 작성한 예약입니다"
      }

GET /api/v1/reviews
  Description: 후기 목록 조회
  Query Parameters:
    - branch_id: 지점 ID
    - service_type: 서비스 타입
    - rating: 최소 평점 (1-5)
    - tags: 태그 필터 (comma-separated)
    - sort: created_at|rating|likes (default: created_at)
    - order: asc|desc (default: desc)
    - page: 페이지 번호
    - size: 페이지 크기
  Response:
    200 OK:
      {
        "items": [
          {
            "id": "rev_123",
            "user": {
              "nickname": "happy***",
              "review_count": 15,
              "is_verified": true
            },
            "branch": {
              "id": "branch_123",
              "name": "강남점"
            },
            "rating": 5,
            "content": "너무 만족스러운...",
            "tags": ["친절한직원"],
            "images": [...],
            "likes_count": 24,
            "is_liked": false,
            "has_admin_reply": true,
            "created_at": "2025-01-15T10:30:00Z"
          }
        ],
        "pagination": {
          "total": 523,
          "page": 1,
          "size": 20,
          "total_pages": 27
        },
        "summary": {
          "average_rating": 4.7,
          "total_reviews": 523,
          "rating_distribution": {
            "5": 380,
            "4": 100,
            "3": 30,
            "2": 10,
            "1": 3
          }
        }
      }

POST /api/v1/reviews/{id}/like
  Description: 후기 좋아요
  Response:
    200 OK:
      {
        "likes_count": 25,
        "is_liked": true
      }

DELETE /api/v1/reviews/{id}/like
  Description: 좋아요 취소
  Response:
    200 OK:
      {
        "likes_count": 24,
        "is_liked": false
      }

POST /api/v1/reviews/{id}/report
  Description: 후기 신고
  Request:
    {
      "reason": "inappropriate",  # spam, inappropriate, fake, other
      "description": "욕설이 포함되어 있습니다"
    }
  Response:
    200 OK:
      {
        "report_id": "rpt_123",
        "status": "pending",
        "message": "신고가 접수되었습니다"
      }

GET /api/v1/reviews/tags
  Description: 인기 태그 목록
  Query Parameters:
    - branch_id: 지점 ID (optional)
    - limit: 태그 개수 (default: 20)
  Response:
    200 OK:
      {
        "tags": [
          {
            "name": "친절한직원",
            "count": 342,
            "trend": "up"  # up, down, stable
          },
          {
            "name": "깔끔한시설",
            "count": 287,
            "trend": "stable"
          }
        ]
      }

POST /api/v1/reviews/{id}/images
  Description: 후기 이미지 추가 업로드
  Request:
    Content-Type: multipart/form-data
    {
      "images": [file1, file2],
      "captions": ["설명1", "설명2"]
    }
  Response:
    200 OK:
      {
        "images": [
          {
            "id": "img_123",
            "url": "https://s3.../reviews/new_image1.jpg",
            "caption": "설명1",
            "thumbnail_url": "https://s3.../reviews/thumb_new_image1.jpg"
          }
        ],
        "total_images": 4
      }
    400 Bad Request:
      {
        "error": "MAX_IMAGES_EXCEEDED",
        "message": "최대 5장까지만 업로드 가능합니다"
      }
```

---

#### 6. 게시판 API (Board)

**공지사항 및 커뮤니티**
- 공지사항 (관리자 작성)
- FAQ, 이벤트, 커뮤니티 게시판
- 댓글 시스템

```yaml
GET /api/v1/boards
  Description: 게시판 목록 조회
  Response:
    200 OK:
      {
        "boards": [
          {
            "id": "notice",
            "name": "공지사항",
            "description": "중요한 공지사항을 확인하세요",
            "type": "notice",
            "write_permission": "admin",  # all, user, admin
            "read_permission": "all",
            "post_count": 145,
            "latest_post": {
              "id": "post_123",
              "title": "1월 정기 점검 안내",
              "created_at": "2025-01-14T09:00:00Z"
            }
          },
          {
            "id": "faq",
            "name": "자주 묻는 질문",
            "description": "고객님들이 자주 묻는 질문들",
            "type": "faq",
            "write_permission": "admin",
            "read_permission": "all",
            "post_count": 87
          },
          {
            "id": "event",
            "name": "이벤트",
            "description": "진행중인 이벤트와 프로모션",
            "type": "event",
            "write_permission": "admin",
            "read_permission": "all",
            "post_count": 23,
            "has_active_events": true
          },
          {
            "id": "community",
            "name": "커뮤니티",
            "description": "자유롭게 소통하는 공간",
            "type": "community",
            "write_permission": "user",
            "read_permission": "all",
            "post_count": 3421
          }
        ]
      }

GET /api/v1/boards/{boardId}/posts
  Description: 게시글 목록 조회
  Query Parameters:
    - category: 카테고리 필터
    - search: 검색어 (제목, 내용)
    - is_pinned: 고정글 필터
    - sort: created_at|views|likes|comments (default: created_at)
    - page: 페이지 번호
    - size: 페이지 크기
  Response:
    200 OK:
      {
        "board": {
          "id": "notice",
          "name": "공지사항"
        },
        "posts": [
          {
            "id": "post_789",
            "title": "[중요] 시스템 점검 안내",
            "category": "시스템",
            "author": {
              "id": "admin_123",
              "name": "관리자",
              "role": "admin"
            },
            "content_preview": "1월 20일 새벽 2시부터 4시까지...",
            "is_pinned": true,
            "is_important": true,
            "views": 1523,
            "likes_count": 45,
            "comments_count": 12,
            "has_attachment": true,
            "created_at": "2025-01-14T09:00:00Z",
            "updated_at": null
          }
        ],
        "pagination": {
          "total": 145,
          "page": 1,
          "size": 20,
          "total_pages": 8
        }
      }

POST /api/v1/boards/{boardId}/posts
  Description: 게시글 작성
  Request:
    {
      "title": "문의드립니다",
      "category": "일반",  # board별 카테고리
      "content": "안녕하세요. 예약 관련해서 문의드립니다...",
      "is_anonymous": false,
      "attachments": [
        {
          "file_id": "file_123",
          "filename": "screenshot.png",
          "size": 204800
        }
      ],
      "tags": ["예약", "문의"]
    }
  Response:
    201 Created:
      {
        "id": "post_890",
        "board_id": "community",
        "title": "문의드립니다",
        "slug": "inquiry-about-booking-890",
        "author": {
          "id": "user_456",
          "nickname": "user456",
          "profile_image": null
        },
        "content": "안녕하세요. 예약 관련해서...",
        "views": 0,
        "created_at": "2025-01-15T11:00:00Z"
      }
    403 Forbidden:
      {
        "error": "PERMISSION_DENIED",
        "message": "이 게시판에 글을 작성할 권한이 없습니다"
      }

GET /api/v1/posts/{id}
  Description: 게시글 상세 조회
  Response:
    200 OK:
      {
        "id": "post_789",
        "board": {
          "id": "notice",
          "name": "공지사항"
        },
        "title": "[중요] 시스템 점검 안내",
        "author": {
          "id": "admin_123",
          "name": "관리자",
          "role": "admin",
          "profile_image": null
        },
        "content": "안녕하세요. 1월 20일 새벽 2시부터 4시까지 시스템 정기 점검이 있을 예정입니다...",
        "attachments": [
          {
            "id": "attach_123",
            "filename": "점검안내.pdf",
            "size": 512000,
            "download_url": "https://s3.../attachments/notice.pdf"
          }
        ],
        "tags": ["시스템", "점검"],
        "views": 1524,  # 조회시 +1 증가
        "likes_count": 45,
        "is_liked": false,
        "comments_count": 12,
        "is_pinned": true,
        "is_editable": false,  # 수정 권한 여부
        "is_deletable": false,  # 삭제 권한 여부
        "created_at": "2025-01-14T09:00:00Z",
        "updated_at": null,
        "prev_post": {
          "id": "post_788",
          "title": "1월 이벤트 당첨자 발표"
        },
        "next_post": {
          "id": "post_790",
          "title": "신규 지점 오픈 안내"
        }
      }

POST /api/v1/posts/{id}/comments
  Description: 댓글 작성
  Request:
    {
      "content": "좋은 정보 감사합니다!",
      "parent_id": null,  # 대댓글인 경우 부모 댓글 ID
      "is_anonymous": false
    }
  Response:
    201 Created:
      {
        "id": "comment_234",
        "post_id": "post_789",
        "author": {
          "id": "user_789",
          "nickname": "happy***"
        },
        "content": "좋은 정보 감사합니다!",
        "parent_id": null,
        "replies_count": 0,
        "likes_count": 0,
        "is_liked": false,
        "created_at": "2025-01-15T11:30:00Z"
      }

GET /api/v1/posts/{id}/comments
  Description: 댓글 목록 조회
  Query Parameters:
    - sort: created_at|likes (default: created_at)
    - page: 페이지 번호
    - size: 페이지 크기
  Response:
    200 OK:
      {
        "comments": [
          {
            "id": "comment_231",
            "author": {
              "id": "user_456",
              "nickname": "user456"
            },
            "content": "확인했습니다",
            "likes_count": 3,
            "is_liked": false,
            "created_at": "2025-01-14T10:00:00Z",
            "replies": [
              {
                "id": "comment_232",
                "author": {
                  "id": "admin_123",
                  "name": "관리자",
                  "role": "admin"
                },
                "content": "감사합니다",
                "created_at": "2025-01-14T10:30:00Z"
              }
            ]
          }
        ],
        "pagination": {
          "total": 12,
          "page": 1,
          "size": 10,
          "total_pages": 2
        }
      }

POST /api/v1/posts/{id}/like
  Description: 게시글 좋아요
  Response:
    200 OK:
      {
        "likes_count": 46,
        "is_liked": true
      }
```

---

#### 7. 재고 관리 API (Inventory)

**재고 조회 및 관리**
- 네일 디자인, 제품 재고
- 배차 가능 차량
- 실시간 재고 업데이트

```yaml
GET /api/v1/inventory/items
  Description: 재고 목록 조회 (공개)
  Query Parameters:
    - branch_id: 지점 ID
    - category: 카테고리 (nail_polish, nail_art, vehicle, equipment)
    - status: available|low_stock|out_of_stock
    - search: 검색어
    - sort: name|quantity|updated_at
    - page: 페이지 번호
    - size: 페이지 크기
  Response:
    200 OK:
      {
        "items": [
          {
            "id": "inv_123",
            "branch": {
              "id": "branch_123",
              "name": "강남점"
            },
            "category": "nail_polish",
            "name": "OPI 젤 폴리시 - Red",
            "sku": "OPI-GEL-RED-001",
            "description": "OPI 브랜드 레드 컬러 젤 폴리시",
            "unit": "개",
            "quantity": 15,
            "min_quantity": 5,  # 최소 재고량
            "max_quantity": 50,  # 최대 재고량
            "status": "available",  # available, low_stock, out_of_stock
            "price": 25000,
            "images": [
              {
                "url": "https://s3.../inventory/opi_red.jpg",
                "is_primary": true
              }
            ],
            "tags": ["젤네일", "OPI", "레드"],
            "last_restock_date": "2025-01-10T00:00:00Z",
            "expiry_date": null
          },
          {
            "id": "inv_456",
            "branch": {
              "id": "branch_123",
              "name": "강남점"
            },
            "category": "vehicle",
            "name": "1톤 트럭",
            "sku": "TRUCK-1T-001",
            "description": "1톤 화물 트럭",
            "unit": "대",
            "quantity": 3,
            "min_quantity": 2,
            "status": "available",
            "availability_schedule": {
              "2025-01-15": ["09:00-12:00", "14:00-18:00"],
              "2025-01-16": ["09:00-18:00"]
            },
            "vehicle_info": {
              "license_plate": "12가3456",
              "model": "포터2",
              "year": 2023,
              "max_load": 1000  # kg
            }
          }
        ],
        "pagination": {
          "total": 234,
          "page": 1,
          "size": 20,
          "total_pages": 12
        },
        "summary": {
          "total_items": 234,
          "low_stock_items": 15,
          "out_of_stock_items": 3,
          "total_value": 45670000
        }
      }

POST /api/v1/inventory/items
  Description: 재고 등록 (관리자)
  Request:
    {
      "branch_id": "branch_123",
      "category": "nail_polish",
      "name": "OPI 젤 폴리시 - Blue",
      "sku": "OPI-GEL-BLUE-002",
      "description": "OPI 브랜드 블루 컬러 젤 폴리시",
      "unit": "개",
      "initial_quantity": 20,
      "min_quantity": 5,
      "max_quantity": 50,
      "price": 25000,
      "supplier": {
        "name": "OPI Korea",
        "contact": "02-1234-5678"
      },
      "barcode": "8901234567890",
      "tags": ["젤네일", "OPI", "블루"]
    }
  Response:
    201 Created:
      {
        "id": "inv_789",
        "message": "재고가 성공적으로 등록되었습니다",
        "item": {
          "id": "inv_789",
          "name": "OPI 젤 폴리시 - Blue",
          "quantity": 20,
          "status": "available"
        }
      }
    409 Conflict:
      {
        "error": "SKU_ALREADY_EXISTS",
        "message": "이미 존재하는 SKU입니다"
      }

POST /api/v1/inventory/items/{id}/adjust
  Description: 재고 수량 조정
  Request:
    {
      "adjustment_type": "add",  # add, subtract, set
      "quantity": 10,
      "reason": "purchase",  # purchase, sale, damage, loss, return, correction
      "description": "정기 발주 입고",
      "reference_number": "PO-2025-0115-001"  # 발주번호 등 참조번호
    }
  Response:
    200 OK:
      {
        "id": "adj_123",
        "item_id": "inv_123",
        "previous_quantity": 15,
        "adjustment": 10,
        "new_quantity": 25,
        "reason": "purchase",
        "description": "정기 발주 입고",
        "adjusted_by": {
          "id": "admin_123",
          "name": "김관리"
        },
        "adjusted_at": "2025-01-15T14:30:00Z"
      }
    400 Bad Request:
      {
        "error": "INSUFFICIENT_STOCK",
        "message": "재고가 부족합니다",
        "current_quantity": 15,
        "requested_adjustment": -20
      }

GET /api/v1/inventory/history
  Description: 재고 변동 이력 조회
  Query Parameters:
    - item_id: 재고 품목 ID
    - branch_id: 지점 ID
    - reason: 변동 사유
    - date_from: 시작일
    - date_to: 종료일
    - page: 페이지 번호
    - size: 페이지 크기
  Response:
    200 OK:
      {
        "history": [
          {
            "id": "hist_456",
            "item": {
              "id": "inv_123",
              "name": "OPI 젤 폴리시 - Red",
              "sku": "OPI-GEL-RED-001"
            },
            "adjustment_type": "subtract",
            "quantity_before": 20,
            "quantity_change": -5,
            "quantity_after": 15,
            "reason": "sale",
            "description": "고객 판매",
            "reference": {
              "type": "booking",
              "id": "book_789",
              "number": "B20250115001"
            },
            "performed_by": {
              "id": "staff_456",
              "name": "이직원"
            },
            "created_at": "2025-01-15T10:00:00Z"
          }
        ],
        "pagination": {
          "total": 523,
          "page": 1,
          "size": 50,
          "total_pages": 11
        },
        "summary": {
          "total_additions": 150,
          "total_subtractions": 135,
          "net_change": 15
        }
      }

GET /api/v1/inventory/low-stock
  Description: 부족 재고 알림
  Query Parameters:
    - branch_id: 지점 ID
    - urgency: critical|warning|info
  Response:
    200 OK:
      {
        "alerts": [
          {
            "id": "alert_123",
            "item": {
              "id": "inv_234",
              "name": "네일 리무버",
              "sku": "REMOVER-001",
              "current_quantity": 2,
              "min_quantity": 5
            },
            "urgency": "critical",  # critical(<50%), warning(<75%), info(<100%)
            "percentage_remaining": 40,
            "suggested_order_quantity": 20,
            "last_order": {
              "date": "2025-01-01",
              "quantity": 15
            },
            "average_daily_usage": 1.5,
            "days_until_stockout": 1.3
          }
        ],
        "summary": {
          "critical_items": 3,
          "warning_items": 8,
          "info_items": 12,
          "total_alerts": 23
        }
      }

POST /api/v1/inventory/order
  Description: 발주 요청 생성
  Request:
    {
      "branch_id": "branch_123",
      "supplier_id": "supplier_456",
      "items": [
        {
          "item_id": "inv_234",
          "quantity": 20,
          "unit_price": 15000,
          "notes": "급하게 필요"
        },
        {
          "item_id": "inv_567",
          "quantity": 10,
          "unit_price": 25000
        }
      ],
      "delivery_date": "2025-01-20",
      "notes": "오전 배송 요청"
    }
  Response:
    201 Created:
      {
        "id": "order_789",
        "order_number": "PO-2025-0115-002",
        "status": "pending",
        "total_amount": 550000,
        "items_count": 2,
        "expected_delivery": "2025-01-20",
        "created_at": "2025-01-15T15:00:00Z",
        "approval_required": true,
        "message": "발주 요청이 생성되었습니다. 승인 대기중입니다."
      }
```

---

#### 8. 직원 관리 API (Staff)

**직원 정보 및 스케줄**
- 직원 프로필 및 전문 분야
- 근무 스케줄 관리
- 실적 및 평가

```yaml
GET /api/v1/staff
  Description: 직원 목록 조회
  Query Parameters:
    - branch_id: 지점 ID
    - service_type: 전문 서비스 타입
    - available_date: 특정 날짜 가능 직원
    - available_time: 특정 시간 가능 직원
    - status: active|on_leave|inactive
    - sort: name|rating|experience
    - page: 페이지 번호
    - size: 페이지 크기
  Response:
    200 OK:
      {
        "staff": [
          {
            "id": "staff_123",
            "name": "김네일",
            "nickname": "Kelly",
            "branch": {
              "id": "branch_123",
              "name": "강남점"
            },
            "position": "수석 네일리스트",
            "specialties": ["젤네일", "아트", "페디큐어"],
            "experience_years": 5,
            "rating": 4.8,
            "review_count": 234,
            "profile_image": "https://s3.../staff/kelly.jpg",
            "introduction": "고객님의 손을 아름답게 만들어드립니다",
            "certifications": [
              {
                "name": "네일미용사 자격증",
                "issuer": "한국산업인력공단",
                "date": "2020-03-15"
              }
            ],
            "working_days": ["월", "화", "수", "목", "금"],
            "working_hours": {
              "start": "09:00",
              "end": "18:00"
            },
            "status": "active",
            "is_bookable": true,
            "next_available_slot": "2025-01-16T10:00:00Z"
          }
        ],
        "pagination": {
          "total": 15,
          "page": 1,
          "size": 10,
          "total_pages": 2
        }
      }

GET /api/v1/staff/{id}
  Description: 직원 상세 정보
  Response:
    200 OK:
      {
        "id": "staff_123",
        "name": "김네일",
        "nickname": "Kelly",
        "employee_number": "EMP001",
        "branch": {
          "id": "branch_123",
          "name": "강남점"
        },
        "contact": {
          "phone": "010-1234-5678",
          "email": "kelly@garavel.com"
        },
        "position": "수석 네일리스트",
        "department": "네일아트팀",
        "specialties": ["젤네일", "아트", "페디큐어"],
        "skills": [
          {
            "name": "젤네일",
            "level": "expert",  # beginner, intermediate, advanced, expert
            "years": 5
          }
        ],
        "experience_years": 5,
        "hire_date": "2020-01-15",
        "rating": 4.8,
        "review_count": 234,
        "monthly_bookings": 120,
        "repeat_customer_rate": 0.65,
        "portfolio": [
          {
            "id": "port_123",
            "title": "프렌치 네일아트",
            "image": "https://s3.../portfolio/french.jpg",
            "tags": ["프렌치", "웨딩"]
          }
        ],
        "working_schedule": {
          "regular": {
            "monday": {"start": "09:00", "end": "18:00"},
            "tuesday": {"start": "09:00", "end": "18:00"},
            "wednesday": {"start": "09:00", "end": "18:00"},
            "thursday": {"start": "09:00", "end": "18:00"},
            "friday": {"start": "09:00", "end": "18:00"},
            "saturday": null,
            "sunday": null
          },
          "breaks": [
            {"start": "12:00", "end": "13:00", "type": "lunch"}
          ]
        },
        "current_status": {
          "status": "working",  # working, on_break, off_duty
          "current_booking": {
            "id": "book_456",
            "customer_name": "이고객",
            "service": "젤네일",
            "end_time": "2025-01-15T11:30:00Z"
          }
        }
      }

POST /api/v1/staff
  Description: 직원 등록 (관리자)
  Request:
    {
      "branch_id": "branch_123",
      "name": "박네일",
      "nickname": "Park",
      "employee_number": "EMP002",
      "position": "주니어 네일리스트",
      "department": "네일아트팀",
      "contact": {
        "phone": "010-9876-5432",
        "email": "park@garavel.com",
        "emergency_contact": "010-1111-2222"
      },
      "hire_date": "2025-01-15",
      "specialties": ["베이직네일", "젤네일"],
      "certifications": [
        {
          "name": "네일미용사 자격증",
          "issuer": "한국산업인력공단",
          "date": "2024-12-01",
          "certificate_number": "NAIL-2024-12345"
        }
      ],
      "bank_account": {
        "bank": "국민은행",
        "account_number": "123-456-789012",
        "account_holder": "박네일"
      },
      "salary": {
        "type": "monthly",  # hourly, monthly, commission
        "amount": 2500000,
        "commission_rate": 0.1
      }
    }
  Response:
    201 Created:
      {
        "id": "staff_456",
        "employee_number": "EMP002",
        "name": "박네일",
        "message": "직원이 성공적으로 등록되었습니다",
        "access_credentials": {
          "username": "park@garavel.com",
          "temporary_password": "Temp123!@#",
          "must_change_password": true
        }
      }

GET /api/v1/staff/{id}/schedule
  Description: 직원 근무 스케줄 조회
  Query Parameters:
    - date_from: 시작일 (YYYY-MM-DD)
    - date_to: 종료일 (YYYY-MM-DD)
  Response:
    200 OK:
      {
        "staff_id": "staff_123",
        "schedule": [
          {
            "date": "2025-01-15",
            "day_of_week": "wednesday",
            "shifts": [
              {
                "id": "shift_123",
                "start": "09:00",
                "end": "18:00",
                "type": "regular",
                "breaks": [
                  {"start": "12:00", "end": "13:00", "type": "lunch"}
                ]
              }
            ],
            "bookings": [
              {
                "id": "book_789",
                "time": "10:00-11:00",
                "service": "젤네일",
                "customer": "김고객"
              },
              {
                "id": "book_790",
                "time": "14:00-15:30",
                "service": "네일아트",
                "customer": "이고객"
              }
            ],
            "available_slots": [
              "09:00-10:00",
              "11:00-12:00",
              "13:00-14:00",
              "15:30-18:00"
            ]
          }
        ],
        "summary": {
          "total_working_hours": 40,
          "total_bookings": 15,
          "occupancy_rate": 0.75
        }
      }

GET /api/v1/staff/{id}/performance
  Description: 직원 실적 조회
  Query Parameters:
    - period: daily|weekly|monthly|yearly
    - date_from: 시작일
    - date_to: 종료일
  Response:
    200 OK:
      {
        "staff_id": "staff_123",
        "period": {
          "from": "2025-01-01",
          "to": "2025-01-31"
        },
        "metrics": {
          "total_bookings": 120,
          "completed_bookings": 118,
          "cancelled_bookings": 2,
          "no_show": 0,
          "total_revenue": 4500000,
          "average_service_price": 37500,
          "services_breakdown": [
            {
              "service": "젤네일",
              "count": 80,
              "revenue": 2400000
            },
            {
              "service": "네일아트",
              "count": 40,
              "revenue": 2100000
            }
          ],
          "customer_metrics": {
            "total_customers": 95,
            "new_customers": 30,
            "repeat_customers": 65,
            "repeat_rate": 0.684
          },
          "rating": {
            "average": 4.8,
            "total_reviews": 45,
            "distribution": {
              "5": 38,
              "4": 5,
              "3": 2,
              "2": 0,
              "1": 0
            }
          },
          "working_hours": {
            "scheduled": 160,
            "actual": 158,
            "overtime": 12,
            "attendance_rate": 0.988
          }
        },
        "commission": {
          "base_salary": 2500000,
          "commission_earned": 450000,
          "bonuses": 100000,
          "total": 3050000
        }
      }

POST /api/v1/staff/{id}/leave
  Description: 휴가 신청
  Request:
    {
      "type": "annual",  # annual, sick, personal, maternity, other
      "start_date": "2025-02-01",
      "end_date": "2025-02-05",
      "reason": "개인 사유",
      "emergency_contact": "010-1111-2222",
      "handover_to": "staff_456"  # 업무 인수인계 직원
    }
  Response:
    201 Created:
      {
        "id": "leave_123",
        "staff_id": "staff_123",
        "type": "annual",
        "period": {
          "start": "2025-02-01",
          "end": "2025-02-05",
          "days": 5
        },
        "status": "pending",  # pending, approved, rejected
        "remaining_leave_days": 10,
        "message": "휴가 신청이 접수되었습니다. 승인 대기중입니다."
      }
```

---

#### 9. 알림 API (Notifications)

**알림 발송 및 관리**
- 예약 확정/취소 알림
- SMS, 카카오 알림톡, FCM 푸시
- 알림 템플릿 관리

```yaml
GET /api/v1/notifications
  Description: 알림 목록 조회
  Query Parameters:
    - type: push|sms|kakao|email|in_app
    - category: booking|payment|event|system
    - is_read: true|false
    - date_from: 시작일
    - date_to: 종료일
    - page: 페이지 번호
    - size: 페이지 크기
  Response:
    200 OK:
      {
        "notifications": [
          {
            "id": "notif_123",
            "type": "push",
            "category": "booking",
            "title": "예약 확정 안내",
            "message": "1월 20일 14:00 강남점 네일아트 예약이 확정되었습니다.",
            "data": {
              "booking_id": "book_456",
              "branch": "강남점",
              "service": "네일아트",
              "datetime": "2025-01-20T14:00:00Z",
              "staff_name": "김네일"
            },
            "is_read": false,
            "is_important": true,
            "action_url": "/bookings/book_456",
            "created_at": "2025-01-15T10:00:00Z",
            "read_at": null,
            "expires_at": "2025-02-15T10:00:00Z"
          },
          {
            "id": "notif_124",
            "type": "kakao",
            "category": "payment",
            "title": "결제 완료",
            "message": "네일아트 서비스 45,000원이 결제되었습니다.",
            "is_read": true,
            "created_at": "2025-01-14T15:30:00Z",
            "read_at": "2025-01-14T16:00:00Z"
          }
        ],
        "pagination": {
          "total": 234,
          "page": 1,
          "size": 20,
          "total_pages": 12
        },
        "summary": {
          "unread_count": 5,
          "important_unread": 2
        }
      }

PATCH /api/v1/notifications/{id}/read
  Description: 알림 읽음 처리
  Response:
    200 OK:
      {
        "id": "notif_123",
        "is_read": true,
        "read_at": "2025-01-15T11:00:00Z"
      }

POST /api/v1/notifications/mark-all-read
  Description: 모든 알림 읽음 처리
  Request:
    {
      "category": "booking",  # optional, 특정 카테고리만
      "before_date": "2025-01-15"  # optional, 특정 날짜 이전만
    }
  Response:
    200 OK:
      {
        "updated_count": 23,
        "message": "23개의 알림이 읽음 처리되었습니다"
      }

GET /api/v1/notifications/settings
  Description: 알림 설정 조회
  Response:
    200 OK:
      {
        "channels": {
          "push": {
            "enabled": true,
            "device_tokens": [
              {
                "token": "fcm_token_123",
                "device_name": "iPhone 14",
                "last_used": "2025-01-15T10:00:00Z"
              }
            ]
          },
          "sms": {
            "enabled": true,
            "phone": "010-1234-5678",
            "verified": true
          },
          "kakao": {
            "enabled": true,
            "phone": "010-1234-5678",
            "friend_added": true
          },
          "email": {
            "enabled": false,
            "address": "user@example.com",
            "verified": true
          }
        },
        "preferences": {
          "booking": {
            "confirmation": ["push", "kakao"],
            "reminder": ["push"],
            "cancellation": ["push", "sms", "kakao"]
          },
          "payment": {
            "success": ["push", "kakao"],
            "failure": ["push", "sms", "kakao"]
          },
          "marketing": {
            "events": ["kakao"],
            "promotions": [],
            "newsletter": ["email"]
          },
          "system": {
            "maintenance": ["push", "sms"],
            "security": ["push", "sms", "email"]
          }
        },
        "quiet_hours": {
          "enabled": true,
          "start": "22:00",
          "end": "08:00",
          "timezone": "Asia/Seoul"
        }
      }

PATCH /api/v1/notifications/settings
  Description: 알림 설정 변경
  Request:
    {
      "channels": {
        "push": {
          "enabled": true
        },
        "sms": {
          "enabled": false
        }
      },
      "preferences": {
        "marketing": {
          "events": ["push", "kakao"],
          "promotions": ["kakao"]
        }
      },
      "quiet_hours": {
        "enabled": true,
        "start": "23:00",
        "end": "07:00"
      }
    }
  Response:
    200 OK:
      {
        "message": "알림 설정이 업데이트되었습니다",
        "updated_fields": ["channels.sms", "preferences.marketing", "quiet_hours"]
      }

POST /api/v1/notifications/send
  Description: 알림 발송 (관리자)
  Request:
    {
      "target": {
        "type": "individual",  # individual, group, all
        "user_ids": ["user_123", "user_456"],  # individual인 경우
        "filters": {  # group인 경우
          "branch_id": "branch_123",
          "last_visit_after": "2025-01-01"
        }
      },
      "channels": ["push", "kakao"],
      "template_id": "tmpl_event_001",  # 또는 custom content
      "content": {
        "title": "신년 이벤트 안내",
        "message": "1월 한달간 전 서비스 20% 할인!",
        "image_url": "https://s3.../event.jpg",
        "action_url": "/events/new-year-2025",
        "variables": {
          "user_name": "{{user.name}}",
          "discount_rate": "20%"
        }
      },
      "schedule": {
        "send_at": "2025-01-16T10:00:00Z",  # 예약 발송
        "timezone": "Asia/Seoul"
      },
      "options": {
        "respect_quiet_hours": true,
        "test_mode": false,
        "track_delivery": true
      }
    }
  Response:
    201 Created:
      {
        "job_id": "job_789",
        "status": "scheduled",  # scheduled, processing, completed
        "target_count": 1523,
        "scheduled_time": "2025-01-16T10:00:00Z",
        "channels": ["push", "kakao"],
        "message": "1,523명에게 알림이 예약되었습니다"
      }

GET /api/v1/notifications/templates
  Description: 알림 템플릿 목록
  Query Parameters:
    - category: booking|payment|marketing|system
    - channel: push|sms|kakao|email
    - is_active: true|false
  Response:
    200 OK:
      {
        "templates": [
          {
            "id": "tmpl_booking_001",
            "name": "예약 확정 알림",
            "category": "booking",
            "channels": ["push", "kakao"],
            "content": {
              "title": "예약이 확정되었습니다",
              "message": "{{date}} {{time}} {{branch}}점 {{service}} 예약이 확정되었습니다.",
              "kakao_template_code": "booking_confirm_v2"
            },
            "variables": ["date", "time", "branch", "service", "staff_name"],
            "is_active": true,
            "usage_count": 5234,
            "last_used": "2025-01-15T10:30:00Z"
          }
        ],
        "total": 45
      }

POST /api/v1/notifications/test
  Description: 테스트 알림 발송
  Request:
    {
      "channel": "push",
      "template_id": "tmpl_booking_001",
      "variables": {
        "date": "1월 20일",
        "time": "14:00",
        "branch": "강남",
        "service": "네일아트",
        "staff_name": "김네일"
      },
      "target_device": "fcm_token_123"  # 특정 디바이스로만 발송
    }
  Response:
    200 OK:
      {
        "status": "sent",
        "channel": "push",
        "delivered": true,
        "preview": {
          "title": "예약이 확정되었습니다",
          "message": "1월 20일 14:00 강남점 네일아트 예약이 확정되었습니다."
        },
        "delivery_report": {
          "sent_at": "2025-01-15T11:45:00Z",
          "delivered_at": "2025-01-15T11:45:02Z"
        }
      }
```

---

#### 10. 실시간 문의 API (Chat)

**LLM 기반 챗봇 & 실시간 상담**
- AI 챗봇 자동 응답
- 관리자 실시간 상담 연결
- 대화 이력 저장

```yaml
POST /api/v1/chat/sessions
  Description: 채팅 세션 시작
  Request:
    {
      "type": "ai",  # ai, human, hybrid
      "purpose": "booking_inquiry",  # booking_inquiry, general, complaint, technical
      "initial_message": "예약 문의드립니다",
      "user_context": {
        "current_page": "/bookings",
        "previous_bookings": true,
        "preferred_branch": "branch_123"
      }
    }
  Response:
    201 Created:
      {
        "session_id": "chat_550e8400-e29b-41d4-a716",
        "type": "ai",
        "status": "active",
        "agent": {
          "type": "ai",
          "name": "가라벨 AI 어시스턴트",
          "avatar": "https://s3.../ai-assistant.png"
        },
        "greeting": "안녕하세요! 예약 관련해서 도와드리겠습니다. 어떤 서비스를 예약하고 싶으신가요?",
        "suggested_actions": [
          "네일아트 예약",
          "예약 확인",
          "예약 변경",
          "직원 선택"
        ],
        "created_at": "2025-01-15T12:00:00Z"
      }

POST /api/v1/chat/sessions/{id}/messages
  Description: 메시지 전송
  Request:
    {
      "content": "1월 20일 오후 2시에 강남점에서 네일아트 예약하고 싶어요",
      "type": "text",  # text, image, file
      "attachments": []
    }
  Response:
    200 OK:
      {
        "message_id": "msg_123",
        "session_id": "chat_550e8400-e29b-41d4-a716",
        "sender": "user",
        "content": "1월 20일 오후 2시에 강남점에서 네일아트 예약하고 싶어요",
        "timestamp": "2025-01-15T12:00:30Z",
        "ai_response": {
          "message_id": "msg_124",
          "sender": "ai",
          "content": "1월 20일 오후 2시 강남점 네일아트 예약을 확인하겠습니다.",
          "timestamp": "2025-01-15T12:00:32Z",
          "function_calls": [
            {
              "name": "check_availability",
              "parameters": {
                "branch_id": "branch_123",
                "service": "nail_art",
                "date": "2025-01-20",
                "time": "14:00"
              },
              "result": {
                "available": true,
                "staff": [
                  {
                    "id": "staff_123",
                    "name": "김네일",
                    "rating": 4.8
                  },
                  {
                    "id": "staff_456",
                    "name": "박네일",
                    "rating": 4.6
                  }
                ]
              }
            }
          ],
          "follow_up": {
            "content": "해당 시간에 예약 가능합니다! 김네일(평점 4.8) 또는 박네일(평점 4.6) 직원 중 선택하시겠어요?",
            "suggested_actions": [
              {
                "label": "김네일 선택",
                "action": "select_staff",
                "data": {"staff_id": "staff_123"}
              },
              {
                "label": "박네일 선택",
                "action": "select_staff",
                "data": {"staff_id": "staff_456"}
              },
              {
                "label": "상관없음",
                "action": "any_staff"
              }
            ]
          }
        }
      }

GET /api/v1/chat/sessions/{id}/messages
  Description: 메시지 목록 조회
  Query Parameters:
    - limit: 메시지 개수 (default: 50)
    - before: 특정 메시지 ID 이전
    - after: 특정 메시지 ID 이후
  Response:
    200 OK:
      {
        "session_id": "chat_550e8400-e29b-41d4-a716",
        "messages": [
          {
            "message_id": "msg_120",
            "sender": "ai",
            "content": "안녕하세요! 예약 관련해서 도와드리겠습니다.",
            "timestamp": "2025-01-15T12:00:00Z"
          },
          {
            "message_id": "msg_121",
            "sender": "user",
            "content": "네일아트 예약하고 싶어요",
            "timestamp": "2025-01-15T12:00:15Z"
          }
        ],
        "has_more": false,
        "total_messages": 10
      }

WebSocket /api/v1/chat/ws
  Description: 실시간 채팅 WebSocket 연결
  Connection:
    URL: wss://api.garavel.com/v1/chat/ws
    Headers:
      Authorization: Bearer {token}
      X-Session-ID: chat_550e8400-e29b-41d4-a716

  Client → Server Messages:
    {
      "type": "message",
      "content": "안녕하세요",
      "attachments": []
    }

    {
      "type": "typing",
      "is_typing": true
    }

    {
      "type": "read",
      "message_id": "msg_123"
    }

  Server → Client Messages:
    {
      "type": "message",
      "message_id": "msg_125",
      "sender": "ai",
      "content": "네, 말씀하세요!",
      "timestamp": "2025-01-15T12:01:00Z"
    }

    {
      "type": "agent_typing",
      "is_typing": true,
      "agent": "ai"
    }

    {
      "type": "agent_joined",
      "agent": {
        "id": "admin_123",
        "name": "김상담원",
        "type": "human"
      }
    }

    {
      "type": "session_transferred",
      "from": "ai",
      "to": "human",
      "agent": {
        "name": "김상담원"
      }
    }

POST /api/v1/chat/sessions/{id}/handover
  Description: 상담원 연결 요청
  Request:
    {
      "reason": "complex_issue",  # complex_issue, ai_failure, user_request
      "priority": "normal",  # low, normal, high, urgent
      "message": "AI가 이해하지 못하는 복잡한 문의입니다"
    }
  Response:
    200 OK:
      {
        "status": "queued",
        "queue_position": 3,
        "estimated_wait_time": 180,  # seconds
        "message": "상담원 연결을 요청했습니다. 현재 대기 순번은 3번입니다.",
        "available_agents": 2
      }

POST /api/v1/chat/sessions/{id}/close
  Description: 세션 종료
  Request:
    {
      "reason": "resolved",  # resolved, abandoned, timeout
      "resolution_details": "예약 완료됨"
    }
  Response:
    200 OK:
      {
        "session_id": "chat_550e8400-e29b-41d4-a716",
        "status": "closed",
        "duration": 300,  # seconds
        "messages_count": 15,
        "resolution": "resolved",
        "summary": {
          "purpose": "booking_inquiry",
          "outcome": "booking_created",
          "booking_id": "book_789"
        },
        "transcript_url": "/api/v1/chat/sessions/chat_550e8400/transcript"
      }

GET /api/v1/chat/sessions/{id}/transcript
  Description: 대화 내역 다운로드
  Query Parameters:
    - format: json|pdf|txt (default: json)
  Response:
    200 OK (JSON):
      {
        "session": {
          "id": "chat_550e8400-e29b-41d4-a716",
          "created_at": "2025-01-15T12:00:00Z",
          "closed_at": "2025-01-15T12:05:00Z",
          "duration": 300
        },
        "participants": [
          {
            "type": "user",
            "id": "user_123",
            "name": "홍길동"
          },
          {
            "type": "ai",
            "name": "가라벨 AI"
          }
        ],
        "messages": [
          {
            "timestamp": "2025-01-15T12:00:00Z",
            "sender": "ai",
            "content": "안녕하세요!"
          }
        ],
        "outcome": {
          "resolved": true,
          "action_taken": "booking_created",
          "booking_id": "book_789"
        }
      }

    200 OK (PDF/TXT):
      Content-Type: application/pdf or text/plain
      Content-Disposition: attachment; filename="chat_transcript_2025-01-15.pdf"
      [Binary PDF data or plain text]

POST /api/v1/chat/feedback
  Description: 상담 만족도 평가
  Request:
    {
      "session_id": "chat_550e8400-e29b-41d4-a716",
      "rating": 5,  # 1-5
      "categories": {
        "response_speed": 5,
        "accuracy": 4,
        "helpfulness": 5,
        "overall": 5
      },
      "comment": "빠르고 정확한 답변 감사합니다",
      "would_recommend": true,
      "improvement_suggestions": ""
    }
  Response:
    200 OK:
      {
        "feedback_id": "fb_123",
        "message": "소중한 의견 감사합니다!",
        "rewards": {
          "points_earned": 50,
          "total_points": 1250
        }
      }
```

---

#### 11. 즐겨찾기 API (Favorites)

**즐겨찾기 관리**
- 지점, 직원, 서비스 즐겨찾기
- 즐겨찾기 그룹 관리

```yaml
GET /api/v1/favorites
  Description: 즐겨찾기 목록 조회
  Query Parameters:
    - type: branch|staff|service|all
    - group_id: 그룹 ID
    - sort: created_at|name|usage_count
    - page: 페이지 번호
    - size: 페이지 크기
  Response:
    200 OK:
      {
        "favorites": [
          {
            "id": "fav_123",
            "type": "branch",
            "target": {
              "id": "branch_123",
              "name": "강남점",
              "address": "서울시 강남구 테헤란로 123",
              "phone": "02-1234-5678",
              "rating": 4.8,
              "image": "https://s3.../branches/gangnam.jpg",
              "distance": 1.2,  # km, 사용자 위치 기반
              "is_open": true
            },
            "group": {
              "id": "group_456",
              "name": "자주 가는 지점"
            },
            "notes": "집에서 가장 가까운 지점",
            "usage_count": 15,
            "last_used": "2025-01-10T14:00:00Z",
            "created_at": "2024-12-01T10:00:00Z"
          },
          {
            "id": "fav_456",
            "type": "staff",
            "target": {
              "id": "staff_123",
              "name": "김네일",
              "nickname": "Kelly",
              "branch": {
                "id": "branch_123",
                "name": "강남점"
              },
              "position": "수석 네일리스트",
              "rating": 4.9,
              "specialties": ["젤네일", "아트"],
              "profile_image": "https://s3.../staff/kelly.jpg",
              "next_available": "2025-01-16T10:00:00Z"
            },
            "group": null,
            "notes": "항상 친절하고 실력이 좋음",
            "usage_count": 8,
            "last_used": "2025-01-05T15:00:00Z",
            "created_at": "2024-11-15T09:00:00Z"
          },
          {
            "id": "fav_789",
            "type": "service",
            "target": {
              "id": "service_123",
              "name": "프렌치 네일아트",
              "category": "nail_art",
              "price": 45000,
              "duration": 90,  # minutes
              "description": "우아한 프렌치 네일아트",
              "image": "https://s3.../services/french.jpg",
              "popularity_rank": 3
            },
            "group": {
              "id": "group_789",
              "name": "좋아하는 디자인"
            },
            "notes": "결혼식 때 했던 디자인",
            "usage_count": 3,
            "last_used": "2024-12-20T11:00:00Z",
            "created_at": "2024-10-10T14:30:00Z"
          }
        ],
        "groups": [
          {
            "id": "group_456",
            "name": "자주 가는 지점",
            "count": 3,
            "color": "#FF6B6B"
          },
          {
            "id": "group_789",
            "name": "좋아하는 디자인",
            "count": 5,
            "color": "#4ECDC4"
          }
        ],
        "pagination": {
          "total": 12,
          "page": 1,
          "size": 10,
          "total_pages": 2
        },
        "summary": {
          "total_favorites": 12,
          "by_type": {
            "branch": 3,
            "staff": 4,
            "service": 5
          }
        }
      }

POST /api/v1/favorites
  Description: 즐겨찾기 추가
  Request:
    {
      "type": "branch",  # branch, staff, service
      "target_id": "branch_456",
      "group_id": "group_456",  # optional
      "notes": "회사 근처 지점"  # optional
    }
  Response:
    201 Created:
      {
        "id": "fav_890",
        "type": "branch",
        "target": {
          "id": "branch_456",
          "name": "역삼점",
          "address": "서울시 강남구 역삼동 456"
        },
        "group": {
          "id": "group_456",
          "name": "자주 가는 지점"
        },
        "notes": "회사 근처 지점",
        "created_at": "2025-01-15T14:00:00Z",
        "message": "즐겨찾기에 추가되었습니다"
      }
    409 Conflict:
      {
        "error": "ALREADY_FAVORITED",
        "message": "이미 즐겨찾기에 추가된 항목입니다",
        "existing_favorite_id": "fav_123"
      }

DELETE /api/v1/favorites/{id}
  Description: 즐겨찾기 삭제
  Response:
    200 OK:
      {
        "message": "즐겨찾기가 삭제되었습니다",
        "deleted_id": "fav_123"
      }

POST /api/v1/favorites/groups
  Description: 즐겨찾기 그룹 생성
  Request:
    {
      "name": "VIP 직원들",
      "description": "특별 관리 직원 목록",
      "color": "#9B59B6",  # optional, hex color
      "icon": "star"  # optional
    }
  Response:
    201 Created:
      {
        "id": "group_999",
        "name": "VIP 직원들",
        "description": "특별 관리 직원 목록",
        "color": "#9B59B6",
        "icon": "star",
        "count": 0,
        "created_at": "2025-01-15T14:30:00Z"
      }

PATCH /api/v1/favorites/groups/{id}
  Description: 그룹 정보 수정
  Request:
    {
      "name": "최애 직원들",
      "color": "#E74C3C"
    }
  Response:
    200 OK:
      {
        "id": "group_999",
        "name": "최애 직원들",
        "description": "특별 관리 직원 목록",
        "color": "#E74C3C",
        "icon": "star",
        "count": 3,
        "updated_at": "2025-01-15T15:00:00Z"
      }

DELETE /api/v1/favorites/groups/{id}
  Description: 그룹 삭제
  Query Parameters:
    - move_to: 다른 그룹 ID (optional, 지정하지 않으면 그룹 없음으로 이동)
  Response:
    200 OK:
      {
        "message": "그룹이 삭제되었습니다",
        "deleted_group_id": "group_456",
        "affected_favorites": 5,
        "moved_to": null
      }

POST /api/v1/favorites/{id}/move
  Description: 즐겨찾기 그룹 이동
  Request:
    {
      "group_id": "group_789"  # null이면 그룹 없음으로 이동
    }
  Response:
    200 OK:
      {
        "id": "fav_123",
        "previous_group": {
          "id": "group_456",
          "name": "자주 가는 지점"
        },
        "current_group": {
          "id": "group_789",
          "name": "좋아하는 디자인"
        },
        "message": "그룹이 변경되었습니다"
      }

POST /api/v1/favorites/bulk
  Description: 여러 항목 일괄 즐겨찾기 추가
  Request:
    {
      "items": [
        {
          "type": "branch",
          "target_id": "branch_111"
        },
        {
          "type": "staff",
          "target_id": "staff_222"
        }
      ],
      "group_id": "group_456"  # optional, 모든 항목에 적용
    }
  Response:
    201 Created:
      {
        "added": [
          {
            "id": "fav_901",
            "type": "branch",
            "target_id": "branch_111"
          },
          {
            "id": "fav_902",
            "type": "staff",
            "target_id": "staff_222"
          }
        ],
        "skipped": [],  # 이미 즐겨찾기된 항목
        "total_added": 2,
        "message": "2개 항목이 즐겨찾기에 추가되었습니다"
      }
```

---

#### 12. 관리자 전용 API (Admin)

**마스터 관리자 기능**
- 전체 시스템 관리
- 통계 및 리포트
- 사용자/지점/직원 전체 관리

```yaml
# 대시보드 & 통계

GET /api/v1/admin/dashboard
  Description: 관리자 대시보드 통계
  Query Parameters:
    - period: today|week|month|year
    - timezone: Asia/Seoul (default)
  Response:
    200 OK:
      {
        "period": {
          "start": "2025-01-01T00:00:00Z",
          "end": "2025-01-15T23:59:59Z"
        },
        "summary": {
          "total_revenue": 125000000,
          "revenue_growth": 15.3,  # % compared to previous period
          "total_bookings": 3420,
          "booking_growth": 12.1,
          "active_users": 15234,
          "new_users": 523,
          "active_branches": 12,
          "average_rating": 4.7
        },
        "real_time": {
          "current_bookings": 45,
          "online_users": 234,
          "pending_approvals": 8,
          "unresolved_complaints": 3
        },
        "charts": {
          "revenue_trend": [
            {"date": "2025-01-01", "amount": 8500000},
            {"date": "2025-01-02", "amount": 9200000}
          ],
          "booking_trend": [
            {"date": "2025-01-01", "count": 215},
            {"date": "2025-01-02", "count": 223}
          ],
          "popular_services": [
            {"name": "젤네일", "count": 1234, "percentage": 36.1},
            {"name": "네일아트", "count": 987, "percentage": 28.9}
          ],
          "branch_performance": [
            {"name": "강남점", "revenue": 35000000, "bookings": 890},
            {"name": "역삼점", "revenue": 28000000, "bookings": 720}
          ]
        },
        "alerts": [
          {
            "type": "warning",
            "message": "서초점 재고 부족 (네일 리무버)",
            "timestamp": "2025-01-15T10:00:00Z"
          },
          {
            "type": "info",
            "message": "신규 지점 관리자 승인 대기",
            "timestamp": "2025-01-15T09:00:00Z"
          }
        ]
      }

GET /api/v1/admin/analytics/revenue
  Description: 매출 상세 분석
  Query Parameters:
    - date_from: 시작일 (YYYY-MM-DD)
    - date_to: 종료일 (YYYY-MM-DD)
    - group_by: day|week|month|branch|service
    - branch_id: 특정 지점 ID (optional)
  Response:
    200 OK:
      {
        "period": {
          "from": "2025-01-01",
          "to": "2025-01-15"
        },
        "total_revenue": 125000000,
        "breakdown": {
          "by_service": [
            {
              "service": "젤네일",
              "revenue": 45000000,
              "count": 1234,
              "average_price": 36485
            },
            {
              "service": "네일아트",
              "revenue": 38000000,
              "count": 844,
              "average_price": 45024
            }
          ],
          "by_branch": [
            {
              "branch": "강남점",
              "revenue": 35000000,
              "growth": 12.5
            }
          ],
          "by_payment_method": {
            "card": 95000000,
            "cash": 20000000,
            "transfer": 10000000
          }
        },
        "trends": {
          "daily": [
            {
              "date": "2025-01-15",
              "revenue": 9500000,
              "bookings": 245,
              "average_transaction": 38776
            }
          ],
          "peak_hours": [
            {"hour": 14, "revenue": 12000000},
            {"hour": 15, "revenue": 11500000}
          ],
          "peak_days": [
            {"day": "saturday", "revenue": 28000000},
            {"day": "sunday", "revenue": 25000000}
          ]
        },
        "forecasting": {
          "next_week_estimated": 32000000,
          "confidence": 0.85
        }
      }

# 사용자 관리

GET /api/v1/admin/users
  Description: 전체 사용자 목록 조회
  Query Parameters:
    - search: 검색어 (이름, 이메일, 전화번호)
    - status: active|suspended|deleted
    - role: user|branch_admin|master_admin
    - joined_after: 가입일 필터
    - branch_id: 특정 지점 사용자
    - sort: created_at|last_login|booking_count
    - page: 페이지 번호
    - size: 페이지 크기
  Response:
    200 OK:
      {
        "users": [
          {
            "id": "user_123",
            "email": "user@example.com",
            "name": "홍길동",
            "phone": "010-1234-5678",
            "role": "user",
            "status": "active",
            "profile": {
              "birthdate": "1990-01-15",
              "gender": "male",
              "preferred_branch": "강남점",
              "membership_level": "gold"
            },
            "statistics": {
              "total_bookings": 45,
              "total_spent": 1850000,
              "last_booking": "2025-01-10",
              "average_rating_given": 4.8
            },
            "created_at": "2024-06-15T10:00:00Z",
            "last_login": "2025-01-15T09:30:00Z",
            "login_count": 234
          }
        ],
        "pagination": {
          "total": 15234,
          "page": 1,
          "size": 50,
          "total_pages": 305
        },
        "summary": {
          "total_users": 15234,
          "active_users": 14890,
          "suspended_users": 44,
          "new_this_month": 523
        }
      }

PATCH /api/v1/admin/users/{id}
  Description: 사용자 정보 강제 수정
  Request:
    {
      "name": "홍길동",
      "email": "newemail@example.com",
      "phone": "010-9876-5432",
      "role": "branch_admin",
      "status": "active",
      "membership_level": "platinum",
      "notes": "VIP 고객으로 업그레이드"
    }
  Response:
    200 OK:
      {
        "id": "user_123",
        "message": "사용자 정보가 수정되었습니다",
        "updated_fields": ["email", "role", "membership_level"],
        "audit_log": {
          "admin_id": "admin_456",
          "action": "user_update",
          "timestamp": "2025-01-15T14:30:00Z"
        }
      }

POST /api/v1/admin/users/{id}/suspend
  Description: 사용자 계정 정지
  Request:
    {
      "reason": "policy_violation",  # policy_violation, fraud, request, other
      "description": "반복적인 노쇼 및 허위 예약",
      "duration_days": 30,  # null for permanent
      "notify_user": true
    }
  Response:
    200 OK:
      {
        "user_id": "user_123",
        "status": "suspended",
        "suspended_until": "2025-02-14T14:30:00Z",
        "reason": "policy_violation",
        "active_bookings_cancelled": 2,
        "notification_sent": true,
        "message": "계정이 정지되었습니다"
      }

# 지점 관리

POST /api/v1/admin/branches
  Description: 새 지점 등록
  Request:
    {
      "name": "선릉점",
      "address": {
        "street": "서울시 강남구 선릉로 123",
        "detail": "선릉빌딩 2층",
        "postal_code": "06150",
        "coordinates": {
          "latitude": 37.5048,
          "longitude": 127.0495
        }
      },
      "contact": {
        "phone": "02-555-1234",
        "email": "seolleung@garavel.com",
        "kakao_channel": "@garavel_seolleung"
      },
      "business_hours": {
        "weekdays": {"open": "09:00", "close": "20:00"},
        "saturday": {"open": "10:00", "close": "18:00"},
        "sunday": {"open": "10:00", "close": "17:00"},
        "holidays": "closed"
      },
      "facilities": ["parking", "wheelchair_access", "wifi", "coffee"],
      "capacity": {
        "nail_stations": 8,
        "pedicure_stations": 4,
        "waiting_seats": 10
      },
      "manager_id": "admin_789"
    }
  Response:
    201 Created:
      {
        "id": "branch_999",
        "name": "선릉점",
        "status": "preparing",  # preparing, active, suspended
        "created_at": "2025-01-15T15:00:00Z",
        "activation_checklist": [
          {"item": "manager_assigned", "completed": true},
          {"item": "staff_hired", "completed": false},
          {"item": "inventory_stocked", "completed": false},
          {"item": "payment_system", "completed": false}
        ],
        "message": "지점이 등록되었습니다"
      }

POST /api/v1/admin/branches/{id}/suspend
  Description: 지점 영업 정지
  Request:
    {
      "reason": "maintenance",  # maintenance, violation, emergency, other
      "description": "리모델링 공사",
      "expected_resume_date": "2025-02-01",
      "redirect_branch_id": "branch_123",  # 대체 지점
      "auto_cancel_bookings": false,
      "notification_message": "선릉점이 리모델링으로 인해 임시 휴업합니다."
    }
  Response:
    200 OK:
      {
        "branch_id": "branch_999",
        "status": "suspended",
        "suspended_until": "2025-02-01",
        "affected_bookings": {
          "total": 145,
          "rescheduled": 98,
          "cancelled": 47
        },
        "notifications_sent": 145,
        "message": "지점 영업이 정지되었습니다"
      }

# 시스템 설정

GET /api/v1/admin/settings
  Description: 시스템 전체 설정 조회
  Response:
    200 OK:
      {
        "general": {
          "site_name": "Garavel",
          "timezone": "Asia/Seoul",
          "currency": "KRW",
          "language": "ko",
          "maintenance_mode": false
        },
        "booking": {
          "advance_booking_days": 30,
          "min_booking_hours": 2,
          "cancellation_hours": 24,
          "no_show_penalty": true,
          "max_bookings_per_user": 5
        },
        "payment": {
          "payment_methods": ["card", "cash", "transfer"],
          "require_prepayment": false,
          "prepayment_percentage": 30,
          "refund_policy": "full_refund_24h"
        },
        "notification": {
          "reminder_hours": [24, 2],
          "marketing_opt_in_default": false,
          "sms_provider": "twilio",
          "email_provider": "sendgrid"
        },
        "security": {
          "password_min_length": 8,
          "two_factor_required": false,
          "session_timeout_minutes": 60,
          "max_login_attempts": 5
        },
        "features": {
          "ai_chatbot": true,
          "ar_nail": true,
          "loyalty_program": true,
          "referral_program": true
        }
      }

POST /api/v1/admin/maintenance
  Description: 시스템 점검 모드 설정
  Request:
    {
      "enabled": true,
      "start_time": "2025-01-20T02:00:00Z",
      "end_time": "2025-01-20T04:00:00Z",
      "message": "시스템 업그레이드를 위한 정기 점검입니다.",
      "allow_admin_access": true,
      "auto_disable": true,
      "notification_channels": ["push", "sms", "email"]
    }
  Response:
    200 OK:
      {
        "maintenance_mode": true,
        "scheduled": {
          "start": "2025-01-20T02:00:00Z",
          "end": "2025-01-20T04:00:00Z",
          "duration_minutes": 120
        },
        "notifications": {
          "sent": 15234,
          "channels": ["push", "sms", "email"]
        },
        "message": "점검 모드가 예약되었습니다"
      }

POST /api/v1/admin/broadcast
  Description: 전체 공지 발송
  Request:
    {
      "title": "설날 특별 이벤트",
      "message": "설날을 맞이하여 전 서비스 30% 할인 이벤트를 진행합니다!",
      "type": "event",  # notice, event, emergency, maintenance
      "priority": "normal",  # low, normal, high, urgent
      "target": {
        "scope": "all",  # all, active_users, branch_users
        "filters": {
          "membership_level": ["gold", "platinum"],
          "last_active_days": 30
        }
      },
      "channels": ["push", "in_app"],
      "schedule_at": null,  # null for immediate
      "expires_at": "2025-02-10T23:59:59Z",
      "action": {
        "type": "link",
        "url": "/events/lunar-new-year-2025"
      }
    }
  Response:
    201 Created:
      {
        "broadcast_id": "bcast_123",
        "status": "sent",
        "recipients": {
          "total": 8945,
          "by_channel": {
            "push": 7823,
            "in_app": 8945
          }
        },
        "delivery": {
          "sent": 8945,
          "delivered": 8943,
          "failed": 2,
          "pending": 0
        },
        "message": "공지가 발송되었습니다"
      }
```

---

#### 13. 지점 관리자 API (Branch Admin)

**지점별 관리 기능**
- 해당 지점만 관리 가능
- 예약, 직원, 재고, 요금 관리

```yaml
# 지점 대시보드

GET /api/v1/branch-admin/dashboard
  Description: 지점 대시보드 통계
  Response:
    200 OK:
      {
        "branch": {
          "id": "branch_123",
          "name": "강남점",
          "status": "active",
          "today_date": "2025-01-15"
        },
        "today_summary": {
          "revenue": 2850000,
          "bookings": {
            "total": 32,
            "completed": 20,
            "in_progress": 3,
            "upcoming": 9,
            "cancelled": 2
          },
          "staff_on_duty": 8,
          "occupancy_rate": 0.75
        },
        "week_summary": {
          "revenue": 18500000,
          "revenue_target": 20000000,
          "achievement_rate": 0.925,
          "total_bookings": 185,
          "new_customers": 23
        },
        "real_time": {
          "current_service": {
            "booking_id": "book_789",
            "customer": "김고객",
            "service": "젤네일",
            "staff": "김네일",
            "started_at": "2025-01-15T14:00:00Z",
            "estimated_end": "2025-01-15T15:00:00Z"
          },
          "waiting_customers": 2,
          "next_available_slot": "2025-01-15T15:30:00Z"
        },
        "alerts": [
          {
            "type": "low_stock",
            "message": "OPI Red 젤 폴리시 재고 부족 (2개 남음)",
            "action": "발주 필요"
          },
          {
            "type": "staff",
            "message": "박네일 직원 15:00 휴식 시간",
            "time": "15:00-15:30"
          }
        ],
        "quick_stats": {
          "average_service_time": 65,  # minutes
          "customer_satisfaction": 4.8,
          "repeat_customer_rate": 0.68,
          "no_show_rate": 0.03
        }
      }

GET /api/v1/branch-admin/analytics
  Description: 지점 상세 통계 분석
  Query Parameters:
    - period: today|week|month|quarter|year
    - compare_to: previous|last_year
  Response:
    200 OK:
      {
        "period": {
          "current": {
            "from": "2025-01-01",
            "to": "2025-01-15"
          },
          "comparison": {
            "from": "2024-12-15",
            "to": "2024-12-31"
          }
        },
        "revenue": {
          "current": 32000000,
          "previous": 28000000,
          "growth": 14.3,
          "by_service": [
            {
              "service": "젤네일",
              "amount": 12000000,
              "percentage": 37.5,
              "growth": 15.2
            }
          ],
          "by_day_of_week": [
            {"day": "monday", "average": 3800000},
            {"day": "saturday", "average": 6200000}
          ]
        },
        "customers": {
          "total": 523,
          "new": 89,
          "returning": 434,
          "churn_rate": 0.12,
          "lifetime_value": 385000,
          "top_customers": [
            {
              "id": "user_456",
              "name": "이고객",
              "visits": 12,
              "total_spent": 540000
            }
          ]
        },
        "staff_performance": [
          {
            "id": "staff_123",
            "name": "김네일",
            "revenue": 4500000,
            "bookings": 78,
            "rating": 4.9,
            "productivity": 0.92
          }
        ],
        "service_popularity": [
          {
            "service": "젤네일",
            "bookings": 234,
            "trend": "increasing"
          }
        ]
      }

# 예약 관리

GET /api/v1/branch-admin/bookings
  Description: 지점 예약 목록
  Query Parameters:
    - date: 특정 날짜 (YYYY-MM-DD)
    - status: pending|confirmed|in_progress|completed|cancelled
    - staff_id: 직원별 필터
    - service_type: 서비스별 필터
    - page: 페이지 번호
    - size: 페이지 크기
  Response:
    200 OK:
      {
        "date": "2025-01-15",
        "bookings": [
          {
            "id": "book_789",
            "customer": {
              "id": "user_123",
              "name": "홍길동",
              "phone": "010-1234-5678",
              "membership": "gold",
              "visit_count": 15
            },
            "service": {
              "id": "service_123",
              "name": "젤네일",
              "duration": 60,
              "price": 35000
            },
            "staff": {
              "id": "staff_123",
              "name": "김네일"
            },
            "time_slot": {
              "date": "2025-01-15",
              "start": "14:00",
              "end": "15:00"
            },
            "status": "confirmed",
            "payment": {
              "status": "pending",
              "method": null,
              "amount": 35000
            },
            "notes": "빨간색 젤네일 원함",
            "created_at": "2025-01-10T10:00:00Z"
          }
        ],
        "summary": {
          "total": 32,
          "by_status": {
            "pending": 2,
            "confirmed": 9,
            "in_progress": 3,
            "completed": 18,
            "cancelled": 0
          },
          "estimated_revenue": 1120000
        },
        "pagination": {
          "total": 32,
          "page": 1,
          "size": 20,
          "total_pages": 2
        }
      }

GET /api/v1/branch-admin/bookings/calendar
  Description: 예약 캘린더 뷰
  Query Parameters:
    - date: 기준 날짜 (YYYY-MM-DD)
    - view: day|week|month
  Response:
    200 OK:
      {
        "view": "day",
        "date": "2025-01-15",
        "time_slots": [
          {
            "time": "09:00",
            "bookings": [
              {
                "staff_id": "staff_123",
                "staff_name": "김네일",
                "booking": {
                  "id": "book_901",
                  "customer": "박고객",
                  "service": "네일아트",
                  "duration": 90,
                  "status": "confirmed"
                }
              },
              {
                "staff_id": "staff_456",
                "staff_name": "이네일",
                "booking": null  # 예약 가능
              }
            ]
          },
          {
            "time": "10:30",
            "bookings": [
              {
                "staff_id": "staff_123",
                "staff_name": "김네일",
                "booking": {
                  "id": "book_902",
                  "customer": "최고객",
                  "service": "젤네일",
                  "duration": 60,
                  "status": "in_progress"
                }
              }
            ]
          }
        ],
        "staff_schedules": [
          {
            "staff_id": "staff_123",
            "name": "김네일",
            "working_hours": {
              "start": "09:00",
              "end": "18:00"
            },
            "breaks": [
              {"start": "12:00", "end": "13:00"}
            ],
            "bookings": 6,
            "availability": ["11:30-12:00", "16:00-18:00"]
          }
        ]
      }

POST /api/v1/branch-admin/bookings/{id}/confirm
  Description: 예약 확인/승인
  Request:
    {
      "staff_id": "staff_123",
      "confirmed_time": "14:00",
      "notes": "고객 요청사항 확인됨",
      "send_notification": true
    }
  Response:
    200 OK:
      {
        "booking_id": "book_789",
        "status": "confirmed",
        "staff": {
          "id": "staff_123",
          "name": "김네일"
        },
        "notification": {
          "sent": true,
          "channels": ["push", "kakao"],
          "message": "예약이 확정되었습니다"
        },
        "message": "예약이 확인되었습니다"
      }

# 직원 관리

POST /api/v1/branch-admin/staff/{id}/schedule
  Description: 직원 스케줄 설정
  Request:
    {
      "date": "2025-01-20",
      "type": "regular",  # regular, overtime, leave
      "shifts": [
        {
          "start": "09:00",
          "end": "18:00",
          "breaks": [
            {"start": "12:00", "end": "13:00", "type": "lunch"}
          ]
        }
      ],
      "repeat": {
        "enabled": true,
        "pattern": "weekly",  # daily, weekly, monthly
        "days": ["monday", "tuesday", "wednesday", "thursday", "friday"],
        "end_date": "2025-02-28"
      }
    }
  Response:
    200 OK:
      {
        "staff_id": "staff_123",
        "schedules_created": 35,
        "period": {
          "from": "2025-01-20",
          "to": "2025-02-28"
        },
        "conflicts": [],
        "message": "스케줄이 설정되었습니다"
      }

# 재고 관리

POST /api/v1/branch-admin/inventory/order
  Description: 재고 발주 요청
  Request:
    {
      "supplier": "OPI Korea",
      "items": [
        {
          "item_id": "inv_123",
          "name": "OPI Red 젤 폴리시",
          "current_stock": 2,
          "order_quantity": 20,
          "unit_price": 18000
        },
        {
          "item_id": "inv_456",
          "name": "네일 리무버",
          "current_stock": 3,
          "order_quantity": 30,
          "unit_price": 5000
        }
      ],
      "urgency": "normal",  # urgent, normal
      "delivery_date": "2025-01-18",
      "payment_method": "transfer",
      "notes": "오전 배송 요청"
    }
  Response:
    201 Created:
      {
        "order_id": "order_123",
        "order_number": "BR123-PO-2025-0115-001",
        "status": "pending_approval",
        "total_amount": 510000,
        "items_count": 2,
        "estimated_delivery": "2025-01-18",
        "approval_required": true,
        "approver": {
          "role": "master_admin",
          "notified": true
        },
        "message": "발주 요청이 생성되었습니다. 승인 대기중입니다."
      }

# 요금 관리

POST /api/v1/branch-admin/pricing
  Description: 서비스 요금 설정
  Request:
    {
      "service_id": "service_999",
      "name": "프리미엄 네일아트",
      "category": "nail_art",
      "base_price": 65000,
      "duration": 120,  # minutes
      "pricing_rules": {
        "member_discount": {
          "gold": 10,  # %
          "platinum": 15,
          "vip": 20
        },
        "time_based": [
          {
            "days": ["saturday", "sunday"],
            "surcharge": 10  # %
          },
          {
            "hours": ["18:00-20:00"],
            "surcharge": 5
          }
        ]
      },
      "options": [
        {
          "name": "큐빅 추가",
          "price": 5000,
          "per_unit": true
        }
      ],
      "effective_date": "2025-01-20"
    }
  Response:
    201 Created:
      {
        "pricing_id": "price_888",
        "service_id": "service_999",
        "status": "scheduled",
        "effective_date": "2025-01-20",
        "current_price": 60000,
        "new_price": 65000,
        "price_change": 8.3,  # %
        "message": "요금이 설정되었습니다. 1월 20일부터 적용됩니다."
      }

POST /api/v1/branch-admin/pricing/promotions
  Description: 프로모션 설정
  Request:
    {
      "name": "신년 특별 할인",
      "type": "percentage",  # percentage, fixed_amount, buy_one_get_one
      "discount_value": 20,  # 20%
      "conditions": {
        "services": ["service_123", "service_456"],
        "min_amount": 50000,
        "valid_days": ["weekday"],
        "time_slots": ["10:00-14:00"]
      },
      "period": {
        "start": "2025-01-15",
        "end": "2025-01-31"
      },
      "usage_limit": {
        "per_customer": 2,
        "total": 100
      },
      "code": "NEWYEAR2025",
      "auto_apply": false
    }
  Response:
    201 Created:
      {
        "promotion_id": "promo_777",
        "code": "NEWYEAR2025",
        "status": "active",
        "valid_from": "2025-01-15",
        "valid_until": "2025-01-31",
        "estimated_impact": {
          "revenue_reduction": 1200000,
          "expected_bookings": 80
        },
        "message": "프로모션이 생성되었습니다"
      }

# 후기 관리

POST /api/v1/branch-admin/reviews/{id}/reply
  Description: 후기 답변 작성
  Request:
    {
      "content": "소중한 후기 감사합니다! 더 나은 서비스로 보답하겠습니다.",
      "is_public": true,
      "follow_up_action": {
        "type": "coupon",  # coupon, points, none
        "value": 5000,
        "message": "다음 방문시 5,000원 할인 쿠폰을 드렸습니다"
      }
    }
  Response:
    201 Created:
      {
        "reply_id": "reply_666",
        "review_id": "review_123",
        "status": "published",
        "follow_up": {
          "action_taken": "coupon",
          "coupon_code": "SORRY5000",
          "sent_to_customer": true
        },
        "message": "답변이 등록되었습니다"
      }

# 실시간 문의

GET /api/v1/branch-admin/chat/sessions
  Description: 지점 관련 문의 목록
  Query Parameters:
    - status: waiting|active|closed
    - priority: low|normal|high|urgent
    - date_from: 시작일
    - date_to: 종료일
  Response:
    200 OK:
      {
        "sessions": [
          {
            "id": "chat_555",
            "customer": {
              "id": "user_789",
              "name": "정고객",
              "membership": "gold"
            },
            "topic": "예약 변경 문의",
            "status": "waiting",
            "priority": "normal",
            "wait_time": 45,  # seconds
            "ai_summary": "1월 20일 예약을 22일로 변경 희망",
            "last_message": {
              "content": "예약 날짜를 변경하고 싶어요",
              "timestamp": "2025-01-15T14:45:30Z"
            },
            "created_at": "2025-01-15T14:44:45Z"
          }
        ],
        "summary": {
          "total_waiting": 3,
          "average_wait_time": 120,
          "urgent_count": 1
        }
      }

POST /api/v1/branch-admin/chat/sessions/{id}/join
  Description: 상담 세션 참여
  Request:
    {
      "agent_name": "김매니저",
      "greeting": "안녕하세요, 강남점 김매니저입니다. 무엇을 도와드릴까요?"
    }
  Response:
    200 OK:
      {
        "session_id": "chat_555",
        "status": "active",
        "agent": {
          "id": "admin_123",
          "name": "김매니저",
          "branch": "강남점"
        },
        "customer_notified": true,
        "ai_handover": {
          "summary": "예약 변경 요청 - 1월 20일 → 22일",
          "context": {
            "current_booking": {
              "id": "book_999",
              "date": "2025-01-20",
              "service": "젤네일"
            },
            "suggested_action": "22일 같은 시간 예약 가능"
          }
        },
        "message": "상담이 시작되었습니다"
      }
```

---

#### 14. AI CAPTCHA API

**AI 기반 보안 인증**
- OCR, 이미지 세그멘테이션, NLP 문제
- 난이도 동적 조절
- 세션 기반 검증

```yaml
POST /api/v1/captcha/start
  Description: CAPTCHA 세션 시작
  Request:
    {
      "purpose": "login",  # login, register, payment, admin_login
      "difficulty": "medium",  # easy, medium, hard (optional)
      "user_ip": "192.168.1.1"  # optional, 서버에서 자동 감지
    }
  Response:
    200 OK:
      {
        "session_id": "cap_550e8400-e29b-41d4-a716-446655440000",
        "expires_at": "2025-01-15T10:30:00Z",
        "challenge": {
          "type": "ocr",  # ocr, segmentation, nlp
          "question": "아래 영수증에서 합계 금액만 숫자로 입력해주세요",
          "image_url": "https://s3.../captcha/receipt_abc123.png",
          "audio_url": null,  # 접근성을 위한 오디오 CAPTCHA
          "step": 1,
          "total_steps": 3,
          "hint": null  # easy 난이도에서만 제공
        }
      }
    429 Too Many Requests:
      {
        "error": "RATE_LIMIT_EXCEEDED",
        "message": "너무 많은 CAPTCHA 요청입니다",
        "retry_after": 60
      }

POST /api/v1/captcha/validate
  Description: CAPTCHA 답변 검증
  Request:
    {
      "session_id": "cap_550e8400-e29b-41d4-a716-446655440000",
      "answer": "125000",
      "timestamp": "2025-01-15T10:25:00Z"
    }
  Response:
    200 OK (진행 중):
      {
        "is_correct": true,
        "score": 33.3,
        "step": 2,
        "total_steps": 3,
        "next_challenge": {
          "type": "segmentation",
          "question": "아래 사진에서 자동차가 몇 대 보이나요?",
          "image_url": "https://s3.../captcha/traffic_xyz789.png",
          "allowed_variance": 1  # ±1 허용
        }
      }
    200 OK (완료):
      {
        "is_correct": true,
        "passed": true,
        "score": 100,
        "verification_token": "eyJhbGciOiJIUzI1NiIsInR5cCI6IkpXVCJ9...",
        "token_expires_at": "2025-01-15T10:35:00Z"
      }
    400 Bad Request:
      {
        "is_correct": false,
        "score": 66.6,
        "step": 3,
        "total_steps": 3,
        "attempts_remaining": 1,
        "message": "틀렸습니다. 다시 시도해주세요"
      }
    410 Gone:
      {
        "error": "SESSION_EXPIRED",
        "message": "CAPTCHA 세션이 만료되었습니다"
      }

GET /api/v1/captcha/session/{session_id}
  Description: CAPTCHA 세션 상태 조회
  Response:
    200 OK:
      {
        "session_id": "cap_550e8400-e29b-41d4-a716-446655440000",
        "status": "in_progress",  # pending, in_progress, passed, failed
        "current_step": 2,
        "total_steps": 3,
        "score": 66.6,
        "expires_at": "2025-01-15T10:30:00Z",
        "attempts": 2,
        "max_attempts": 3
      }

POST /api/v1/captcha/refresh
  Description: 새 문제 요청 (같은 세션 유지)
  Request:
    {
      "session_id": "cap_550e8400-e29b-41d4-a716-446655440000",
      "reason": "too_difficult"  # too_difficult, cannot_see, audio_needed
    }
  Response:
    200 OK:
      {
        "session_id": "cap_550e8400-e29b-41d4-a716-446655440000",
        "new_challenge": {
          "type": "nlp",
          "question": "다음 문장에서 틀린 맞춤법을 찾아 올바르게 입력하세요: '오늘 날씨가 정말 좋와요'",
          "step": 2,
          "total_steps": 3
        },
        "refresh_count": 1,
        "max_refresh": 3
      }
    400 Bad Request:
      {
        "error": "MAX_REFRESH_EXCEEDED",
        "message": "최대 새로고침 횟수를 초과했습니다"
      }

GET /api/v1/captcha/verify/{token}
  Description: CAPTCHA 통과 토큰 검증
  Headers:
    X-Client-IP: 192.168.1.1  # optional
  Response:
    200 OK:
      {
        "valid": true,
        "purpose": "login",
        "issued_at": "2025-01-15T10:25:00Z",
        "expires_at": "2025-01-15T10:35:00Z",
        "session_id": "cap_550e8400-e29b-41d4-a716-446655440000"
      }
    401 Unauthorized:
      {
        "valid": false,
        "error": "INVALID_TOKEN",
        "message": "유효하지 않은 토큰입니다"
      }
```

---

#### 15. 이미지 AI API

**네일 AR & 배송 부피 추정**
- 비동기 처리 (Celery)
- 진행 상태 조회
- 결과 캐싱

```yaml
POST /api/v1/image-ai/nail-ar
  Description: 네일 AR 처리 요청
  Headers:
    Authorization: Bearer {access_token}
    Content-Type: multipart/form-data
  Request:
    {
      "image": File (최대 10MB, jpg/png),
      "nail_design_id": "design_123",
      "options": {
        "detect_both_hands": true,
        "enhance_quality": true,
        "apply_smoothing": true
      }
    }
  Response:
    202 Accepted:
      {
        "job_id": "job_ar_550e8400-e29b-41d4-a716-446655440000",
        "status": "queued",
        "message": "처리가 시작되었습니다",
        "estimated_time_seconds": 10,
        "queue_position": 3
      }
    400 Bad Request:
      {
        "error": "INVALID_IMAGE",
        "message": "손이 감지되지 않았습니다. 손이 잘 보이는 사진을 업로드해주세요"
      }
    413 Payload Too Large:
      {
        "error": "FILE_TOO_LARGE",
        "message": "파일 크기는 10MB를 초과할 수 없습니다"
      }

GET /api/v1/image-ai/nail-ar/{job_id}
  Description: 네일 AR 처리 상태 조회
  Headers:
    Authorization: Bearer {access_token}
  Response:
    200 OK (처리 중):
      {
        "job_id": "job_ar_550e8400-e29b-41d4-a716-446655440000",
        "status": "processing",  # queued, processing, completed, failed
        "progress": 65,
        "current_step": "applying_nail_design",
        "steps_completed": [
          "image_preprocessing",
          "hand_detection",
          "nail_segmentation"
        ],
        "estimated_remaining_seconds": 3
      }
    200 OK (완료):
      {
        "job_id": "job_ar_550e8400-e29b-41d4-a716-446655440000",
        "status": "completed",
        "result": {
          "processed_image_url": "https://s3.../nail_ar/result_abc123.png",
          "thumbnail_url": "https://s3.../nail_ar/thumb_abc123.png",
          "detected_hands": 2,
          "nail_positions": [
            {"hand": "left", "finger": "thumb", "x": 120, "y": 230},
            {"hand": "left", "finger": "index", "x": 150, "y": 220},
            // ... 나머지 손가락들
          ],
          "confidence_score": 0.92,
          "processing_time_seconds": 8.5,
          "metadata": {
            "design_applied": "design_123",
            "color_accuracy": 0.95,
            "edge_quality": 0.89
          }
        },
        "expires_at": "2025-01-22T10:30:00Z"  # 결과 만료 시간
      }
    200 OK (실패):
      {
        "job_id": "job_ar_550e8400-e29b-41d4-a716-446655440000",
        "status": "failed",
        "error": "PROCESSING_FAILED",
        "message": "이미지 처리 중 오류가 발생했습니다",
        "failed_at": "2025-01-15T10:25:30Z",
        "retry_available": true
      }

POST /api/v1/image-ai/volume-estimate
  Description: 배송 물품 부피/무게 추정
  Headers:
    Authorization: Bearer {access_token}
    Content-Type: multipart/form-data
  Request:
    {
      "image": File,
      "reference_object": "credit_card",  # credit_card, a4_paper, coin_500won
      "object_count": 3,  # optional, 예상 물체 개수
      "package_type": "box"  # box, bag, envelope, pallet
    }
  Response:
    202 Accepted:
      {
        "job_id": "job_vol_550e8400-e29b-41d4-a716-446655440000",
        "status": "queued",
        "message": "부피 추정을 시작합니다",
        "estimated_time_seconds": 5
      }

GET /api/v1/image-ai/volume-estimate/{job_id}
  Description: 부피 추정 결과 조회
  Response:
    200 OK (완료):
      {
        "job_id": "job_vol_550e8400-e29b-41d4-a716-446655440000",
        "status": "completed",
        "result": {
          "detected_objects": [
            {
              "id": 1,
              "class": "cardboard_box",
              "dimensions": {
                "width_cm": 30,
                "height_cm": 20,
                "depth_cm": 25
              },
              "volume_cm3": 15000,
              "estimated_weight_kg": 2.5,
              "confidence": 0.89,
              "bounding_box": [100, 150, 400, 450]
            },
            {
              "id": 2,
              "class": "plastic_bag",
              "volume_cm3": 5000,
              "estimated_weight_kg": 1.2,
              "confidence": 0.76
            }
          ],
          "total_volume_cm3": 20000,
          "total_weight_kg": 3.7,
          "recommended_vehicle": "다마스",
          "vehicle_options": [
            {"type": "오토바이", "suitable": false, "reason": "부피 초과"},
            {"type": "다마스", "suitable": true, "load_percentage": 45},
            {"type": "1톤 트럭", "suitable": true, "load_percentage": 15}
          ],
          "processing_time_seconds": 4.2,
          "reference_object_detected": true
        }
      }

POST /api/v1/image-ai/nail-designs
  Description: 네일 디자인 업로드
  Headers:
    Authorization: Bearer {admin_token}
    Content-Type: multipart/form-data
  Request:
    {
      "design_image": File,
      "name": "2025 봄 체리블라썸",
      "category": "seasonal",  # basic, seasonal, premium, custom
      "tags": ["봄", "벚꽃", "핑크"],
      "price": 5000,
      "is_active": true
    }
  Response:
    201 Created:
      {
        "design_id": "design_550e8400-e29b-41d4-a716-446655440000",
        "name": "2025 봄 체리블라썸",
        "image_url": "https://s3.../designs/design_abc123.png",
        "thumbnail_url": "https://s3.../designs/thumb_abc123.png",
        "created_at": "2025-01-15T10:30:00Z"
      }

GET /api/v1/image-ai/nail-designs
  Description: 네일 디자인 목록 조회
  Query Parameters:
    category: seasonal
    tags: 봄,핑크  # comma separated
    is_active: true
    page: 1
    limit: 20
  Response:
    200 OK:
      {
        "total": 42,
        "page": 1,
        "limit": 20,
        "designs": [
          {
            "design_id": "design_123",
            "name": "2025 봄 체리블라썸",
            "category": "seasonal",
            "image_url": "https://s3.../designs/design_abc123.png",
            "thumbnail_url": "https://s3.../designs/thumb_abc123.png",
            "tags": ["봄", "벚꽃", "핑크"],
            "price": 5000,
            "usage_count": 234,
            "rating": 4.8
          }
        ]
      }
```

---

## 외부 서비스 통합

### 1. Slack 통합

Slack을 알림 및 모니터링 채널로 활용합니다.

#### 사용 목적
- **에러 알림**: 서버 에러 발생 시 실시간 알림
- **예약 알림**: 신규 예약, 취소 등 중요 이벤트
- **모니터링**: 일일 통계, 시스템 상태
- **관리자 알림**: 관리자가 처리해야 할 이벤트

#### Slack App 설정

```bash
# 1. Slack App 생성
https://api.slack.com/apps → Create New App

# 2. OAuth Permissions 설정
Bot Token Scopes:
  - chat:write
  - chat:write.public
  - files:write
  - incoming-webhook

# 3. Incoming Webhook 활성화
Activate Incoming Webhooks → Add New Webhook to Workspace

# 4. Bot Token 복사 (xoxb-...)
```

#### 구현

```python
# app/services/slack_service.py
import httpx
from app.config import settings

class SlackService:
    def __init__(self):
        self.webhook_url = settings.SLACK_WEBHOOK_URL
        self.bot_token = settings.SLACK_BOT_TOKEN

    async def send_message(
        self,
        channel: str,
        message: str,
        blocks: list = None,
        thread_ts: str = None
    ):
        """Slack 메시지 전송"""
        async with httpx.AsyncClient() as client:
            response = await client.post(
                "https://slack.com/api/chat.postMessage",
                headers={
                    "Authorization": f"Bearer {self.bot_token}",
                    "Content-Type": "application/json"
                },
                json={
                    "channel": channel,
                    "text": message,
                    "blocks": blocks,
                    "thread_ts": thread_ts
                }
            )
            return response.json()

    async def send_error_alert(self, error: Exception, context: dict):
        """에러 알림"""
        blocks = [
            {
                "type": "header",
                "text": {
                    "type": "plain_text",
                    "text": "🚨 서버 에러 발생"
                }
            },
            {
                "type": "section",
                "fields": [
                    {"type": "mrkdwn", "text": f"*에러:*\n{str(error)}"},
                    {"type": "mrkdwn", "text": f"*타입:*\n{type(error).__name__}"},
                    {"type": "mrkdwn", "text": f"*시간:*\n{context.get('timestamp')}"},
                    {"type": "mrkdwn", "text": f"*경로:*\n{context.get('path')}"}
                ]
            },
            {
                "type": "section",
                "text": {
                    "type": "mrkdwn",
                    "text": f"```{context.get('traceback', '')}```"
                }
            }
        ]

        await self.send_message(
            channel=settings.SLACK_ERROR_CHANNEL,
            message=f"에러 발생: {str(error)}",
            blocks=blocks
        )

    async def send_booking_notification(self, booking: dict):
        """예약 알림"""
        blocks = [
            {
                "type": "section",
                "text": {
                    "type": "mrkdwn",
                    "text": f"📅 *신규 예약*\n" \
                            f"• 고객: {booking['user_name']}\n" \
                            f"• 지점: {booking['branch_name']}\n" \
                            f"• 서비스: {booking['service_type']}\n" \
                            f"• 시간: {booking['scheduled_at']}\n" \
                            f"• 금액: {booking['price']:,}원"
                }
            },
            {
                "type": "actions",
                "elements": [
                    {
                        "type": "button",
                        "text": {"type": "plain_text", "text": "승인"},
                        "style": "primary",
                        "value": booking['id']
                    },
                    {
                        "type": "button",
                        "text": {"type": "plain_text", "text": "거절"},
                        "style": "danger",
                        "value": booking['id']
                    }
                ]
            }
        ]

        await self.send_message(
            channel=settings.SLACK_BOOKING_CHANNEL,
            message=f"신규 예약: {booking['user_name']}",
            blocks=blocks
        )

    async def send_daily_report(self, stats: dict):
        """일일 리포트"""
        blocks = [
            {
                "type": "header",
                "text": {
                    "type": "plain_text",
                    "text": f"📊 일일 리포트 - {stats['date']}"
                }
            },
            {
                "type": "section",
                "fields": [
                    {"type": "mrkdwn", "text": f"*예약 수:*\n{stats['total_bookings']}"},
                    {"type": "mrkdwn", "text": f"*매출:*\n{stats['total_revenue']:,}원"},
                    {"type": "mrkdwn", "text": f"*신규 회원:*\n{stats['new_users']}"},
                    {"type": "mrkdwn", "text": f"*CAPTCHA 통과율:*\n{stats['captcha_pass_rate']}%"}
                ]
            }
        ]

        await self.send_message(
            channel=settings.SLACK_REPORT_CHANNEL,
            message=f"일일 리포트: {stats['date']}",
            blocks=blocks
        )

# app/middleware/error_handler.py
from fastapi import Request
from app.services.slack_service import SlackService
import traceback

slack = SlackService()

@app.exception_handler(Exception)
async def global_exception_handler(request: Request, exc: Exception):
    # Slack 알림
    await slack.send_error_alert(exc, {
        'timestamp': datetime.utcnow().isoformat(),
        'path': request.url.path,
        'method': request.method,
        'traceback': traceback.format_exc()
    })

    return JSONResponse(
        status_code=500,
        content={"error": "Internal server error"}
    )
```

#### Celery Task로 스케줄링

```python
# app/tasks/notification_tasks.py
from celery import Celery
from app.services.slack_service import SlackService

@celery.task
def send_daily_report():
    """매일 자정에 리포트 전송"""
    slack = SlackService()
    stats = calculate_daily_stats()
    slack.send_daily_report(stats)

# Celery Beat 스케줄
from celery.schedules import crontab

celery.conf.beat_schedule = {
    'daily-report': {
        'task': 'app.tasks.notification_tasks.send_daily_report',
        'schedule': crontab(hour=0, minute=0)  # 매일 자정
    }
}
```

### 2. FCM (Firebase Cloud Messaging) 통합

모바일 푸시 알림을 위한 FCM 연동.

#### Firebase 프로젝트 설정

```bash
# 1. Firebase Console에서 프로젝트 생성
https://console.firebase.google.com/

# 2. 서비스 계정 키 다운로드
프로젝트 설정 → 서비스 계정 → 새 비공개 키 생성
→ serviceAccountKey.json 다운로드

# 3. FCM API 활성화
```

#### 구현

```python
# requirements.txt
firebase-admin==6.5.0

# app/services/fcm_service.py
import firebase_admin
from firebase_admin import credentials, messaging
from app.config import settings

class FCMService:
    def __init__(self):
        # Firebase Admin SDK 초기화
        cred = credentials.Certificate(settings.FIREBASE_CREDENTIALS_PATH)
        if not firebase_admin._apps:
            firebase_admin.initialize_app(cred)

    async def send_notification(
        self,
        token: str,
        title: str,
        body: str,
        data: dict = None,
        image_url: str = None
    ) -> str:
        """단일 기기에 푸시 알림 전송"""
        message = messaging.Message(
            notification=messaging.Notification(
                title=title,
                body=body,
                image=image_url
            ),
            data=data or {},
            token=token,
            android=messaging.AndroidConfig(
                priority='high',
                notification=messaging.AndroidNotification(
                    sound='default',
                    color='#FF0000'
                )
            ),
            apns=messaging.APNSConfig(
                payload=messaging.APNSPayload(
                    aps=messaging.Aps(
                        sound='default',
                        badge=1
                    )
                )
            )
        )

        try:
            response = messaging.send(message)
            return response  # message ID
        except Exception as e:
            print(f"FCM 전송 실패: {e}")
            raise

    async def send_multicast(
        self,
        tokens: list[str],
        title: str,
        body: str,
        data: dict = None
    ) -> dict:
        """여러 기기에 푸시 알림 전송"""
        message = messaging.MulticastMessage(
            notification=messaging.Notification(
                title=title,
                body=body
            ),
            data=data or {},
            tokens=tokens
        )

        response = messaging.send_multicast(message)
        return {
            'success_count': response.success_count,
            'failure_count': response.failure_count
        }

    async def send_topic(
        self,
        topic: str,
        title: str,
        body: str,
        data: dict = None
    ):
        """토픽 구독자에게 알림 전송"""
        message = messaging.Message(
            notification=messaging.Notification(
                title=title,
                body=body
            ),
            data=data or {},
            topic=topic
        )

        return messaging.send(message)

    async def subscribe_to_topic(self, tokens: list[str], topic: str):
        """기기를 토픽에 구독"""
        response = messaging.subscribe_to_topic(tokens, topic)
        return response

# app/models/user.py (FCM 토큰 저장)
class User(Base):
    __tablename__ = "users"

    # ... 기존 필드 ...

    fcm_tokens = Column(JSONB, default=[])  # 여러 기기 지원

# app/services/notification_service.py
from app.services.fcm_service import FCMService

class NotificationService:
    def __init__(self):
        self.fcm = FCMService()

    async def send_booking_confirmation(self, user: User, booking: Booking):
        """예약 확정 알림"""
        if not user.fcm_tokens:
            return

        await self.fcm.send_multicast(
            tokens=user.fcm_tokens,
            title="예약이 확정되었습니다",
            body=f"{booking.branch.name} - {booking.scheduled_at.strftime('%m/%d %H:%M')}",
            data={
                'type': 'booking_confirmed',
                'booking_id': str(booking.id),
                'deep_link': f'/bookings/{booking.id}'
            }
        )

    async def send_booking_reminder(self, user: User, booking: Booking):
        """예약 1시간 전 리마인더"""
        await self.fcm.send_multicast(
            tokens=user.fcm_tokens,
            title="예약 1시간 전입니다",
            body=f"{booking.branch.name}에서 곧 예약이 시작됩니다",
            data={
                'type': 'booking_reminder',
                'booking_id': str(booking.id)
            }
        )

    async def broadcast_promotion(self, title: str, message: str):
        """전체 사용자에게 프로모션 알림"""
        await self.fcm.send_topic(
            topic='all_users',
            title=title,
            body=message,
            data={'type': 'promotion'}
        )
```

#### Celery로 예약 리마인더 스케줄링

```python
# app/tasks/notification_tasks.py
from app.services.notification_service import NotificationService
from app.models.booking import Booking
from datetime import datetime, timedelta

@celery.task
def send_booking_reminders():
    """1시간 후 예약에 리마인더 전송"""
    notification_service = NotificationService()

    # 1시간 후 예약 조회
    target_time = datetime.utcnow() + timedelta(hours=1)
    bookings = db.query(Booking).filter(
        Booking.scheduled_at.between(target_time, target_time + timedelta(minutes=5)),
        Booking.status == 'confirmed'
    ).all()

    for booking in bookings:
        notification_service.send_booking_reminder(booking.user, booking)

# Celery Beat 스케줄: 5분마다 체크
celery.conf.beat_schedule['booking-reminders'] = {
    'task': 'app.tasks.notification_tasks.send_booking_reminders',
    'schedule': 300.0  # 5분
}
```

#### 환경 변수 (.env)

```bash
# Slack
SLACK_WEBHOOK_URL=https://hooks.slack.com/services/...
SLACK_BOT_TOKEN=xoxb-...
SLACK_ERROR_CHANNEL=#errors
SLACK_BOOKING_CHANNEL=#bookings
SLACK_REPORT_CHANNEL=#reports

# Firebase
FIREBASE_CREDENTIALS_PATH=/app/serviceAccountKey.json
```

### 3. SMS & 카카오 알림톡 통합

#### SMS 서비스 (Twilio)

**Twilio를 이용한 국제 SMS 전송**

```
# Twilio 설정
1. https://www.twilio.com 가입
2. Phone Number 구매 (한국: +82 지원)
3. Account SID, Auth Token 복사
4. Messaging Service 생성
```

**구현 예시 (주요 로직만)**
```python
# app/services/sms_service.py
from twilio.rest import Client

class SMSService:
    def __init__(self):
        self.client = Client(
            settings.TWILIO_ACCOUNT_SID,
            settings.TWILIO_AUTH_TOKEN
        )

    async def send_sms(self, to_number: str, message: str):
        # 국제 전화번호 포맷 변환
        # 010-1234-5678 → +821012345678
        formatted_number = self._format_kr_number(to_number)

        result = self.client.messages.create(
            body=message,
            from_=settings.TWILIO_PHONE_NUMBER,
            to=formatted_number
        )
        return result.sid
```

#### 카카오 알림톡 (카카오 비즈메시지)

**카카오 알림톡 연동 프로세스**

1. **카카오 비즈니스 채널 개설**
   - 카카오톡 채널 관리자센터 가입
   - 사업자등록증 제출 및 승인
   - 채널 개설 (3-5일 소요)

2. **알림톡 템플릿 등록**
   - 사전 승인된 템플릿만 발송 가능
   - 변수 포함 가능: #{고객명}, #{예약일시}
   - 광고성 내용 불가

3. **발송 대행사 선택**
   - 직접 연동 또는 대행사 API 사용
   - 대행사: 알리고, 솔루션링크, 비즈뿌리오 등

**구현 예시 (알리고 API 기준)**
```python
# app/services/kakao_alimtalk_service.py
class KakaoAlimTalkService:
    def __init__(self):
        self.api_url = "https://kakaoapi.aligo.in/akv10/token/create/30/s/"
        self.sender_key = settings.KAKAO_SENDER_KEY

    async def send_alimtalk(
        self,
        phone: str,
        template_code: str,
        variables: dict
    ):
        # 템플릿에 변수 치환
        message = self._apply_template(template_code, variables)

        payload = {
            "apikey": settings.ALIGO_API_KEY,
            "userid": settings.ALIGO_USER_ID,
            "sender_key": self.sender_key,
            "receiver_1": phone,
            "subject_1": "예약 알림",
            "message_1": message,
            "template_code": template_code
        }

        async with httpx.AsyncClient() as client:
            response = await client.post(self.api_url, data=payload)
            return response.json()

    def _apply_template(self, template_code: str, variables: dict) -> str:
        templates = {
            "BOOKING_CONFIRM": """
                안녕하세요, #{고객명}님!
                예약이 확정되었습니다.

                ■ 예약 정보
                - 지점: #{지점명}
                - 일시: #{예약일시}
                - 서비스: #{서비스명}
                - 담당: #{직원명}

                예약 변경/취소는 앱에서 가능합니다.
            """,
            "BOOKING_REMINDER": """
                #{고객명}님, 예약 시간이 1시간 남았습니다!

                - 지점: #{지점명}
                - 시간: #{예약시간}

                늦지 않게 방문 부탁드립니다.
            """
        }

        message = templates.get(template_code, "")
        for key, value in variables.items():
            message = message.replace(f"#{{{key}}}", str(value))
        return message
```

**통합 알림 서비스**
```python
# app/services/integrated_notification_service.py
class IntegratedNotificationService:
    def __init__(self):
        self.fcm = FCMService()
        self.sms = SMSService()
        self.kakao = KakaoAlimTalkService()
        self.slack = SlackService()

    async def send_booking_notification(
        self,
        user: User,
        booking: Booking,
        notification_type: str
    ):
        # 사용자 알림 설정에 따라 채널 선택
        tasks = []

        if user.notification_settings.get("push", True):
            tasks.append(self.fcm.send_notification(...))

        if user.notification_settings.get("kakao", True):
            tasks.append(self.kakao.send_alimtalk(...))

        if user.notification_settings.get("sms", False):
            tasks.append(self.sms.send_sms(...))

        # 관리자에게는 Slack으로도 전송
        if notification_type == "new_booking":
            tasks.append(self.slack.send_booking_notification(...))

        # 병렬 실행
        await asyncio.gather(*tasks)
```

---

## 모니터링 스택 설정

### 1. 로깅 시스템 (ELK Stack)

**Elasticsearch + Logstash + Kibana**

```yaml
# docker-compose.monitoring.yml
version: '3.8'

services:
  elasticsearch:
    image: docker.elastic.co/elasticsearch/elasticsearch:8.11.0
    environment:
      - discovery.type=single-node
      - ES_JAVA_OPTS=-Xms512m -Xmx512m
      - xpack.security.enabled=false
    ports:
      - "9200:9200"
    volumes:
      - es_data:/usr/share/elasticsearch/data

  logstash:
    image: docker.elastic.co/logstash/logstash:8.11.0
    volumes:
      - ./logstash/pipeline:/usr/share/logstash/pipeline
    ports:
      - "5001:5001"
    depends_on:
      - elasticsearch

  kibana:
    image: docker.elastic.co/kibana/kibana:8.11.0
    environment:
      - ELASTICSEARCH_URL=http://elasticsearch:9200
    ports:
      - "5601:5601"
    depends_on:
      - elasticsearch
```

**Logstash Pipeline 설정**
```ruby
# logstash/pipeline/logstash.conf
input {
  tcp {
    port => 5001
    codec => json
  }

  # FastAPI 로그 수신
  http {
    port => 5002
    codec => json
  }
}

filter {
  # 로그 레벨별 분류
  if [level] == "ERROR" {
    mutate {
      add_tag => [ "error" ]
    }
  }

  # 응답 시간 파싱
  if [response_time] {
    ruby {
      code => "event.set('response_time_ms', event.get('response_time').to_f * 1000)"
    }
  }
}

output {
  elasticsearch {
    hosts => ["elasticsearch:9200"]
    index => "garavel-%{+YYYY.MM.dd}"
  }

  # 에러는 Slack으로도 전송
  if "error" in [tags] {
    http {
      url => "${SLACK_WEBHOOK_URL}"
      http_method => "post"
      format => "json"
      mapping => {
        "text" => "Error: %{message}"
      }
    }
  }
}
```

### 2. 메트릭 모니터링 (Prometheus + Grafana)

**Prometheus 설정**
```yaml
# prometheus/prometheus.yml
global:
  scrape_interval: 15s
  evaluation_interval: 15s

alerting:
  alertmanagers:
    - static_configs:
        - targets:
          - alertmanager:9093

scrape_configs:
  - job_name: 'fastapi'
    static_configs:
      - targets: ['web:8000']
    metrics_path: '/metrics'

  - job_name: 'postgres'
    static_configs:
      - targets: ['postgres-exporter:9187']

  - job_name: 'redis'
    static_configs:
      - targets: ['redis-exporter:9121']

  - job_name: 'node'
    static_configs:
      - targets: ['node-exporter:9100']
```

**FastAPI Prometheus 통합**
```python
# app/middleware/metrics.py
from prometheus_client import Counter, Histogram, generate_latest
import time

# 메트릭 정의
request_count = Counter(
    'http_requests_total',
    'Total HTTP requests',
    ['method', 'endpoint', 'status']
)

request_duration = Histogram(
    'http_request_duration_seconds',
    'HTTP request latency',
    ['method', 'endpoint']
)

@app.middleware("http")
async def prometheus_middleware(request: Request, call_next):
    start_time = time.time()

    response = await call_next(request)

    # 메트릭 기록
    request_count.labels(
        method=request.method,
        endpoint=request.url.path,
        status=response.status_code
    ).inc()

    request_duration.labels(
        method=request.method,
        endpoint=request.url.path
    ).observe(time.time() - start_time)

    return response

# 메트릭 엔드포인트
@app.get("/metrics")
async def get_metrics():
    return Response(generate_latest(), media_type="text/plain")
```

**Grafana 대시보드 설정**
```json
{
  "dashboard": {
    "title": "Garavel Server Monitoring",
    "panels": [
      {
        "title": "Request Rate",
        "targets": [
          {
            "expr": "rate(http_requests_total[5m])"
          }
        ]
      },
      {
        "title": "Response Time (P95)",
        "targets": [
          {
            "expr": "histogram_quantile(0.95, rate(http_request_duration_seconds_bucket[5m]))"
          }
        ]
      },
      {
        "title": "Error Rate",
        "targets": [
          {
            "expr": "rate(http_requests_total{status=~\"5..\"}[5m])"
          }
        ]
      },
      {
        "title": "Active Bookings",
        "targets": [
          {
            "expr": "garavel_active_bookings"
          }
        ]
      }
    ]
  }
}
```

### 3. 로그 집계 (Loki + Promtail)

**더 가벼운 대안: Loki**
```yaml
# docker-compose.loki.yml
services:
  loki:
    image: grafana/loki:2.9.0
    ports:
      - "3100:3100"
    volumes:
      - ./loki/config.yml:/etc/loki/local-config.yaml
      - loki_data:/loki

  promtail:
    image: grafana/promtail:2.9.0
    volumes:
      - /var/log:/var/log:ro
      - ./promtail/config.yml:/etc/promtail/config.yml
      - /var/lib/docker/containers:/var/lib/docker/containers:ro
```

### 4. APM (Application Performance Monitoring)

**Sentry 통합**
```python
# app/main.py
import sentry_sdk
from sentry_sdk.integrations.fastapi import FastApiIntegration
from sentry_sdk.integrations.sqlalchemy import SqlalchemyIntegration

sentry_sdk.init(
    dsn=settings.SENTRY_DSN,
    environment=settings.ENVIRONMENT,
    integrations=[
        FastApiIntegration(transaction_style="endpoint"),
        SqlalchemyIntegration(),
    ],
    traces_sample_rate=0.1,  # 10% 샘플링
    profiles_sample_rate=0.1,
)
```

### 5. 통합 모니터링 Docker Compose

```yaml
# docker-compose.full.yml
version: '3.8'

services:
  # 애플리케이션
  web:
    build: .
    depends_on:
      - postgres
      - redis
      - elasticsearch
    environment:
      - PROMETHEUS_ENABLED=true
      - ELASTIC_APM_ENABLED=true
    labels:
      - "prometheus.io/scrape=true"
      - "prometheus.io/port=8000"

  # 데이터베이스
  postgres:
    image: pgvector/pgvector:pg16
    environment:
      - POSTGRES_DB=garavel
      - POSTGRES_USER=garavel
      - POSTGRES_PASSWORD=garavel
    volumes:
      - postgres_data:/var/lib/postgresql/data

  # 캐시
  redis:
    image: redis:7-alpine
    volumes:
      - redis_data:/data

  # ELK Stack
  elasticsearch:
    image: docker.elastic.co/elasticsearch/elasticsearch:8.11.0
    environment:
      - discovery.type=single-node
      - ES_JAVA_OPTS=-Xms1g -Xmx1g
    volumes:
      - es_data:/usr/share/elasticsearch/data

  kibana:
    image: docker.elastic.co/kibana/kibana:8.11.0
    environment:
      - ELASTICSEARCH_HOSTS=http://elasticsearch:9200
    ports:
      - "5601:5601"

  # Prometheus & Grafana
  prometheus:
    image: prom/prometheus:latest
    volumes:
      - ./prometheus:/etc/prometheus
      - prometheus_data:/prometheus
    command:
      - '--config.file=/etc/prometheus/prometheus.yml'
      - '--storage.tsdb.path=/prometheus'
    ports:
      - "9090:9090"

  grafana:
    image: grafana/grafana:latest
    environment:
      - GF_SECURITY_ADMIN_PASSWORD=admin
      - GF_INSTALL_PLUGINS=redis-datasource
    volumes:
      - grafana_data:/var/lib/grafana
      - ./grafana/dashboards:/etc/grafana/provisioning/dashboards
    ports:
      - "3000:3000"

  # Exporters
  postgres-exporter:
    image: prometheuscommunity/postgres-exporter:latest
    environment:
      - DATA_SOURCE_NAME=postgresql://garavel:garavel@postgres:5432/garavel?sslmode=disable

  redis-exporter:
    image: oliver006/redis_exporter:latest
    environment:
      - REDIS_ADDR=redis://redis:6379

  node-exporter:
    image: prom/node-exporter:latest
    volumes:
      - /proc:/host/proc:ro
      - /sys:/host/sys:ro
      - /:/rootfs:ro

volumes:
  postgres_data:
  redis_data:
  es_data:
  prometheus_data:
  grafana_data:
  loki_data:
```

---

## 프로젝트 구조

```
garavelserver/
├── app/
│   ├── __init__.py
│   ├── main.py                      # FastAPI 앱 진입점
│   ├── config.py                    # 설정 관리 (Pydantic Settings)
│   ├── dependencies.py              # DI 의존성
│   │
│   ├── api/                         # API 라우터
│   │   ├── __init__.py
│   │   ├── v1/
│   │   │   ├── __init__.py
│   │   │   ├── auth.py
│   │   │   ├── bookings.py
│   │   │   ├── branches.py
│   │   │   ├── captcha.py
│   │   │   ├── chat.py
│   │   │   ├── image_ai.py
│   │   │   ├── reviews.py
│   │   │   └── users.py
│   │
│   ├── models/                      # SQLAlchemy 모델
│   │   ├── __init__.py
│   │   ├── base.py
│   │   ├── user.py
│   │   ├── booking.py
│   │   ├── branch.py
│   │   ├── staff.py
│   │   ├── review.py
│   │   ├── captcha_session.py
│   │   └── chat_message.py
│   │
│   ├── schemas/                     # Pydantic 스키마 (Request/Response)
│   │   ├── __init__.py
│   │   ├── auth.py
│   │   ├── booking.py
│   │   ├── captcha.py
│   │   ├── chat.py
│   │   └── image_ai.py
│   │
│   ├── services/                    # 비즈니스 로직
│   │   ├── __init__.py
│   │   ├── auth_service.py
│   │   ├── booking_service.py
│   │   ├── branch_service.py
│   │   ├── payment_service.py
│   │   └── notification_service.py
│   │
│   ├── captcha/                     # AI CAPTCHA 시스템
│   │   ├── __init__.py
│   │   ├── session_manager.py
│   │   ├── ocr_challenge.py
│   │   ├── segmentation_challenge.py
│   │   ├── nlp_challenge.py
│   │   └── scoring.py
│   │
│   ├── image_ai/                    # 이미지 AI 서비스
│   │   ├── __init__.py
│   │   ├── nail_ar.py
│   │   ├── volume_estimator.py
│   │   ├── model_manager.py         # ML 모델 로딩/관리
│   │   └── preprocessing.py
│   │
│   ├── chatbot/                     # LLM 챗봇
│   │   ├── __init__.py
│   │   ├── llm_service.py
│   │   ├── function_registry.py
│   │   ├── intent_parser.py
│   │   ├── context_manager.py
│   │   └── tools/
│   │       ├── __init__.py
│   │       ├── reservation_tools.py
│   │       ├── inquiry_tools.py
│   │       └── branch_tools.py
│   │
│   ├── core/                        # 핵심 유틸리티
│   │   ├── __init__.py
│   │   ├── security.py              # JWT, 암호화
│   │   ├── database.py              # DB 세션 관리
│   │   ├── cache.py                 # Redis 캐싱
│   │   ├── storage.py               # S3/MinIO 파일 저장
│   │   └── exceptions.py            # 커스텀 예외
│   │
│   ├── middleware/                  # 미들웨어
│   │   ├── __init__.py
│   │   ├── auth.py
│   │   ├── rate_limiter.py
│   │   └── logging.py
│   │
│   └── tasks/                       # Celery 백그라운드 작업
│       ├── __init__.py
│       ├── celery_app.py
│       ├── image_processing.py
│       ├── email_tasks.py
│       └── ml_inference.py
│
├── ml_models/                       # ML 모델 파일
│   ├── yolov8n.pt
│   ├── nail_segmentation.pt
│   ├── depth_midas.pt
│   └── embeddings/
│
├── alembic/                         # DB 마이그레이션
│   ├── versions/
│   └── env.py
│
├── tests/                           # 테스트
│   ├── __init__.py
│   ├── test_auth.py
│   ├── test_captcha.py
│   ├── test_booking.py
│   └── test_chatbot.py
│
├── scripts/                         # 유틸리티 스크립트
│   ├── seed_data.py
│   ├── download_models.py
│   └── migrate_db.py
│
├── .env                             # 환경 변수
├── .env.example
├── requirements.txt
├── requirements-dev.txt
├── docker-compose.yml
├── Dockerfile
├── alembic.ini
├── pyproject.toml
├── README.md
├── ARCHITECTURE.md                  # 이 문서
└── CLAUDE.md
```

---

## 배포 아키텍처

### Docker Compose 구성

```yaml
# docker-compose.yml
version: '3.8'

services:
  # FastAPI Application
  api:
    build: .
    ports:
      - "8000:8000"
    environment:
      - DATABASE_URL=postgresql://user:pass@postgres:5432/garavel
      - REDIS_URL=redis://redis:6379/0
      - S3_ENDPOINT=http://minio:9000
    depends_on:
      - postgres
      - redis
      - minio
    volumes:
      - ./ml_models:/app/ml_models
    command: uvicorn app.main:app --host 0.0.0.0 --port 8000

  # Celery Worker
  celery_worker:
    build: .
    command: celery -A app.tasks.celery_app worker --loglevel=info
    environment:
      - DATABASE_URL=postgresql://user:pass@postgres:5432/garavel
      - REDIS_URL=redis://redis:6379/0
    depends_on:
      - redis
      - postgres
    volumes:
      - ./ml_models:/app/ml_models

  # Celery Beat (스케줄러)
  celery_beat:
    build: .
    command: celery -A app.tasks.celery_app beat --loglevel=info
    environment:
      - REDIS_URL=redis://redis:6379/0
    depends_on:
      - redis

  # PostgreSQL
  postgres:
    image: pgvector/pgvector:pg16
    environment:
      - POSTGRES_USER=user
      - POSTGRES_PASSWORD=pass
      - POSTGRES_DB=garavel
    ports:
      - "5432:5432"
    volumes:
      - postgres_data:/var/lib/postgresql/data

  # Redis
  redis:
    image: redis:7-alpine
    ports:
      - "6379:6379"
    volumes:
      - redis_data:/data

  # MinIO (S3 Compatible Storage)
  minio:
    image: minio/minio
    ports:
      - "9000:9000"
      - "9001:9001"
    environment:
      - MINIO_ROOT_USER=admin
      - MINIO_ROOT_PASSWORD=adminpass
    volumes:
      - minio_data:/data
    command: server /data --console-address ":9001"

  # Nginx (Reverse Proxy)
  nginx:
    image: nginx:alpine
    ports:
      - "80:80"
      - "443:443"
    volumes:
      - ./nginx.conf:/etc/nginx/nginx.conf
      - ./ssl:/etc/nginx/ssl
    depends_on:
      - api

  # Qdrant (Vector DB)
  qdrant:
    image: qdrant/qdrant
    ports:
      - "6333:6333"
    volumes:
      - qdrant_data:/qdrant/storage

  # Flower (Celery Monitoring)
  flower:
    build: .
    command: celery -A app.tasks.celery_app flower --port=5555
    ports:
      - "5555:5555"
    environment:
      - REDIS_URL=redis://redis:6379/0
    depends_on:
      - redis
      - celery_worker

volumes:
  postgres_data:
  redis_data:
  minio_data:
  qdrant_data:
```

### Kubernetes 배포 (선택사항)

```yaml
# k8s/deployment.yaml
apiVersion: apps/v1
kind: Deployment
metadata:
  name: garavel-api
spec:
  replicas: 3
  selector:
    matchLabels:
      app: garavel-api
  template:
    metadata:
      labels:
        app: garavel-api
    spec:
      containers:
      - name: api
        image: garavel-api:latest
        ports:
        - containerPort: 8000
        resources:
          requests:
            memory: "512Mi"
            cpu: "500m"
          limits:
            memory: "2Gi"
            cpu: "2000m"
        env:
        - name: DATABASE_URL
          valueFrom:
            secretKeyRef:
              name: garavel-secrets
              key: database-url
        livenessProbe:
          httpGet:
            path: /health
            port: 8000
          initialDelaySeconds: 30
          periodSeconds: 10
```

---

## CI/CD 파이프라인

### GitHub Actions 워크플로우

#### 1. 테스트 & 빌드 (PR 시)

```yaml
# .github/workflows/test.yml
name: Test & Build

on:
  pull_request:
    branches: [main, develop]
  push:
    branches: [main, develop]

jobs:
  test:
    runs-on: ubuntu-latest

    services:
      postgres:
        image: pgvector/pgvector:pg16
        env:
          POSTGRES_USER: test
          POSTGRES_PASSWORD: test
          POSTGRES_DB: garavel_test
        ports:
          - 5432:5432
        options: >-
          --health-cmd pg_isready
          --health-interval 10s
          --health-timeout 5s
          --health-retries 5

      redis:
        image: redis:7-alpine
        ports:
          - 6379:6379

    steps:
      - name: Checkout code
        uses: actions/checkout@v4

      - name: Set up Python 3.13
        uses: actions/setup-python@v5
        with:
          python-version: '3.13'
          cache: 'pip'

      - name: Install dependencies
        run: |
          pip install -r requirements.txt
          pip install -r requirements-dev.txt

      - name: Run linters
        run: |
          black --check .
          flake8 app/ --max-line-length=120
          mypy app/

      - name: Run tests
        env:
          DATABASE_URL: postgresql://test:test@localhost:5432/garavel_test
          REDIS_URL: redis://localhost:6379/0
        run: |
          pytest tests/ -v --cov=app --cov-report=xml

      - name: Upload coverage to Codecov
        uses: codecov/codecov-action@v4
        with:
          files: ./coverage.xml
          fail_ci_if_error: true

  build:
    runs-on: ubuntu-latest
    needs: test

    steps:
      - name: Checkout code
        uses: actions/checkout@v4

      - name: Set up Docker Buildx
        uses: docker/setup-buildx-action@v3

      - name: Build Docker image
        uses: docker/build-push-action@v5
        with:
          context: .
          push: false
          tags: garavel-api:${{ github.sha }}
          cache-from: type=gha
          cache-to: type=gha,mode=max
```

#### 2. 배포 (Main 브랜치 머지 시)

```yaml
# .github/workflows/deploy.yml
name: Deploy to Production

on:
  push:
    branches: [main]

env:
  REGISTRY: ghcr.io
  IMAGE_NAME: ${{ github.repository }}

jobs:
  deploy:
    runs-on: ubuntu-latest
    permissions:
      contents: read
      packages: write

    steps:
      - name: Checkout code
        uses: actions/checkout@v4

      - name: Log in to Container Registry
        uses: docker/login-action@v3
        with:
          registry: ${{ env.REGISTRY }}
          username: ${{ github.actor }}
          password: ${{ secrets.GITHUB_TOKEN }}

      - name: Extract metadata
        id: meta
        uses: docker/metadata-action@v5
        with:
          images: ${{ env.REGISTRY }}/${{ env.IMAGE_NAME }}
          tags: |
            type=ref,event=branch
            type=sha,prefix={{branch}}-

      - name: Build and push Docker image
        uses: docker/build-push-action@v5
        with:
          context: .
          push: true
          tags: ${{ steps.meta.outputs.tags }}
          labels: ${{ steps.meta.outputs.labels }}
          cache-from: type=gha
          cache-to: type=gha,mode=max

      - name: Deploy to Kakao Cloud (k8s)
        uses: tale/kubectl-action@v1
        with:
          base64-kube-config: ${{ secrets.KUBE_CONFIG }}
      - run: |
          kubectl set image deployment/garavel-api \
            garavel-api=${{ env.REGISTRY }}/${{ env.IMAGE_NAME }}:main-${{ github.sha }} \
            -n production
          kubectl rollout status deployment/garavel-api -n production

      - name: Notify Slack on Success
        if: success()
        uses: slackapi/slack-github-action@v1
        with:
          webhook: ${{ secrets.SLACK_WEBHOOK_URL }}
          payload: |
            {
              "text": "✅ 배포 성공: ${{ github.sha }}\n• Branch: main\n• Commit: ${{ github.event.head_commit.message }}"
            }

      - name: Notify Slack on Failure
        if: failure()
        uses: slackapi/slack-github-action@v1
        with:
          webhook: ${{ secrets.SLACK_WEBHOOK_URL }}
          payload: |
            {
              "text": "❌ 배포 실패: ${{ github.sha }}"
            }
```

#### 3. 마이그레이션 (수동 트리거)

```yaml
# .github/workflows/migrate.yml
name: Run Database Migration

on:
  workflow_dispatch:
    inputs:
      environment:
        description: 'Environment to migrate'
        required: true
        type: choice
        options:
          - production
          - staging

jobs:
  migrate:
    runs-on: ubuntu-latest

    steps:
      - name: Checkout code
        uses: actions/checkout@v4

      - name: Set up Python 3.13
        uses: actions/setup-python@v5
        with:
          python-version: '3.13'

      - name: Install dependencies
        run: pip install alembic psycopg2-binary

      - name: Run migrations
        env:
          DATABASE_URL: ${{ secrets.DATABASE_URL }}
        run: |
          alembic upgrade head

      - name: Notify Slack
        uses: slackapi/slack-github-action@v1
        with:
          webhook: ${{ secrets.SLACK_WEBHOOK_URL }}
          payload: |
            {
              "text": "🗄️ Migration 완료: ${{ inputs.environment }}"
            }
```

### Jenkins 파이프라인 (대안)

```groovy
// Jenkinsfile
pipeline {
    agent any

    environment {
        DOCKER_REGISTRY = 'ghcr.io'
        IMAGE_NAME = 'garavelserver'
        KUBECONFIG = credentials('kakao-cloud-kubeconfig')
    }

    stages {
        stage('Checkout') {
            steps {
                checkout scm
            }
        }

        stage('Test') {
            steps {
                script {
                    docker.image('python:3.13').inside('-u root') {
                        sh '''
                            pip install -r requirements.txt
                            pip install -r requirements-dev.txt
                            pytest tests/ -v --cov=app
                        '''
                    }
                }
            }
        }

        stage('Build Docker Image') {
            steps {
                script {
                    def app = docker.build("${DOCKER_REGISTRY}/${IMAGE_NAME}:${BUILD_NUMBER}")
                    docker.withRegistry('https://ghcr.io', 'github-token') {
                        app.push("${BUILD_NUMBER}")
                        app.push("latest")
                    }
                }
            }
        }

        stage('Deploy to Kakao Cloud') {
            when {
                branch 'main'
            }
            steps {
                sh '''
                    kubectl set image deployment/garavel-api \
                        garavel-api=${DOCKER_REGISTRY}/${IMAGE_NAME}:${BUILD_NUMBER} \
                        -n production
                    kubectl rollout status deployment/garavel-api -n production
                '''
            }
        }

        stage('Notify Slack') {
            steps {
                slackSend(
                    color: currentBuild.result == 'SUCCESS' ? 'good' : 'danger',
                    message: "Build #${BUILD_NUMBER} - ${currentBuild.result}\nBranch: ${BRANCH_NAME}"
                )
            }
        }
    }

    post {
        always {
            cleanWs()
        }
    }
}
```

### 카카오 클라우드 배포

#### Kubernetes 설정

```yaml
# k8s/kakao-cloud/namespace.yaml
apiVersion: v1
kind: Namespace
metadata:
  name: garavel-production

---
# k8s/kakao-cloud/secrets.yaml
apiVersion: v1
kind: Secret
metadata:
  name: garavel-secrets
  namespace: garavel-production
type: Opaque
data:
  database-url: <base64-encoded>
  redis-url: <base64-encoded>
  openai-api-key: <base64-encoded>
  slack-webhook: <base64-encoded>

---
# k8s/kakao-cloud/deployment.yaml
apiVersion: apps/v1
kind: Deployment
metadata:
  name: garavel-api
  namespace: garavel-production
spec:
  replicas: 3
  strategy:
    type: RollingUpdate
    rollingUpdate:
      maxSurge: 1
      maxUnavailable: 0
  selector:
    matchLabels:
      app: garavel-api
  template:
    metadata:
      labels:
        app: garavel-api
      annotations:
        prometheus.io/scrape: "true"
        prometheus.io/port: "8000"
    spec:
      containers:
      - name: api
        image: ghcr.io/your-org/garavelserver:latest
        ports:
        - containerPort: 8000
        env:
        - name: DATABASE_URL
          valueFrom:
            secretKeyRef:
              name: garavel-secrets
              key: database-url
        - name: REDIS_URL
          valueFrom:
            secretKeyRef:
              name: garavel-secrets
              key: redis-url
        resources:
          requests:
            memory: "512Mi"
            cpu: "500m"
          limits:
            memory: "2Gi"
            cpu: "2000m"
        livenessProbe:
          httpGet:
            path: /health
            port: 8000
          initialDelaySeconds: 30
          periodSeconds: 10
        readinessProbe:
          httpGet:
            path: /ready
            port: 8000
          initialDelaySeconds: 10
          periodSeconds: 5

---
# k8s/kakao-cloud/service.yaml
apiVersion: v1
kind: Service
metadata:
  name: garavel-api-service
  namespace: garavel-production
spec:
  type: LoadBalancer
  selector:
    app: garavel-api
  ports:
  - protocol: TCP
    port: 80
    targetPort: 8000

---
# k8s/kakao-cloud/hpa.yaml (Auto Scaling)
apiVersion: autoscaling/v2
kind: HorizontalPodAutoscaler
metadata:
  name: garavel-api-hpa
  namespace: garavel-production
spec:
  scaleTargetRef:
    apiVersion: apps/v1
    kind: Deployment
    name: garavel-api
  minReplicas: 3
  maxReplicas: 10
  metrics:
  - type: Resource
    resource:
      name: cpu
      target:
        type: Utilization
        averageUtilization: 70
  - type: Resource
    resource:
      name: memory
      target:
        type: Utilization
        averageUtilization: 80
```

#### 배포 스크립트

```bash
# scripts/deploy-kakao-cloud.sh
#!/bin/bash

set -e

NAMESPACE="garavel-production"
IMAGE_TAG=${1:-latest}

echo "🚀 Deploying to Kakao Cloud (k8s)"

# 1. Kubeconfig 설정
export KUBECONFIG=/path/to/kakao-cloud-kubeconfig.yaml

# 2. Namespace 생성 (처음만)
kubectl create namespace $NAMESPACE --dry-run=client -o yaml | kubectl apply -f -

# 3. Secrets 생성
kubectl create secret generic garavel-secrets \
    --from-literal=database-url="${DATABASE_URL}" \
    --from-literal=redis-url="${REDIS_URL}" \
    --from-literal=openai-api-key="${OPENAI_API_KEY}" \
    -n $NAMESPACE \
    --dry-run=client -o yaml | kubectl apply -f -

# 4. 배포
kubectl apply -f k8s/kakao-cloud/ -n $NAMESPACE

# 5. 이미지 업데이트
kubectl set image deployment/garavel-api \
    garavel-api=ghcr.io/your-org/garavelserver:${IMAGE_TAG} \
    -n $NAMESPACE

# 6. Rollout 상태 확인
kubectl rollout status deployment/garavel-api -n $NAMESPACE

# 7. 서비스 URL 확인
kubectl get svc garavel-api-service -n $NAMESPACE

echo "✅ 배포 완료!"
```

---

## 부하 테스트 (k6)

### k6 설치

```bash
# macOS
brew install k6

# Linux
sudo gpg -k
sudo gpg --no-default-keyring --keyring /usr/share/keyrings/k6-archive-keyring.gpg \
  --keyserver hkp://keyserver.ubuntu.com:80 --recv-keys C5AD17C747E3415A3642D57D77C6C491D6AC1D69
echo "deb [signed-by=/usr/share/keyrings/k6-archive-keyring.gpg] https://dl.k6.io/deb stable main" | \
  sudo tee /etc/apt/sources.list.d/k6.list
sudo apt-get update
sudo apt-get install k6

# Windows
choco install k6
```

### 부하 테스트 시나리오

#### 1. 예약 API 부하 테스트

```javascript
// tests/load/booking_test.js
import http from 'k6/http';
import { check, sleep } from 'k6';
import { Rate } from 'k6/metrics';

// Custom metrics
const errorRate = new Rate('errors');

export const options = {
  stages: [
    { duration: '30s', target: 50 },   // Ramp up to 50 users
    { duration: '1m', target: 100 },   // Ramp up to 100 users
    { duration: '2m', target: 100 },   // Stay at 100 users
    { duration: '30s', target: 0 },    // Ramp down to 0 users
  ],
  thresholds: {
    http_req_duration: ['p(95)<500', 'p(99)<1000'], // 95% < 500ms, 99% < 1s
    http_req_failed: ['rate<0.01'],  // Error rate < 1%
    errors: ['rate<0.1'],
  },
};

const BASE_URL = __ENV.BASE_URL || 'http://localhost:8000';

// 사용자 인증 토큰
function getAuthToken() {
  const loginRes = http.post(`${BASE_URL}/api/v1/auth/login`, JSON.stringify({
    email: 'test@example.com',
    password: 'testpass123'
  }), {
    headers: { 'Content-Type': 'application/json' }
  });

  return loginRes.json('access_token');
}

export function setup() {
  // 테스트 전 준비
  const token = getAuthToken();
  return { token };
}

export default function(data) {
  const headers = {
    'Authorization': `Bearer ${data.token}`,
    'Content-Type': 'application/json'
  };

  // 1. 지점 목록 조회
  let res = http.get(`${BASE_URL}/api/v1/branches`, { headers });
  check(res, {
    'branches listed': (r) => r.status === 200,
    'response time < 300ms': (r) => r.timings.duration < 300
  }) || errorRate.add(1);

  sleep(1);

  // 2. 예약 가능 시간 조회
  const branchId = res.json('branches.0.id');
  res = http.get(
    `${BASE_URL}/api/v1/branches/${branchId}/available-slots?date=2025-02-01`,
    { headers }
  );
  check(res, {
    'slots retrieved': (r) => r.status === 200
  }) || errorRate.add(1);

  sleep(1);

  // 3. 예약 생성
  const bookingPayload = JSON.stringify({
    branch_id: branchId,
    service_type: 'nail',
    scheduled_at: '2025-02-01T14:00:00Z',
    metadata: {}
  });

  res = http.post(`${BASE_URL}/api/v1/bookings`, bookingPayload, { headers });
  check(res, {
    'booking created': (r) => r.status === 200 || r.status === 201,
    'has booking_id': (r) => r.json('id') !== undefined
  }) || errorRate.add(1);

  sleep(2);
}

export function teardown(data) {
  console.log('Load test completed');
}
```

#### 2. AI CAPTCHA 부하 테스트

```javascript
// tests/load/captcha_test.js
import http from 'k6/http';
import { check, sleep } from 'k6';

export const options = {
  vus: 50,  // Virtual Users
  duration: '2m',
  thresholds: {
    http_req_duration: ['p(95)<2000'],  // AI 처리 시간 고려
    http_req_failed: ['rate<0.05'],
  },
};

const BASE_URL = __ENV.BASE_URL || 'http://localhost:8000';

export default function() {
  // 1. CAPTCHA 세션 시작
  let res = http.post(`${BASE_URL}/api/v1/captcha/start`, JSON.stringify({
    purpose: 'login'
  }), {
    headers: { 'Content-Type': 'application/json' }
  });

  check(res, {
    'captcha started': (r) => r.status === 200,
    'has session_id': (r) => r.json('session_id') !== undefined
  });

  const sessionId = res.json('session_id');
  sleep(1);

  // 2. 답변 제출 (3단계)
  const answers = ['125000', '5', '3'];  // OCR, Segmentation, NLP

  for (let i = 0; i < 3; i++) {
    res = http.post(`${BASE_URL}/api/v1/captcha/validate`, JSON.stringify({
      session_id: sessionId,
      answer: answers[i]
    }), {
      headers: { 'Content-Type': 'application/json' }
    });

    check(res, {
      [`step ${i+1} validated`]: (r) => r.status === 200
    });

    sleep(2);
  }
}
```

#### 3. 종합 부하 테스트

```javascript
// tests/load/stress_test.js
import http from 'k6/http';
import { check } from 'k6';

export const options = {
  scenarios: {
    booking_load: {
      executor: 'ramping-vus',
      exec: 'bookingScenario',
      startVUs: 0,
      stages: [
        { duration: '1m', target: 100 },
        { duration: '3m', target: 100 },
        { duration: '1m', target: 0 },
      ],
    },
    captcha_load: {
      executor: 'constant-vus',
      exec: 'captchaScenario',
      vus: 50,
      duration: '5m',
    },
    spike_test: {
      executor: 'ramping-vus',
      exec: 'spikeScenario',
      startVUs: 0,
      stages: [
        { duration: '10s', target: 500 },  // Spike!
        { duration: '1m', target: 500 },
        { duration: '10s', target: 0 },
      ],
      startTime: '3m',
    },
  },
  thresholds: {
    'http_req_duration{scenario:booking_load}': ['p(95)<500'],
    'http_req_duration{scenario:captcha_load}': ['p(95)<2000'],
    'http_req_failed': ['rate<0.02'],
  },
};

const BASE_URL = __ENV.BASE_URL || 'http://localhost:8000';

export function bookingScenario() {
  // 예약 시나리오
  http.get(`${BASE_URL}/api/v1/branches`);
}

export function captchaScenario() {
  // CAPTCHA 시나리오
  http.post(`${BASE_URL}/api/v1/captcha/start`);
}

export function spikeScenario() {
  // Spike 시나리오
  http.get(`${BASE_URL}/health`);
}
```

### 부하 테스트 실행

```bash
# 1. 로컬 환경 테스트
k6 run tests/load/booking_test.js

# 2. 프로덕션 환경 테스트 (주의!)
k6 run --env BASE_URL=https://api.example.com tests/load/booking_test.js

# 3. 결과를 JSON으로 저장
k6 run --out json=results.json tests/load/booking_test.js

# 4. Grafana Cloud에 결과 전송
k6 run --out cloud tests/load/booking_test.js

# 5. HTML 리포트 생성
k6 run tests/load/booking_test.js --out json=results.json
k6-reporter results.json --output results.html
```

### CI/CD에 통합

```yaml
# .github/workflows/load-test.yml
name: Load Test

on:
  schedule:
    - cron: '0 2 * * *'  # 매일 새벽 2시
  workflow_dispatch:

jobs:
  load-test:
    runs-on: ubuntu-latest

    steps:
      - name: Checkout
        uses: actions/checkout@v4

      - name: Install k6
        run: |
          sudo gpg -k
          sudo gpg --no-default-keyring --keyring /usr/share/keyrings/k6-archive-keyring.gpg \
            --keyserver hkp://keyserver.ubuntu.com:80 --recv-keys C5AD17C747E3415A3642D57D77C6C491D6AC1D69
          echo "deb [signed-by=/usr/share/keyrings/k6-archive-keyring.gpg] https://dl.k6.io/deb stable main" | \
            sudo tee /etc/apt/sources.list.d/k6.list
          sudo apt-get update
          sudo apt-get install k6

      - name: Run load tests
        env:
          BASE_URL: ${{ secrets.STAGING_URL }}
        run: |
          k6 run --out json=results.json tests/load/booking_test.js

      - name: Upload results
        uses: actions/upload-artifact@v4
        with:
          name: load-test-results
          path: results.json

      - name: Notify Slack
        uses: slackapi/slack-github-action@v1
        with:
          webhook: ${{ secrets.SLACK_WEBHOOK_URL }}
          payload: |
            {
              "text": "부하 테스트 완료!\n결과: https://github.com/${{ github.repository }}/actions/runs/${{ github.run_id }}"
            }
```

### 성능 목표

```yaml
목표 SLA:
  - 예약 API: p95 < 500ms, p99 < 1s
  - CAPTCHA API: p95 < 2s, p99 < 3s
  - Image AI API: p95 < 10s, p99 < 15s
  - 에러율: < 1%
  - 동시 사용자: 1000명 이상
  - TPS (초당 트랜잭션): 500 이상
```

---

## 보안 전략

### 1. 인증 및 권한

```python
# app/core/security.py
from passlib.context import CryptContext
from jose import JWTError, jwt
from datetime import datetime, timedelta

pwd_context = CryptContext(schemes=["bcrypt"], deprecated="auto")

class SecurityManager:
    def __init__(self):
        self.secret_key = settings.SECRET_KEY
        self.algorithm = "HS256"
        self.access_token_expire_minutes = 30
        self.refresh_token_expire_days = 7

    def create_access_token(self, data: dict) -> str:
        to_encode = data.copy()
        expire = datetime.utcnow() + timedelta(minutes=self.access_token_expire_minutes)
        to_encode.update({"exp": expire, "type": "access"})

        encoded_jwt = jwt.encode(to_encode, self.secret_key, algorithm=self.algorithm)
        return encoded_jwt

    def verify_token(self, token: str) -> dict:
        try:
            payload = jwt.decode(token, self.secret_key, algorithms=[self.algorithm])
            return payload
        except JWTError:
            raise HTTPException(status_code=401, detail="Invalid token")

    def hash_password(self, password: str) -> str:
        return pwd_context.hash(password)

    def verify_password(self, plain_password: str, hashed_password: str) -> bool:
        return pwd_context.verify(plain_password, hashed_password)
```

### 2. Rate Limiting

```python
# app/middleware/rate_limiter.py
from slowapi import Limiter, _rate_limit_exceeded_handler
from slowapi.util import get_remote_address

limiter = Limiter(key_func=get_remote_address, default_limits=["100/minute"])

@app.get("/api/v1/data")
@limiter.limit("10/minute")
async def get_data():
    return {"data": "..."}
```

### 3. 입력 검증

```python
# app/schemas/booking.py
from pydantic import BaseModel, validator, Field
from datetime import datetime

class BookingCreate(BaseModel):
    branch_id: UUID
    service_type: str = Field(..., regex="^(nail|delivery)$")
    scheduled_at: datetime

    @validator('scheduled_at')
    def validate_future_date(cls, v):
        if v < datetime.utcnow():
            raise ValueError('예약 시간은 현재 시간 이후여야 합니다')
        if v > datetime.utcnow() + timedelta(days=90):
            raise ValueError('예약은 90일 이내만 가능합니다')
        return v
```

### 4. CORS 설정

```python
# app/main.py
from fastapi.middleware.cors import CORSMiddleware

app.add_middleware(
    CORSMiddleware,
    allow_origins=[
        "https://example.com",
        "https://admin.example.com"
    ],
    allow_credentials=True,
    allow_methods=["GET", "POST", "PUT", "DELETE", "PATCH"],
    allow_headers=["*"],
    max_age=3600,
)
```

---

## 개발 로드맵

### Phase 1: 기반 인프라 (2주)
- [ ] FastAPI 프로젝트 구조 설정
- [ ] PostgreSQL + Redis 연동
- [ ] Docker Compose 환경 구축
- [ ] 기본 인증 시스템 (JWT)
- [ ] DB 스키마 설계 및 마이그레이션

### Phase 2: AI CAPTCHA (3주)
- [ ] OCR Challenge 구현
  - [ ] EasyOCR 통합
  - [ ] 영수증 이미지 생성 로직
  - [ ] 답변 검증 로직
- [ ] Segmentation Challenge 구현
  - [ ] YOLOv8 통합
  - [ ] 차량 카운팅 로직
  - [ ] 이미지 데이터셋 준비
- [ ] NLP Challenge 구현
  - [ ] Context tracking
  - [ ] 의도 이해 질문 생성
- [ ] Session Manager (Redis)
- [ ] 챗봇 UI 연동
- [ ] 점수 계산 및 통과 로직

### Phase 3: 이미지 AI 서비스 (4주)
- [ ] 네일 AR
  - [ ] MediaPipe Hands 통합
  - [ ] 손톱 영역 세그멘테이션 (U-Net)
  - [ ] 네일 디자인 오버레이
  - [ ] 비동기 작업 큐 (Celery)
- [ ] 배차 부피 추정
  - [ ] YOLOv8 객체 검출
  - [ ] MiDaS Depth Estimation
  - [ ] 부피/무게 계산 알고리즘
  - [ ] 차량 추천 로직
- [ ] ML 모델 관리
  - [ ] 모델 캐싱
  - [ ] GPU 최적화
- [ ] 파일 스토리지 (S3/MinIO)

### Phase 4: LLM 챗봇 (3주)
- [ ] Function Registry 구현
- [ ] OpenAI API 통합
- [ ] Function Calling 구현
- [ ] Tools 개발
  - [ ] 예약 관련 함수
  - [ ] 지점 정보 함수
  - [ ] 문의 응답 함수
- [ ] Context Manager (대화 히스토리)
- [ ] Vector DB (Qdrant) 통합
- [ ] WebSocket 실시간 채팅

### Phase 5: 예약 시스템 (4주)
- [ ] 사용자 페이지
  - [ ] 회원가입/로그인 (폼 + OAuth2)
  - [ ] 예약 생성/조회/수정/취소
  - [ ] 지점 검색 (지도 연동)
  - [ ] 후기 시스템
  - [ ] 알림 (SMS/카카오톡)
- [ ] 관리자 페이지
  - [ ] 마스터 관리자 대시보드
  - [ ] 지점별 관리자 페이지
  - [ ] 예약 관리
  - [ ] 재고 관리
  - [ ] 직원 관리
  - [ ] 통계 및 리포트
- [ ] 결제 연동 (토스페이먼츠/카카오페이)

### Phase 6: 최적화 및 배포 (3주)
- [ ] 외부 서비스 통합
  - [ ] Slack 연동 (에러 알림, 예약 알림, 일일 리포트)
  - [ ] FCM 연동 (푸시 알림)
  - [ ] SMS/카카오톡 알림
- [ ] CI/CD 구축
  - [ ] GitHub Actions 워크플로우 (테스트, 빌드, 배포)
  - [ ] Jenkins 파이프라인 (선택사항)
  - [ ] Docker 이미지 최적화
- [ ] 카카오 클라우드 배포
  - [ ] Kubernetes 클러스터 설정
  - [ ] HPA (Auto Scaling) 구성
  - [ ] Secrets 관리
  - [ ] 배포 스크립트 작성
- [ ] 부하 테스트 (k6)
  - [ ] 예약 API 부하 테스트 시나리오
  - [ ] CAPTCHA API 부하 테스트
  - [ ] 종합 Stress Test
  - [ ] 성능 목표 달성 확인 (p95 < 500ms)
- [ ] 성능 최적화
  - [ ] DB 인덱싱
  - [ ] Redis 캐싱 전략
  - [ ] API 응답 시간 최적화
  - [ ] N+1 쿼리 해결
- [ ] 모니터링
  - [ ] Prometheus + Grafana
  - [ ] Sentry 에러 트래킹
  - [ ] ELK 로깅
  - [ ] Health check 엔드포인트

---

## 단계별 구현 가이드

이 섹션은 **실제 코딩 순서**를 단계별로 안내합니다.

### 🎯 전체 구현 순서 (추천)

```
Step 1: 프로젝트 기본 구조 생성 (10분)
   ↓
Step 2: Docker 개발 환경 구축 (15분)
   ↓
Step 3: FastAPI 기본 앱 + ORM 설정 (20분)
   ↓
Step 4: 인증 시스템 구현 (30분)
   ↓
Step 5: AI CAPTCHA 프로토타입 (1시간)
   ↓
Step 6: 이미지 AI 서비스 (2시간)
   ↓
Step 7: LLM 챗봇 (1시간)
   ↓
Step 8: 예약 시스템 CRUD (1시간)
```

---

### Step 1: 프로젝트 기본 구조 생성

**목표**: FastAPI 프로젝트 뼈대 구축
**소요 시간**: 10분

#### 1.1 디렉토리 구조 생성

```bash
# 프로젝트 루트에서 실행
mkdir -p app/{api/v1,models,schemas,services,core,middleware,tasks,captcha,image_ai,chatbot/tools}
mkdir -p ml_models tests scripts k8s/{kakao-cloud,} alembic/versions
mkdir -p .github/workflows

# 빈 __init__.py 파일 생성
touch app/__init__.py
touch app/api/__init__.py
touch app/api/v1/__init__.py
touch app/models/__init__.py
touch app/schemas/__init__.py
touch app/services/__init__.py
touch app/core/__init__.py
touch app/middleware/__init__.py
touch app/tasks/__init__.py
touch app/captcha/__init__.py
touch app/image_ai/__init__.py
touch app/chatbot/__init__.py
touch app/chatbot/tools/__init__.py
touch tests/__init__.py
```

#### 1.2 requirements.txt 작성

```bash
# requirements.txt
cat > requirements.txt << 'EOF'
# Backend Core
fastapi==0.121.3
uvicorn[standard]==0.38.0
pydantic==2.12.4
pydantic-settings==2.6.1

# Database & ORM
sqlalchemy[asyncio]==2.0.36
asyncpg==0.30.0
alembic==1.14.0
psycopg2-binary==2.9.10
pgvector==0.3.6

# Cache & Queue
redis==5.2.1
celery==5.4.0

# Auth & Security
python-jose[cryptography]==3.3.0
passlib[bcrypt]==1.7.4
authlib==1.3.0
python-multipart==0.0.20

# AI/ML
torch==2.5.1
torchvision==0.20.1
ultralytics==8.3.63
opencv-python==4.10.0.84
pillow==11.1.0
mediapipe==0.10.9
easyocr==1.7.2
transformers==4.48.2
openai==1.59.5
anthropic==0.43.3

# External Services
httpx==0.28.1
firebase-admin==6.5.0

# Monitoring
sentry-sdk==2.19.2

# Utils
python-dotenv==1.0.1
EOF
```

#### 1.3 requirements-dev.txt 작성

```bash
cat > requirements-dev.txt << 'EOF'
# Testing
pytest==8.3.4
pytest-asyncio==0.24.0
pytest-cov==6.0.0
httpx==0.28.1

# Linting & Formatting
black==24.10.0
flake8==7.1.1
mypy==1.13.0
isort==5.13.2

# Development
ipython==8.30.0
ipdb==0.13.13
EOF
```

#### 1.4 .env 템플릿 생성

```bash
cat > .env.example << 'EOF'
# Environment
ENV=development
DEBUG=true

# Database
DATABASE_URL=postgresql+asyncpg://garavel:garavel@localhost:5432/garavel

# Redis
REDIS_URL=redis://localhost:6379/0

# JWT
SECRET_KEY=your-secret-key-change-this-in-production
ALGORITHM=HS256

# OpenAI
OPENAI_API_KEY=sk-your-key-here

# S3/MinIO
S3_ENDPOINT=http://localhost:9000
S3_ACCESS_KEY=minioadmin
S3_SECRET_KEY=minioadmin
S3_BUCKET=garavel

# OAuth2 (optional)
GOOGLE_CLIENT_ID=
GOOGLE_CLIENT_SECRET=
KAKAO_CLIENT_ID=
KAKAO_CLIENT_SECRET=

# Slack (optional)
SLACK_WEBHOOK_URL=
SLACK_BOT_TOKEN=
SLACK_ERROR_CHANNEL=#errors

# Firebase (optional)
FIREBASE_CREDENTIALS_PATH=/app/serviceAccountKey.json

# Sentry (optional)
SENTRY_DSN=
EOF

# 실제 사용할 .env 파일 생성
cp .env.example .env
```

#### 1.5 .gitignore 생성

```bash
cat > .gitignore << 'EOF'
# Python
__pycache__/
*.py[cod]
*$py.class
*.so
.Python
build/
develop-eggs/
dist/
downloads/
eggs/
.eggs/
lib/
lib64/
parts/
sdist/
var/
wheels/
*.egg-info/
.installed.cfg
*.egg

# Virtual Environment
.venv/
venv/
ENV/
env/

# IDE
.vscode/
.idea/
*.swp
*.swo
*~

# Environment
.env
.env.local

# Database
*.db
*.sqlite
*.sqlite3

# ML Models (large files)
ml_models/*.pt
ml_models/*.pth
ml_models/*.onnx

# Logs
*.log
logs/

# OS
.DS_Store
Thumbs.db

# Testing
.coverage
htmlcov/
.pytest_cache/

# Alembic
alembic/versions/*.pyc
EOF
```

#### 1.6 README.md 생성

```bash
cat > README.md << 'EOF'
# Garavel Server

AI 기반 CAPTCHA, 이미지 세그멘테이션, LLM 챗봇을 활용한 예약 시스템 플랫폼

## 🚀 Quick Start

### 1. 환경 설정

```bash
# 가상 환경 생성
python3.13 -m venv .venv
source .venv/bin/activate  # Windows: .venv\Scripts\activate

# 의존성 설치
pip install -r requirements.txt
pip install -r requirements-dev.txt
```

### 2. 환경 변수 설정

```bash
cp .env.example .env
# .env 파일을 수정하여 필요한 API 키 입력
```

### 3. Docker 환경 실행

```bash
docker-compose up -d
```

### 4. 데이터베이스 마이그레이션

```bash
alembic upgrade head
```

### 5. 서버 실행

```bash
uvicorn app.main:app --reload
```

API 문서: http://localhost:8000/docs

## 📚 Documentation

- [Architecture](ARCHITECTURE.md) - 전체 시스템 아키텍처
- [Claude Instructions](CLAUDE.md) - Claude Code 개발 가이드

## 🧪 Testing

```bash
pytest tests/ -v --cov=app
```

## 📦 Tech Stack

- **Backend**: FastAPI + Python 3.13
- **Database**: PostgreSQL 16 (pgvector)
- **Cache**: Redis 7.2
- **AI/ML**: PyTorch, YOLOv8, OpenAI
- **Deploy**: Docker, Kubernetes (Kakao Cloud)
EOF
```

**✅ Step 1 완료! 프로젝트 구조가 생성되었습니다.**

---

### Step 2: Docker 개발 환경 구축

**목표**: PostgreSQL + Redis + MinIO 로컬 환경 구축
**소요 시간**: 15분

#### 2.1 Dockerfile 작성

```dockerfile
# Dockerfile
FROM python:3.13-slim

WORKDIR /app

# System dependencies
RUN apt-get update && apt-get install -y \
    build-essential \
    libpq-dev \
    libgl1-mesa-glx \
    libglib2.0-0 \
    && rm -rf /var/lib/apt/lists/*

# Python dependencies
COPY requirements.txt .
RUN pip install --no-cache-dir -r requirements.txt

# Copy application
COPY . .

# Run application
CMD ["uvicorn", "app.main:app", "--host", "0.0.0.0", "--port", "8000"]
```

#### 2.2 docker-compose.yml 작성

```yaml
# docker-compose.yml
version: '3.8'

services:
  # FastAPI Application
  api:
    build: .
    ports:
      - "8000:8000"
    environment:
      - DATABASE_URL=postgresql+asyncpg://garavel:garavel@postgres:5432/garavel
      - REDIS_URL=redis://redis:6379/0
      - S3_ENDPOINT=http://minio:9000
    depends_on:
      postgres:
        condition: service_healthy
      redis:
        condition: service_started
    volumes:
      - ./app:/app/app
      - ./ml_models:/app/ml_models
    command: uvicorn app.main:app --host 0.0.0.0 --port 8000 --reload

  # PostgreSQL with pgvector
  postgres:
    image: pgvector/pgvector:pg16
    environment:
      POSTGRES_USER: garavel
      POSTGRES_PASSWORD: garavel
      POSTGRES_DB: garavel
    ports:
      - "5432:5432"
    volumes:
      - postgres_data:/var/lib/postgresql/data
    healthcheck:
      test: ["CMD-SHELL", "pg_isready -U garavel"]
      interval: 5s
      timeout: 5s
      retries: 5

  # Redis
  redis:
    image: redis:7-alpine
    ports:
      - "6379:6379"
    volumes:
      - redis_data:/data
    command: redis-server --appendonly yes

  # MinIO (S3 Compatible Storage)
  minio:
    image: minio/minio:latest
    ports:
      - "9000:9000"
      - "9001:9001"
    environment:
      MINIO_ROOT_USER: minioadmin
      MINIO_ROOT_PASSWORD: minioadmin
    volumes:
      - minio_data:/data
    command: server /data --console-address ":9001"

  # Celery Worker
  celery_worker:
    build: .
    command: celery -A app.tasks.celery_app worker --loglevel=info
    environment:
      - DATABASE_URL=postgresql+asyncpg://garavel:garavel@postgres:5432/garavel
      - REDIS_URL=redis://redis:6379/0
    depends_on:
      - redis
      - postgres
    volumes:
      - ./app:/app/app
      - ./ml_models:/app/ml_models

  # Celery Beat (Scheduler)
  celery_beat:
    build: .
    command: celery -A app.tasks.celery_app beat --loglevel=info
    environment:
      - REDIS_URL=redis://redis:6379/0
    depends_on:
      - redis

volumes:
  postgres_data:
  redis_data:
  minio_data:
```

#### 2.3 Docker 환경 실행 및 테스트

```bash
# 1. Docker 컨테이너 실행
docker-compose up -d postgres redis minio

# 2. PostgreSQL 연결 테스트
docker-compose exec postgres psql -U garavel -d garavel -c "SELECT version();"

# 3. Redis 연결 테스트
docker-compose exec redis redis-cli ping

# 4. MinIO 접속 테스트
# 브라우저에서 http://localhost:9001 접속
# ID: minioadmin, PW: minioadmin
```

**✅ Step 2 완료! Docker 개발 환경이 구축되었습니다.**

---

### Step 3: FastAPI 기본 앱 + ORM 설정

**목표**: 동작하는 FastAPI 앱 + DB 연결
**소요 시간**: 20분

#### 3.1 config.py 작성

```python
# app/config.py
from pydantic_settings import BaseSettings
from functools import lru_cache

class Settings(BaseSettings):
    # App
    APP_NAME: str = "Garavel Server"
    ENV: str = "development"
    DEBUG: bool = True

    # Database
    DATABASE_URL: str

    # Redis
    REDIS_URL: str

    # JWT
    SECRET_KEY: str
    ALGORITHM: str = "HS256"
    ACCESS_TOKEN_EXPIRE_MINUTES: int = 30

    # OpenAI
    OPENAI_API_KEY: str = ""

    # S3/MinIO
    S3_ENDPOINT: str
    S3_ACCESS_KEY: str
    S3_SECRET_KEY: str
    S3_BUCKET: str

    class Config:
        env_file = ".env"

@lru_cache()
def get_settings():
    return Settings()

settings = get_settings()
```

#### 3.2 database.py 작성

```python
# app/core/database.py
from sqlalchemy.ext.asyncio import create_async_engine, AsyncSession
from sqlalchemy.orm import sessionmaker, declarative_base
from app.config import settings

# Async Engine
engine = create_async_engine(
    settings.DATABASE_URL,
    echo=settings.DEBUG,
    pool_pre_ping=True,
    pool_size=20,
    max_overflow=10
)

# Async Session Factory
AsyncSessionLocal = sessionmaker(
    engine,
    class_=AsyncSession,
    expire_on_commit=False
)

# Base Model
Base = declarative_base()

# Dependency Injection
async def get_db() -> AsyncSession:
    async with AsyncSessionLocal() as session:
        try:
            yield session
        finally:
            await session.close()
```

#### 3.3 main.py 작성

```python
# app/main.py
from fastapi import FastAPI
from fastapi.middleware.cors import CORSMiddleware
from app.config import settings

app = FastAPI(
    title=settings.APP_NAME,
    version="1.0.0",
    docs_url="/docs",
    redoc_url="/redoc"
)

# CORS
app.add_middleware(
    CORSMiddleware,
    allow_origins=["*"] if settings.DEBUG else ["https://yourdomain.com"],
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)

# Health Check
@app.get("/health")
async def health_check():
    return {"status": "healthy", "env": settings.ENV}

@app.get("/")
async def root():
    return {"message": "Garavel Server API", "version": "1.0.0"}

# Import routers (나중에 추가)
# from app.api.v1 import auth, bookings, captcha
# app.include_router(auth.router, prefix="/api/v1")
```

#### 3.4 첫 번째 모델 작성 (User)

```python
# app/models/base.py
from sqlalchemy.orm import declarative_base

Base = declarative_base()
```

```python
# app/models/user.py
from sqlalchemy import Column, String, Boolean, DateTime
from sqlalchemy.dialects.postgresql import UUID
from sqlalchemy.sql import func
from app.models.base import Base
import uuid

class User(Base):
    __tablename__ = "users"

    id = Column(UUID(as_uuid=True), primary_key=True, default=uuid.uuid4)
    email = Column(String(255), unique=True, nullable=False, index=True)
    password_hash = Column(String(255), nullable=True)
    name = Column(String(100), nullable=False)
    phone = Column(String(20), nullable=True)
    role = Column(String(20), nullable=False, default="user")

    is_active = Column(Boolean, default=True)
    is_verified = Column(Boolean, default=False)

    created_at = Column(DateTime(timezone=True), server_default=func.now())
    updated_at = Column(DateTime(timezone=True), onupdate=func.now())
```

#### 3.5 Alembic 초기화 및 첫 마이그레이션

```bash
# 1. Alembic 초기화
alembic init alembic

# 2. alembic.ini 수정 (sqlalchemy.url 주석처리)
# sqlalchemy.url = driver://user:pass@localhost/dbname

# 3. alembic/env.py 수정
```

```python
# alembic/env.py (수정 필요 부분)
from app.config import settings
from app.models.base import Base
from app.models.user import User  # 모든 모델 import

# ...

config.set_main_option("sqlalchemy.url", settings.DATABASE_URL.replace('+asyncpg', ''))

target_metadata = Base.metadata
```

```bash
# 4. 첫 마이그레이션 생성
alembic revision --autogenerate -m "Create users table"

# 5. 마이그레이션 실행
alembic upgrade head

# 6. PostgreSQL에서 확인
docker-compose exec postgres psql -U garavel -d garavel -c "\dt"
```

#### 3.6 서버 실행 및 테스트

```bash
# 로컬에서 서버 실행
source .venv/bin/activate
uvicorn app.main:app --reload

# 브라우저에서 확인
# http://localhost:8000/docs
# http://localhost:8000/health
```

**✅ Step 3 완료! FastAPI + ORM이 동작합니다.**

---

### Step 4: 인증 시스템 구현

**목표**: JWT 기반 회원가입/로그인
**소요 시간**: 30분

#### 4.1 security.py 작성

```python
# app/core/security.py
from passlib.context import CryptContext
from jose import JWTError, jwt
from datetime import datetime, timedelta
from app.config import settings

pwd_context = CryptContext(schemes=["bcrypt"], deprecated="auto")

def hash_password(password: str) -> str:
    return pwd_context.hash(password)

def verify_password(plain_password: str, hashed_password: str) -> bool:
    return pwd_context.verify(plain_password, hashed_password)

def create_access_token(data: dict) -> str:
    to_encode = data.copy()
    expire = datetime.utcnow() + timedelta(minutes=settings.ACCESS_TOKEN_EXPIRE_MINUTES)
    to_encode.update({"exp": expire})

    encoded_jwt = jwt.encode(to_encode, settings.SECRET_KEY, algorithm=settings.ALGORITHM)
    return encoded_jwt

def decode_access_token(token: str) -> dict:
    try:
        payload = jwt.decode(token, settings.SECRET_KEY, algorithms=[settings.ALGORITHM])
        return payload
    except JWTError:
        return None
```

#### 4.2 auth schemas 작성

```python
# app/schemas/auth.py
from pydantic import BaseModel, EmailStr, Field
from uuid import UUID

class UserRegister(BaseModel):
    email: EmailStr
    password: str = Field(..., min_length=8)
    name: str = Field(..., min_length=2, max_length=100)
    phone: str | None = None

class UserLogin(BaseModel):
    email: EmailStr
    password: str

class TokenResponse(BaseModel):
    access_token: str
    token_type: str = "bearer"
    user: dict

class UserResponse(BaseModel):
    id: UUID
    email: str
    name: str
    role: str

    class Config:
        from_attributes = True
```

#### 4.3 auth service 작성

```python
# app/services/auth_service.py
from sqlalchemy.ext.asyncio import AsyncSession
from sqlalchemy import select
from app.models.user import User
from app.schemas.auth import UserRegister
from app.core.security import hash_password, verify_password, create_access_token
from fastapi import HTTPException

class AuthService:
    def __init__(self, db: AsyncSession):
        self.db = db

    async def register(self, data: UserRegister) -> User:
        # 이메일 중복 체크
        stmt = select(User).where(User.email == data.email)
        result = await self.db.execute(stmt)
        if result.scalar_one_or_none():
            raise HTTPException(status_code=400, detail="Email already registered")

        # 사용자 생성
        user = User(
            email=data.email,
            password_hash=hash_password(data.password),
            name=data.name,
            phone=data.phone,
            role="user"
        )

        self.db.add(user)
        await self.db.commit()
        await self.db.refresh(user)

        return user

    async def login(self, email: str, password: str) -> tuple[User, str]:
        # 사용자 조회
        stmt = select(User).where(User.email == email)
        result = await self.db.execute(stmt)
        user = result.scalar_one_or_none()

        if not user or not verify_password(password, user.password_hash):
            raise HTTPException(status_code=401, detail="Invalid credentials")

        # JWT 토큰 생성
        token = create_access_token({"sub": str(user.id), "email": user.email})

        return user, token
```

#### 4.4 auth router 작성

```python
# app/api/v1/auth.py
from fastapi import APIRouter, Depends, HTTPException
from sqlalchemy.ext.asyncio import AsyncSession
from app.core.database import get_db
from app.services.auth_service import AuthService
from app.schemas.auth import UserRegister, UserLogin, TokenResponse, UserResponse

router = APIRouter(prefix="/auth", tags=["auth"])

@router.post("/register", response_model=TokenResponse)
async def register(
    data: UserRegister,
    db: AsyncSession = Depends(get_db)
):
    service = AuthService(db)
    user = await service.register(data)
    token = create_access_token({"sub": str(user.id), "email": user.email})

    return TokenResponse(
        access_token=token,
        user={
            "id": str(user.id),
            "email": user.email,
            "name": user.name,
            "role": user.role
        }
    )

@router.post("/login", response_model=TokenResponse)
async def login(
    data: UserLogin,
    db: AsyncSession = Depends(get_db)
):
    service = AuthService(db)
    user, token = await service.login(data.email, data.password)

    return TokenResponse(
        access_token=token,
        user={
            "id": str(user.id),
            "email": user.email,
            "name": user.name,
            "role": user.role
        }
    )
```

#### 4.5 main.py에 라우터 추가

```python
# app/main.py (기존 파일에 추가)
from app.api.v1 import auth

# ... 기존 코드 ...

app.include_router(auth.router, prefix="/api/v1")
```

#### 4.6 테스트

```bash
# 서버 재시작
uvicorn app.main:app --reload

# http://localhost:8000/docs 에서 테스트:
# 1. POST /api/v1/auth/register
# 2. POST /api/v1/auth/login
```

**✅ Step 4 완료! 인증 시스템이 구현되었습니다.**

---

### Step 5: AI CAPTCHA 프로토타입

**목표**: OCR + 세그멘테이션 + NLP CAPTCHA 동작
**소요 시간**: 1시간

**구현 내용**은 ARCHITECTURE.md의 "AI CAPTCHA 시스템" 섹션 참고

**핵심 파일**:
- `app/captcha/ocr_challenge.py`
- `app/captcha/segmentation_challenge.py`
- `app/captcha/nlp_challenge.py`
- `app/captcha/session_manager.py`
- `app/api/v1/captcha.py`

---

### Step 6: 이미지 AI 서비스

**목표**: 네일 AR + 배차 부피 추정
**소요 시간**: 2시간

**구현 내용**은 ARCHITECTURE.md의 "이미지 AI 서비스" 섹션 참고

---

### Step 7: LLM 챗봇

**목표**: Function Calling 기반 예약 챗봇
**소요 시간**: 1시간

**구현 내용**은 ARCHITECTURE.md의 "LLM 챗봇 서비스" 섹션 참고

---

### Step 8: 예약 시스템 CRUD

**목표**: 예약 생성/조회/수정/삭제 API
**소요 시간**: 1시간

**구현 내용**은 ARCHITECTURE.md의 "API 설계 - Booking API" 섹션 참고

---

## 참고 자료

### ML 모델 다운로드
```bash
# YOLOv8
pip install ultralytics
yolo download yolov8n.pt

# MiDaS
# PyTorch Hub에서 자동 다운로드

# EasyOCR
# 최초 실행 시 자동 다운로드
```

### 환경 변수 예시 (.env)
```bash
# Database
DATABASE_URL=postgresql://user:pass@localhost:5432/garavel

# Redis
REDIS_URL=redis://localhost:6379/0

# JWT
SECRET_KEY=your-secret-key-here
ALGORITHM=HS256

# OpenAI
OPENAI_API_KEY=sk-...

# AWS S3 (or MinIO)
S3_ENDPOINT=http://localhost:9000
S3_ACCESS_KEY=admin
S3_SECRET_KEY=adminpass
S3_BUCKET=garavel

# OAuth2
GOOGLE_CLIENT_ID=...
GOOGLE_CLIENT_SECRET=...
KAKAO_CLIENT_ID=...
KAKAO_CLIENT_SECRET=...

# SMS/카카오톡 (예: 네이버 클라우드)
SMS_API_KEY=...
SMS_SECRET_KEY=...
KAKAO_ALIMTALK_API_KEY=...

# Slack
SLACK_WEBHOOK_URL=https://hooks.slack.com/services/...
SLACK_BOT_TOKEN=xoxb-...
SLACK_ERROR_CHANNEL=#errors
SLACK_BOOKING_CHANNEL=#bookings
SLACK_REPORT_CHANNEL=#reports

# Firebase Cloud Messaging
FIREBASE_CREDENTIALS_PATH=/app/serviceAccountKey.json

# Sentry (에러 트래킹)
SENTRY_DSN=https://...@sentry.io/...

# 환경 설정
ENV=production  # development, staging, production
DEBUG=false
```

---

## 문의 및 기여

본 문서는 지속적으로 업데이트됩니다.

**Last Updated**: 2025-11-24
**Version**: 2.0.0
