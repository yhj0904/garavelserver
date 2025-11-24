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

**Current Step:**
- ⏳ Step 2: Docker Development Environment (Dockerfile, docker-compose.yml)

**Pending Steps:**
- ⏸️ Step 3: FastAPI + ORM Setup (config.py, database.py, main.py, User model, Alembic)
- ⏸️ Step 4: Authentication System (JWT, OAuth, auth service/router)
- ⏸️ Step 5: AI CAPTCHA Implementation
- ⏸️ Step 6: Image AI Services (Nail AR, Box Volume)
- ⏸️ Step 7: LLM Chatbot with Function Calling
- ⏸️ Step 8: Booking CRUD & Admin APIs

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

### Development Server
Start the FastAPI development server with auto-reload:
```bash
uvicorn main:app --reload
```

The server runs at `http://127.0.0.1:8000` by default.

### Custom Host/Port
```bash
uvicorn main:app --host 0.0.0.0 --port 8000 --reload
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

### Structure
```
garavelserver/
├── .venv/          # Python virtual environment
├── main.py         # Main FastAPI application
└── test_main.http  # HTTP request examples for manual testing
```

## Development Workflow

When adding new endpoints:
1. Define route handler functions in `main.py` using `@app.get()`, `@app.post()`, etc.
2. Use Pydantic models for request/response validation if needed
3. Test endpoints using `test_main.http` or API testing tools
4. Follow async/await pattern for handlers
