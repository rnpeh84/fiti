"""
[용도]
개발 및 테스트 환경을 위한 로컬 파일 시스템 기반의 스토리지 구현체.

[기능]
- `StorageBackend` 인터페이스 준수.
- 비동기 파일 입출력(`aiofiles`)을 사용하여 API 스레드 블로킹 방지.
- Path Traversal 취약점을 방지하기 위한 기본 경로 제한 기능.
"""

import os
from pathlib import Path
from api.storage.base import StorageBackend

try:
    import aiofiles
except ImportError:
    aiofiles = None

class LocalFileStorage(StorageBackend):
    def __init__(self, base_path: str = "./data"):
        self.base_path = Path(base_path).resolve()
        self.base_path.mkdir(parents=True, exist_ok=True)

    def _safe_path(self, path: str) -> Path:
        """Path Traversal 취약점 방어를 위한 안전한 경로 반환"""
        # path 파라미터가 절대 경로이거나 상위 폴더로 이동하려 할 경우 차단
        full_path = (self.base_path / path).resolve()
        if not str(full_path).startswith(str(self.base_path)):
            raise ValueError(f"Invalid path attempt (Path Traversal): {path}")
        return full_path

    async def save(self, data: bytes, path: str) -> str:
        if not aiofiles:
            raise ImportError("aiofiles package is required for LocalFileStorage")
            
        full_path = self._safe_path(path)
        full_path.parent.mkdir(parents=True, exist_ok=True)
        
        async with aiofiles.open(full_path, "wb") as f:
            await f.write(data)
            
        return str(full_path)

    async def save_stream(self, file_obj, path: str, max_size_bytes: int = 15 * 1024 * 1024) -> str:
        """🚨 QA 7차 지적 해결: OOM 방지를 위한 Chunk 단위 비동기 스트리밍 저장 및 디스크 고갈 공격 방어(용량 제한)"""
        if not aiofiles:
            raise ImportError("aiofiles package is required for LocalFileStorage")
            
        full_path = self._safe_path(path)
        full_path.parent.mkdir(parents=True, exist_ok=True)
        
        # 1MB chunk size
        CHUNK_SIZE = 1024 * 1024
        total_written = 0
        
        async with aiofiles.open(full_path, "wb") as f:
            while True:
                chunk = await file_obj.read(CHUNK_SIZE)
                if not chunk:
                    break
                total_written += len(chunk)
                if total_written > max_size_bytes:
                    full_path.unlink(missing_ok=True)
                    raise ValueError(f"File size exceeds the allowed limit of {max_size_bytes} bytes.")
                await f.write(chunk)
                
        return str(full_path)

    async def load(self, path: str) -> bytes:
        full_path = self._safe_path(path)
        if not full_path.exists():
            raise FileNotFoundError(f"File not found: {path}")
            
        async with aiofiles.open(full_path, "rb") as f:
            return await f.read()

    async def exists(self, path: str) -> bool:
        full_path = self._safe_path(path)
        return full_path.exists()

    async def delete(self, path: str) -> None:
        full_path = self._safe_path(path)
        if full_path.exists():
            full_path.unlink()

    async def get_url(self, path: str) -> str:
        # TODO: FastAPI에서 정적 파일(StaticFiles) 서빙으로 연결할 라우트 패스 반환
        return f"/static/{path}"