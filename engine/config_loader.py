"""
[용도]
YAML 설정 파일들을 로드하고 파이썬 객체로 제공하는 유틸리티.

[기능]
- 하드코딩 방지 원칙에 따라 `config/` 디렉토리의 YAML 파일들을 파싱하여 반환.
- LRU 캐싱을 통해 중복 디스크 I/O를 방지.
"""

import yaml
from pathlib import Path
from functools import lru_cache
import logging

logger = logging.getLogger("engine.config")

# 컨테이너 내부는 /app 기준, 로컬 테스트는 현재 디렉토리 기준
BASE_DIR = Path(__file__).resolve().parent.parent
CONFIG_DIR = BASE_DIR / "config"

@lru_cache(maxsize=10)
def load_config(filename: str) -> dict:
    """YAML 설정 파일을 로드하여 딕셔너리로 반환합니다."""
    path = CONFIG_DIR / filename
    if not path.exists():
        logger.error(f"[Config] Configuration file not found: {path}")
        raise FileNotFoundError(f"Config file not found: {path}")

    try:
        with open(path, "r", encoding="utf-8") as f:
            config = yaml.safe_load(f)
        return config or {}
    except Exception as e:
        logger.error(f"[Config] Error parsing {filename}: {e}")
        raise

def get_models_config() -> dict:
    return load_config("models.yaml")

def get_validation_config() -> dict:
    return load_config("validation.yaml")

def get_qa_config() -> dict:
    return load_config("qa.yaml")

def get_tiers_config() -> dict:
    return load_config("tiers.yaml")
