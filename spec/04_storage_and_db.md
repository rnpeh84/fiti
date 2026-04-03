# spec/04 — 저장소·데이터베이스 상세 설계

> 이 문서는 `api/storage/`, `api/db/` 및 파일 경로 규칙을 정의합니다.
> Storage 인터페이스, DB 테이블, 마이그레이션 전략을 포함합니다.

---

## 1. Storage 인터페이스 — `api/storage/base.py`

### 1.1 ABC 정의

```python
# api/storage/base.py
from abc import ABC, abstractmethod
from typing import BinaryIO

class StorageBackend(ABC):
    """파일 저장소 추상 인터페이스.
    개발(Local FS) → 상용(S3) 전환 시 구현체만 교체합니다."""

    @abstractmethod
    async def save(self, data: bytes, path: str) -> str:
        """파일 저장. 저장된 경로(또는 URL)를 반환합니다.
        
        Args:
            data: 파일 바이너리
            path: 상대 경로 (예: "uploads/{job_id}/person.jpg")
        Returns:
            저장된 파일의 접근 가능한 경로/URL
        """
        ...

    @abstractmethod
    async def load(self, path: str) -> bytes:
        """파일 로드. 바이너리 데이터를 반환합니다."""
        ...

    @abstractmethod
    async def exists(self, path: str) -> bool:
        """파일 존재 여부 확인"""
        ...

    @abstractmethod
    async def delete(self, path: str) -> None:
        """파일 삭제"""
        ...

    @abstractmethod
    async def get_url(self, path: str) -> str:
        """파일의 접근 가능한 URL 반환 (로컬: file path, S3: presigned URL)"""
        ...

    @abstractmethod
    async def list_files(self, prefix: str) -> list[str]:
        """특정 prefix 하위의 파일 목록"""
        ...
```

### 1.2 로컬 구현 — `api/storage/local_storage.py`

```python
# api/storage/local_storage.py
import os
import aiofiles
from pathlib import Path
from api.storage.base import StorageBackend

class LocalFileStorage(StorageBackend):
    """로컬 파일시스템 기반 저장소 (개발 환경용)"""

    def __init__(self, base_path: str = "./data"):
        self.base_path = Path(base_path)
        self.base_path.mkdir(parents=True, exist_ok=True)

    def _full_path(self, path: str) -> Path:
        return self.base_path / path

    async def save(self, data: bytes, path: str) -> str:
        full = self._full_path(path)
        full.parent.mkdir(parents=True, exist_ok=True)
        async with aiofiles.open(full, "wb") as f:
            await f.write(data)
        return str(full)

    async def load(self, path: str) -> bytes:
        async with aiofiles.open(self._full_path(path), "rb") as f:
            return await f.read()

    async def exists(self, path: str) -> bool:
        return self._full_path(path).exists()

    async def delete(self, path: str) -> None:
        full = self._full_path(path)
        if full.exists():
            full.unlink()

    async def get_url(self, path: str) -> str:
        # 개발 환경: 로컬 파일 서빙
        return f"/static/{path}"

    async def list_files(self, prefix: str) -> list[str]:
        base = self._full_path(prefix)
        if not base.exists():
            return []
        return [str(p.relative_to(self.base_path)) for p in base.rglob("*") if p.is_file()]
```

### 1.3 클라우드 연동 배제 (On-Premise Only)

> **Architectural Decision (ADR)**: 본 프로젝트는 클라우드 서비스(AWS S3 등)를 연동하지 않는 완벽한 온프레미스(On-Premise) 환경을 타겟으로 합니다.
> 따라서 `StorageBackend`의 구현체는 `LocalFileStorage` 하나로 유지되며, 이미지 서빙을 위해 Nginx 등의 정적 파일 서버를 덧붙이는 구조를 권장합니다.

---

## 2. 파일 경로 규칙

### 2.1 디렉토리 구조

```
data/
├── uploads/                        # 사용자 업로드 원본
│   └── {job_id}/
│       ├── person.jpg
│       └── garment.jpg
│
├── results/                        # 추론 결과물
│   └── {job_id}/
│       ├── result.jpg              # 최종 결과
│       ├── result_raw.jpg          # 후처리 전 원본 (디버깅용)
│       ├── mask.png                # 사용된 마스크 (디버깅용)
│       └── densepose.png           # DensePose 맵 (디버깅용)
│
├── cache/                          # 중간 처리 결과 캐시
│   └── {model_id}/                 # 모델별 캐시
│       └── {input_hash}.pkl
│
└── db/
    └── fiti.db                     # SQLite (개발 환경)
```

### 2.2 경로 생성 규칙

```python
# 경로 생성 유틸리티
def upload_path(job_id: str, filename: str) -> str:
    return f"uploads/{job_id}/{filename}"

def result_path(job_id: str, filename: str = "result.jpg") -> str:
    return f"results/{job_id}/{filename}"

def debug_path(job_id: str, filename: str) -> str:
    return f"results/{job_id}/{filename}"
```

### 2.3 파일 정리 정책

