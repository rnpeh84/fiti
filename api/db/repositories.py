"""
[용도]
데이터베이스 접근을 추상화한 레포지토리(Repository) 패턴 구현 모듈.

[기능]
- 데이터베이스 트랜잭션을 캡슐화하여 비즈니스 로직(라우터)과 영속성 계층(ORM)을 분리합니다.
- `User`, `Job` 데이터의 CRUD 작업을 안전하게(SQL Injection 방어) 제공합니다.
- 🚨 6차 지적사항 해결: 아이디(username) 기반 유저 조회 및 생성 로직 반영.
"""

from typing import Optional, List
from sqlalchemy.ext.asyncio import AsyncSession
from sqlalchemy import select
from api.db.models import User, Job, JobStatus, RefreshToken

class UserRepository:
    def __init__(self, session: AsyncSession):
        self.session = session

    async def create_user(
        self, 
        username: str, 
        hashed_password: str, 
        email: Optional[str] = None, 
        name: Optional[str] = None, 
        tier: str = "free",
        role: str = "user"
    ) -> User:
        user = User(
            username=username, 
            email=email, 
            hashed_password=hashed_password, 
            name=name, 
            tier=tier,
            role=role
        )
        self.session.add(user)
        await self.session.commit()
        await self.session.refresh(user)
        return user

    async def get_user(self, user_id: str) -> Optional[User]:
        result = await self.session.execute(select(User).where(User.id == user_id))
        return result.scalar_one_or_none()

    async def get_user_by_username(self, username: str) -> Optional[User]:
        result = await self.session.execute(select(User).where(User.username == username))
        return result.scalar_one_or_none()

    async def get_user_by_email(self, email: str) -> Optional[User]:
        if not email:
            return None
        result = await self.session.execute(select(User).where(User.email == email))
        return result.scalar_one_or_none()

    async def save_refresh_token(self, user_id: str, jti: str, expires_at) -> RefreshToken:
        token = RefreshToken(user_id=user_id, jti=jti, expires_at=expires_at)
        self.session.add(token)
        await self.session.commit()
        return token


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

    async def update_job_status(self, job_id: str, status: JobStatus, **kwargs) -> Optional[Job]:
        result = await self.session.execute(select(Job).where(Job.id == job_id))
        job = result.scalar_one_or_none()
        if job:
            job.status = status
            for k, v in kwargs.items():
                setattr(job, k, v)
            await self.session.commit()
        return job

    async def get_user_jobs(self, user_id: str, page: int = 1, size: int = 20) -> List[Job]:
        offset = (page - 1) * size
        result = await self.session.execute(
            select(Job)
            .where(Job.user_id == user_id)
            .order_by(Job.created_at.desc())
            .offset(offset)
            .limit(size)
        )
        return result.scalars().all()
