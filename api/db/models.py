"""
[용도]
SQLAlchemy 기반의 데이터베이스 테이블 구조 모델 정의.

[기능]
- `User`, `Job`, `RefreshToken` 세 개의 핵심 테이블을 정의.
- 회원 등급(Tier)과 상태(Status)를 Enum으로 제한하여 데이터 무결성 보장.
- 외래 키 제약 조건 및 자동 타임스탬프(생성/수정일) 관리.
- SQL 인젝션 등 취약점을 원천 방어하기 위해 ORM 레벨에서 스키마를 고정.
"""

import uuid
from datetime import datetime, timezone
from sqlalchemy import Column, String, Integer, DateTime, Text, Boolean, ForeignKey, Enum as SAEnum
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
    username = Column(String, unique=True, nullable=False, index=True)
    email = Column(String, unique=True, nullable=True, index=True)
    hashed_password = Column(String, nullable=False)
    name = Column(String, nullable=True)
    tier = Column(SAEnum(UserTier), default=UserTier.FREE, nullable=False)
    role = Column(SAEnum(UserRole), default=UserRole.USER, nullable=False)
    is_active = Column(Boolean, default=True)
    created_at = Column(DateTime(timezone=True), default=lambda: datetime.now(timezone.utc))
    updated_at = Column(DateTime(timezone=True), default=lambda: datetime.now(timezone.utc), onupdate=lambda: datetime.now(timezone.utc))

    jobs = relationship("Job", back_populates="user")


class Job(Base):
    __tablename__ = "jobs"

    id = Column(String, primary_key=True)
    user_id = Column(String, ForeignKey("users.id"), nullable=False, index=True)
    status = Column(SAEnum(JobStatus), default=JobStatus.QUEUED, nullable=False)

    garment_type = Column(String, nullable=True)
    person_image_path = Column(String, nullable=False)
    garment_image_path = Column(String, nullable=False)

    result_image_path = Column(String, nullable=True)
    qa_scores = Column(Text, nullable=True)
    inference_time_ms = Column(Integer, nullable=True)
    retry_count = Column(Integer, default=0)

    error_message = Column(Text, nullable=True)

    created_at = Column(DateTime(timezone=True), default=lambda: datetime.now(timezone.utc))
    started_at = Column(DateTime(timezone=True), nullable=True)
    completed_at = Column(DateTime(timezone=True), nullable=True)

    user = relationship("User", back_populates="jobs")


class RefreshToken(Base):
    __tablename__ = "refresh_tokens"

    id = Column(String, primary_key=True, default=lambda: str(uuid.uuid4()))
    user_id = Column(String, ForeignKey("users.id"), nullable=False, index=True)
    jti = Column(String, unique=True, nullable=False, index=True)
    is_revoked = Column(Boolean, default=False)
    created_at = Column(DateTime(timezone=True), default=lambda: datetime.now(timezone.utc))
    expires_at = Column(DateTime(timezone=True), nullable=False)