| 파일 유형 | 보존 기간 | 정리 방법 |
| :--- | :--- | :--- |
| uploads/ | 24시간 | 크론잡 or 백그라운드 태스크 |
| results/ | 7일 (free), 30일 (유료) | 티어별 정리 |
| cache/ | 1시간 | TTL 기반 자동 삭제 |
| debug artifacts | 7일 | results와 함께 정리 |

---

## 3. 데이터베이스 설계

### 3.1 환경별 DB

| 환경 | DB | 접속 |
| :--- | :--- | :--- |
| 개발 | SQLite | `sqlite:///data/db/fiti.db` |
| 상용 | PostgreSQL | `postgresql://user:pass@host/fiti` |

SQLAlchemy ORM을 사용하므로 코드 변경 없이 `DATABASE_URL` 환경변수만 교체합니다.

### 3.2 테이블 정의 — `api/db/models.py`

```python
# api/db/models.py
import uuid
from datetime import datetime, timezone
from sqlalchemy import Column, String, Integer, DateTime, Text, Float, Boolean, ForeignKey, Enum as SAEnum
from sqlalchemy.orm import DeclarativeBase, relationship
import enum

class Base(DeclarativeBase):
    pass

class UserTier(str, enum.Enum):
    FREE = "free"
    BASIC = "basic"
    PREMIUM = "premium"
    ENTERPRISE = "enterprise"

class UserRole(str, enum.Enum):
    USER = "user"
    ADMIN = "admin"

class JobStatus(str, enum.Enum):
    QUEUED = "queued"
    PROCESSING = "processing"
    COMPLETED = "completed"
    FAILED = "failed"


class User(Base):
    __tablename__ = "users"

    id = Column(String, primary_key=True, default=lambda: str(uuid.uuid4()))
    email = Column(String, unique=True, nullable=False, index=True)
    hashed_password = Column(String, nullable=False)
    name = Column(String, nullable=True)
    tier = Column(SAEnum(UserTier), default=UserTier.FREE, nullable=False)
    role = Column(SAEnum(UserRole), default=UserRole.USER, nullable=False)
    is_active = Column(Boolean, default=True)
    created_at = Column(DateTime, default=lambda: datetime.now(timezone.utc))
    updated_at = Column(DateTime, default=lambda: datetime.now(timezone.utc), onupdate=lambda: datetime.now(timezone.utc))

    # 관계
    jobs = relationship("Job", back_populates="user")


class Job(Base):
    __tablename__ = "jobs"

    id = Column(String, primary_key=True)                      # job_id (UUID)
    user_id = Column(String, ForeignKey("users.id"), nullable=False, index=True)
    status = Column(SAEnum(JobStatus), default=JobStatus.QUEUED, nullable=False)

    # 입력 정보
    garment_type = Column(String, nullable=True)               # auto-detected or user-specified
    person_image_path = Column(String, nullable=False)
    garment_image_path = Column(String, nullable=False)

    # 결과 정보
    result_image_path = Column(String, nullable=True)
    qa_scores = Column(Text, nullable=True)                    # JSON string
    inference_time_ms = Column(Integer, nullable=True)
    retry_count = Column(Integer, default=0)

    # 에러 정보
    error_message = Column(Text, nullable=True)

    # 타임스탬프
    created_at = Column(DateTime, default=lambda: datetime.now(timezone.utc))
    started_at = Column(DateTime, nullable=True)
    completed_at = Column(DateTime, nullable=True)

    # 관계
    user = relationship("User", back_populates="jobs")


class RefreshToken(Base):
    """Refresh Token 관리 (발급 이력 + 폐기 추적)"""
    __tablename__ = "refresh_tokens"

    id = Column(String, primary_key=True, default=lambda: str(uuid.uuid4()))
    user_id = Column(String, ForeignKey("users.id"), nullable=False, index=True)
    jti = Column(String, unique=True, nullable=False, index=True)   # JWT ID
    is_revoked = Column(Boolean, default=False)
    created_at = Column(DateTime, default=lambda: datetime.now(timezone.utc))
    expires_at = Column(DateTime, nullable=False)
```

### 3.3 ER 다이어그램

```
┌──────────────┐       ┌──────────────────────┐       ┌──────────────────┐
│    users     │       │        jobs           │       │  refresh_tokens  │
├──────────────┤       ├──────────────────────┤       ├──────────────────┤
│ id (PK)      │──1:N─→│ id (PK)              │       │ id (PK)          │
│ email (UQ)   │       │ user_id (FK→users)   │       │ user_id (FK)     │
│ hashed_pw    │       │ status               │       │ jti (UQ)         │
│ name         │       │ garment_type         │       │ is_revoked       │
│ tier         │       │ person_image_path    │       │ created_at       │
│ role         │       │ garment_image_path   │       │ expires_at       │
│ is_active    │       │ result_image_path    │       └──────────────────┘
│ created_at   │       │ qa_scores (JSON)     │
│ updated_at   │       │ inference_time_ms    │
└──────────────┘       │ retry_count          │
                       │ error_message        │
                       │ created_at           │
                       │ started_at           │
                       │ completed_at         │
                       └──────────────────────┘
```

