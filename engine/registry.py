"""
[용도]
GPU 모델 관리를 담당하는 중앙 레지스트리(Model Registry)입니다.

[기능]
- 단일 GPU 환경(12GB 기준)에서 여러 AI 모델을 동시에 다루기 위한 LRU 방식의 로드/언로드 기능 구현.
- VRAM 용량을 계산하여 필요한 모델을 올리기 전 충분한 공간을 확보(자동 해제).
- Graceful Degradation 및 VRAM 에러 방어 목적.
"""

import gc
import time
import logging
from typing import Dict
from engine.interfaces import ModelRunner

try:
    import torch
except ImportError:
    torch = None  # 더미 테스트 등을 위한 폴백

logger = logging.getLogger("engine.registry")

class ModelRegistry:
    def __init__(self, max_vram_mb: int = 12000, device: str = "cuda"):
        self.max_vram_mb = max_vram_mb
        self.device = device
        self._runners: Dict[str, ModelRunner] = {}
        self._loaded: Dict[str, float] = {}
        self._current_vram_mb: int = 0

    def register(self, runner: ModelRunner) -> None:
        """모델 Runner를 레지스트리에 등록만 수행 (로드는 아님)"""
        self._runners[runner.model_id] = runner
        logger.debug(f"[Registry] Registered model: {runner.model_id} (Est. VRAM: {runner.estimated_vram_mb}MB)")

    def ensure_loaded(self, model_id: str) -> ModelRunner:
        """모델을 로드합니다. VRAM이 부족할 경우 LRU 정책에 따라 기존 모델을 언로드합니다."""
        runner = self._runners.get(model_id)
        if runner is None:
            raise ValueError(f"Model '{model_id}' is not registered.")

        if runner.is_loaded():
            self._loaded[model_id] = time.time()
            return runner

        needed = runner.estimated_vram_mb
        # 필요한 용량이 확보될 때까지 가장 오래 안 쓴 모델 해제
        while self._current_vram_mb + needed > self.max_vram_mb and self._loaded:
            logger.info(f"[Registry] VRAM insufficient for {model_id} ({needed}MB needed). Evicting LRU model...")
            self._evict_lru()

        logger.info(f"[Registry] Loading model: {model_id} into {self.device}...")
        runner.load(self.device)
        self._loaded[model_id] = time.time()
        self._current_vram_mb += runner.estimated_vram_mb
        
        return runner

    def release(self, model_id: str) -> None:
        """명시적으로 모델을 해제하여 VRAM 반환"""
        runner = self._runners.get(model_id)
        if runner and runner.is_loaded():
            logger.info(f"[Registry] Unloading model: {model_id}...")
            runner.unload()
            self._current_vram_mb -= runner.estimated_vram_mb
            self._loaded.pop(model_id, None)
            
            if torch and torch.cuda.is_available():
                gc.collect()
                torch.cuda.empty_cache()

    def release_all(self) -> None:
        """모든 로드된 모델을 해제합니다. (Shutdown, OOM 대응 시 사용)"""
        for model_id in list(self._loaded.keys()):
            self.release(model_id)

    def _evict_lru(self) -> None:
        if not self._loaded:
            return
        oldest_id = min(self._loaded, key=self._loaded.get)
        self.release(oldest_id)

    def get_status(self) -> dict:
        return {
            "max_vram_mb": self.max_vram_mb,
            "current_vram_mb": self._current_vram_mb,
            "registered": list(self._runners.keys()),
            "loaded": list(self._loaded.keys()),
        }