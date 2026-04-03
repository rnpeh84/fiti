"""
[용도]
스토리지(파일 저장소) 계층의 추상화를 정의합니다.

[기능]
- 로컬 파일 시스템과 S3 등 다양한 저장소를 동일한 인터페이스로 조작하게 하여 유지보수성을 극대화합니다.
"""

from abc import ABC, abstractmethod
from typing import List

class StorageBackend(ABC):
    """파일 저장소 추상 인터페이스."""

    @abstractmethod
    async def save(self, data: bytes, path: str) -> str:
        """
        파일을 저장하고 접근 가능한 경로/URL을 반환합니다.
        path에는 잠재적인 Path Traversal 공격을 방어하기 위한 검증이 선행되어야 합니다.
        """
        ...

    @abstractmethod
    async def save_stream(self, file_obj, path: str, max_size_bytes: int = 15 * 1024 * 1024) -> str:
        """
        🚨 대용량 OOM 방어 및 디스크 고갈 방어: 
        UploadFile의 file 객체를 Chunk 단위로 스트리밍 저장하며 최대 용량을 제한합니다.
        """
        ...

    @abstractmethod
    async def load(self, path: str) -> bytes:
        """파일 바이너리 데이터를 읽어옵니다."""
        ...

    @abstractmethod
    async def exists(self, path: str) -> bool:
        """파일 존재 여부를 확인합니다."""
        ...

    @abstractmethod
    async def delete(self, path: str) -> None:
        """파일을 삭제합니다."""
        ...

    @abstractmethod
    async def get_url(self, path: str) -> str:
        """파일의 접근 가능한 URL(Presigned URL 등)을 반환합니다."""
        ...