### 3.4 Repository 패턴 — `api/db/repositories.py`

```python
# api/db/repositories.py
from sqlalchemy.ext.asyncio import AsyncSession
from sqlalchemy import select
from api.db.models import User, Job, JobStatus

class UserRepository:
    def __init__(self, session: AsyncSession):
        self.session = session

    async def create_user(self, email: str, hashed_password: str, name: str = None, tier: str = "free") -> User:
        user = User(email=email, hashed_password=hashed_password, name=name, tier=tier)
        self.session.add(user)
        await self.session.commit()
        await self.session.refresh(user)
        return user

    async def get_user(self, user_id: str) -> User | None:
        result = await self.session.execute(select(User).where(User.id == user_id))
        return result.scalar_one_or_none()

    async def get_user_by_email(self, email: str) -> User | None:
        result = await self.session.execute(select(User).where(User.email == email))
        return result.scalar_one_or_none()


class JobRepository:
    def __init__(self, session: AsyncSession):
        self.session = session

    async def create_job(self, job_id: str, user_id: str, person_path: str, garment_path: str, garment_type: str = None) -> Job:
        job = Job(
            id=job_id, user_id=user_id, status=JobStatus.QUEUED,
            person_image_path=person_path, garment_image_path=garment_path,
            garment_type=garment_type,
        )
        self.session.add(job)
        await self.session.commit()
        return job

    async def update_job_status(self, job_id: str, status: JobStatus, **kwargs) -> Job:
        result = await self.session.execute(select(Job).where(Job.id == job_id))
        job = result.scalar_one_or_none()
        if job:
            job.status = status
            for k, v in kwargs.items():
                setattr(job, k, v)
            await self.session.commit()
        return job

    async def get_user_jobs(self, user_id: str, page: int = 1, size: int = 20) -> list[Job]:
        offset = (page - 1) * size
        result = await self.session.execute(
            select(Job)
            .where(Job.user_id == user_id)
            .order_by(Job.created_at.desc())
            .offset(offset)
            .limit(size)
        )
        return result.scalars().all()
```

### 3.5 DB 세션 관리 — `api/db/base.py`

```python
# api/db/base.py
import os
from sqlalchemy.ext.asyncio import create_async_engine, async_sessionmaker, AsyncSession

def create_db_engine():
    url = os.getenv("DATABASE_URL", "sqlite+aiosqlite:///data/db/fiti.db")
    engine = create_async_engine(url, echo=False)
    return engine

def create_session_factory(engine) -> async_sessionmaker[AsyncSession]:
    return async_sessionmaker(engine, expire_on_commit=False)

async def init_db(engine):
    """테이블 자동 생성 (개발 환경)"""
    from api.db.models import Base
    async with engine.begin() as conn:
        await conn.run_sync(Base.metadata.create_all)
```

### 3.6 마이그레이션 전략

| 환경 | 방식 |
| :--- | :--- |
| 개발 | `Base.metadata.create_all()` — 앱 시작 시 자동 생성 |
| 상용 | **Alembic** — 버전 관리된 마이그레이션 스크립트 |

Alembic은 Phase 3에서 도입합니다. 개발 단계에서는 스키마 변경 시 DB를 삭제 후 재생성해도 무방합니다.

---

## 4. Redis 키 네이밍 규칙

모든 Redis 키는 아래 규칙을 따릅니다.

| 패턴 | 용도 | TTL |
| :--- | :--- | :--- |
| `job:{job_id}:meta` | Job 메타데이터 (JSON) | 2시간 |
| `job:{job_id}:status` | Job 상태 문자열 | 2시간 |
| `job:{job_id}:result` | 결과 데이터 (JSON) | 2시간 |
| `job:{job_id}:progress` | Pub/Sub 채널 (SSE 용) | - (채널) |
| `rate:minute:{user_id}` | 분당 요청 Sorted Set | 120초 |
| `usage:monthly:{user_id}:{YYYY-MM}` | 월간 사용량 카운터 | 35일 |
| `token:revoked:{jti}` | 로그아웃된 Refresh Token | 남은 TTL |
| `worker:heartbeat` | Worker 생존 확인 | 30초 (자동 갱신) |
| `job_queue:priority` | 우선 작업 큐 (List) | - (영구) |
| `job_queue:normal` | 일반 작업 큐 (List) | - (영구) |

---

## 5. 확장 포인트

| 확장 시나리오 | 변경 범위 |
| :--- | :--- |
| S3 전환 | `S3Storage` 구현 완성 + `STORAGE_BACKEND=s3` 환경변수 |
| PostgreSQL 전환 | `DATABASE_URL` 변경 + Alembic 마이그레이션 |
| 파일 정리 자동화 | `api/tasks/cleanup.py` 크론잡 or Celery Beat |
| 이미지 CDN | `StorageBackend.get_url()`에서 CDN URL 반환 |
| 작업 이력 분석 | `jobs` 테이블 쿼리 기반 대시보드 (admin API) |
