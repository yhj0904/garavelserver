# Garavel Server

AI 기반 예약 시스템 및 이미지 분석 서비스를 제공하는 FastAPI 웹 서버입니다.

## 주요 기능

- **AI CAPTCHA**: OCR, 이미지 세그멘테이션, NLP 기반 보안 인증
- **네일 AR**: MediaPipe 기반 손 인식 및 네일 시뮬레이션
- **배송량 예측**: YOLOv8 + MiDaS 기반 박스 부피 계산
- **LLM 챗봇**: Function calling 기반 자연어 예약 시스템
- **다중 테넌트 예약**: 사용자/지점 관리자/마스터 관리자 권한 관리

## 기술 스택

- **Backend**: FastAPI 0.121.3, Python 3.13
- **Database**: PostgreSQL 16 (pgvector), Redis
- **ORM**: SQLAlchemy 2.0 (async) + Alembic
- **AI/ML**: PyTorch, YOLOv8, MediaPipe, EasyOCR, MiDaS, OpenAI GPT-4o
- **Task Queue**: Celery + Redis
- **Storage**: MinIO / S3
- **Monitoring**: Slack, FCM, Sentry
- **CI/CD**: GitHub Actions
- **Deployment**: Docker, Kubernetes (Kakao Cloud)

## 프로젝트 구조

```
garavelserver/
├── app/
│   ├── api/v1/          # API 라우터
│   ├── models/          # SQLAlchemy 모델
│   ├── schemas/         # Pydantic 스키마
│   ├── services/        # 비즈니스 로직
│   ├── core/            # 설정, 데이터베이스, 보안
│   ├── middleware/      # 미들웨어
│   ├── tasks/           # Celery 작업
│   ├── captcha/         # AI CAPTCHA 모듈
│   ├── image_ai/        # 이미지 AI 모듈
│   └── chatbot/         # LLM 챗봇 모듈
├── ml_models/           # ML 모델 파일
├── tests/               # 테스트
├── scripts/             # 유틸리티 스크립트
├── k8s/                 # Kubernetes 매니페스트
├── alembic/             # 데이터베이스 마이그레이션
└── .github/workflows/   # CI/CD 설정
```

## 빠른 시작

### 1. 저장소 클론 및 가상환경 설정

```bash
git clone <repository-url>
cd garavelserver

# Python 3.13 가상환경 생성
python3.13 -m venv .venv
source .venv/bin/activate  # Windows: .venv\Scripts\activate

# 의존성 설치
pip install --upgrade pip
pip install -r requirements.txt
```

### 2. 환경 변수 설정

```bash
cp .env.example .env
# .env 파일을 열어 필요한 값 설정
nano .env
```

필수 설정 항목:
- `SECRET_KEY`: JWT 토큰 암호화 키
- `DATABASE_URL`: PostgreSQL 연결 URL
- `OPENAI_API_KEY`: OpenAI API 키
- `SLACK_BOT_TOKEN`: Slack 알림용 봇 토큰

### 3. Docker로 개발 환경 실행

```bash
# PostgreSQL, Redis, MinIO 등 실행
docker-compose up -d

# 데이터베이스 마이그레이션
alembic upgrade head
```

### 4. 개발 서버 실행

```bash
uvicorn main:app --reload --host 0.0.0.0 --port 8000
```

서버가 실행되면 다음 URL에서 확인 가능:
- API: http://localhost:8000
- API 문서: http://localhost:8000/docs
- Flower (Celery 모니터링): http://localhost:5555

### 5. Celery Worker 실행 (별도 터미널)

```bash
celery -A app.tasks.celery_app worker --loglevel=info
```

## 개발 가이드

### 데이터베이스 마이그레이션

```bash
# 새 마이그레이션 생성
alembic revision --autogenerate -m "설명"

# 마이그레이션 적용
alembic upgrade head

# 마이그레이션 롤백
alembic downgrade -1
```

### 테스트 실행

```bash
# 전체 테스트
pytest

# 커버리지 포함
pytest --cov=app --cov-report=html

# 특정 테스트 파일
pytest tests/test_auth.py -v
```

### 코드 품질 검사

