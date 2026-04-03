"""
[용도]
ModelRegistry의 LRU 캐시 및 VRAM 관리 로직을 검증하는 단위 테스트.

[기능]
- 최대 VRAM 용량을 초과할 때, 가장 오래 전에 사용된 모델이 성공적으로 언로드(Evict) 되는지 검증.
"""

import pytest
import time
from unittest.mock import MagicMock
from engine.registry import ModelRegistry
from engine.interfaces import ModelRunner

class DummyModel(ModelRunner):
    def __init__(self, model_id: str, vram_mb: int):
        self._model_id = model_id
        self._vram = vram_mb
        self._loaded = False

    @property
    def model_id(self) -> str:
        return self._model_id

    @property
    def estimated_vram_mb(self) -> int:
        return self._vram

    def load(self, device="cuda"):
        self._loaded = True

    def unload(self):
        self._loaded = False

    def is_loaded(self) -> bool:
        return self._loaded

    def run(self, *args, **kwargs):
        pass

def test_registry_lru_eviction():
    # 총 10GB(10000MB) 한계 설정
    registry = ModelRegistry(max_vram_mb=10000)
    
    m1 = DummyModel("model_A", 4000)
    m2 = DummyModel("model_B", 4000)
    m3 = DummyModel("model_C", 5000) # m1, m2 로드 후 m3를 로드하면 총 13000이 되어 10000을 초과함
    
    registry.register(m1)
    registry.register(m2)
    registry.register(m3)
    
    # 1. m1, m2 로드 (총 8000MB)
    registry.ensure_loaded("model_A")
    time.sleep(0.01) # LRU 타임스탬프 차이를 위해 대기
    registry.ensure_loaded("model_B")
    
    assert m1.is_loaded()
    assert m2.is_loaded()
    assert registry._current_vram_mb == 8000
    
    # 2. m3 로드 (필요 5000MB -> 총 13000MB, 한계 10000MB 초과)
    # LRU 원칙에 따라 가장 오래된 m1(model_A)이 언로드되어야 함.
    registry.ensure_loaded("model_C")
    
    assert not m1.is_loaded(), "LRU Eviction failed: oldest model was not unloaded."
    assert m2.is_loaded(), "Wrong model evicted."
    assert m3.is_loaded()
    assert registry._current_vram_mb == 9000 # m2(4000) + m3(5000)

def test_registry_release_all():
    registry = ModelRegistry(max_vram_mb=10000)
    m = DummyModel("test", 1000)
    registry.register(m)
    
    registry.ensure_loaded("test")
    assert m.is_loaded()
    
    registry.release_all()
    assert not m.is_loaded()
    assert registry._current_vram_mb == 0