```bash
# Black (포매팅)
black app/ tests/

# Flake8 (린팅)
flake8 app/ tests/

# isort (import 정렬)
isort app/ tests/

# mypy (타입 체크)
mypy app/
```

## 현재 구현 상태

### ✅ 완료된 기능
1. **인증 시스템** (`/api/v1/auth`)
   - JWT 기반 회원가입/로그인
   - 액세스/리프레시 토큰
   - 사용자 프로필 조회

2. **예약 시스템** (`/api/v1/bookings`)
   - 예약 CRUD (생성, 조회, 수정, 취소)
   - 예약 가능 시간 확인
   - 페이지네이션 및 필터링
   - 지점/직원별 스케줄 관리

3. **데이터베이스 모델**
   - User (사용자)
   - Branch (지점)
   - Staff (직원)
   - Booking (예약)
   - Review, Favorite, Notification, Inventory

### 🚧 개발 중
- Branch API (지점 조회)
- 관리자 대시보드
- 알림 시스템

### 📋 예정
- AI CAPTCHA
- 네일 AR
- 배송량 예측
- LLM 챗봇

## API 엔드포인트

### 인증 (Authentication) - ✅ 구현 완료
- `POST /api/v1/auth/register` - 회원가입
- `POST /api/v1/auth/login` - 로그인
- `POST /api/v1/auth/refresh` - 토큰 갱신
- `GET /api/v1/auth/me` - 내 정보 조회

### 예약 (Booking) - ✅ 구현 완료
- `POST /api/v1/bookings` - 예약 생성
- `GET /api/v1/bookings` - 예약 목록 (페이지네이션, 상태 필터)
- `GET /api/v1/bookings/{id}` - 예약 상세
- `PATCH /api/v1/bookings/{id}` - 예약 수정
- `DELETE /api/v1/bookings/{id}` - 예약 취소
- `GET /api/v1/bookings/availability/check` - 예약 가능 여부 확인

### AI CAPTCHA - 📋 예정
- `POST /api/v1/captcha/generate` - CAPTCHA 생성
- `POST /api/v1/captcha/verify` - CAPTCHA 검증

### 이미지 AI - 📋 예정
- `POST /api/v1/image-ai/nail-ar` - 네일 AR 시뮬레이션
- `POST /api/v1/image-ai/box-volume` - 박스 부피 계산

### 챗봇 - 📋 예정
- `POST /api/v1/chatbot/chat` - 챗봇 대화
- `GET /api/v1/chatbot/history` - 대화 이력

자세한 API 문서는 서버 실행 후 `/docs`에서 확인하세요.

## 배포

### Docker 이미지 빌드

```bash
docker build -t garavel-server:latest .
```

### Kubernetes 배포 (Kakao Cloud)

```bash
# ConfigMap 및 Secret 생성
kubectl apply -f k8s/kakao-cloud/configmap.yaml
kubectl apply -f k8s/kakao-cloud/secret.yaml

# 데이터베이스 마이그레이션 Job
kubectl apply -f k8s/kakao-cloud/migration-job.yaml

# 애플리케이션 배포
kubectl apply -f k8s/kakao-cloud/deployment.yaml
kubectl apply -f k8s/kakao-cloud/service.yaml
kubectl apply -f k8s/kakao-cloud/ingress.yaml
kubectl apply -f k8s/kakao-cloud/hpa.yaml
```

## 부하 테스트

```bash
# k6 설치 (macOS)
brew install k6

# 부하 테스트 실행
k6 run tests/load/booking_test.js
```

## 문서

- [아키텍처 문서](./ARCHITECTURE.md) - 전체 시스템 아키텍처 및 설계
- [API 문서](http://localhost:8000/docs) - 인터랙티브 API 문서 (서버 실행 필요)

## 라이선스

MIT License

## 기여

Pull Request는 언제나 환영합니다!

1. Fork the Project
2. Create your Feature Branch (`git checkout -b feature/AmazingFeature`)
3. Commit your Changes (`git commit -m 'Add some AmazingFeature'`)
4. Push to the Branch (`git push origin feature/AmazingFeature`)
5. Open a Pull Request

## 연락처

프로젝트 관련 문의: [이메일 주소]
