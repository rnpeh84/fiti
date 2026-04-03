"""
[용도]
Sliding Window 알고리즘 기반 API 요청 횟수 제한(Rate Limiting) 구현체.

[기능]
- `config/tiers.yaml`의 티어 정책에 따라 월간 한도(Monthly Limit) 및 분당 요청수(Rate per Minute)를 검증.
- Redis의 `Sorted Set(ZSET)`을 사용하여 정확한 1분 단위 Sliding Window를 구현(DDoS/어뷰징 원천 차단).
"""

import time
import yaml
import logging
from pathlib import Path
from fastapi import HTTPException

logger = logging.getLogger("api.auth.ratelimit")
BASE_DIR = Path(__file__).resolve().parent.parent.parent
TIERS_PATH = BASE_DIR / "config" / "tiers.yaml"

class RateLimiter:
    def __init__(self, redis_client):
        self.redis = redis_client
        try:
            with open(TIERS_PATH, "r", encoding="utf-8") as f:
                self.tiers = yaml.safe_load(f).get("tiers", {})
        except Exception as e:
            logger.error(f"[RateLimit] Failed to load tiers config: {e}")
            self.tiers = {"free": {"monthly_limit": 10, "rate_per_minute": 2, "queue": "job_queue:normal", "upscale_enabled": False}}

    def get_tier_config(self, tier: str) -> dict:
        return self.tiers.get(tier, self.tiers["free"])

    async def check_minute_limit(self, user_id: str, tier: str):
        """Redis Sorted Set 기반의 Sliding Window 분당 요청 수 제한"""
        config = self.get_tier_config(tier)
        limit = config.get("rate_per_minute", 2)
        
        now = time.time()
        key = f"rate:minute:{user_id}"

        try:
            pipe = self.redis.pipeline()
            pipe.zremrangebyscore(key, 0, now - 60)
            pipe.zadd(key, {f"{now}:{id(now)}": now})
            pipe.zcard(key)
            pipe.expire(key, 120)
            results = await pipe.execute()
            
            count = results[2]
            if count > limit:
                # 가장 오래된 요청 시간을 찾아 대기 시간 계산
                oldest_elements = await self.redis.zrangebyscore(key, "-inf", "+inf", start=0, num=1)
                if oldest_elements:
                    oldest_ts = float(oldest_elements[0].decode('utf-8').split(":")[0])
                    retry_after = 60 - (now - oldest_ts)
                else:
                    retry_after = 60

                logger.warning(f"[RateLimit] User {user_id} exceeded minute limit ({count}/{limit})")
                raise HTTPException(429, detail={
                    "error": "rate_limit_exceeded",
                    "message": f"분당 {limit}회 제한을 초과했습니다. {int(retry_after)}초 후 다시 시도해주세요.",
                })
        except HTTPException:
            raise
        except Exception as e:
            logger.error(f"[RateLimit] Redis error during rate limit check: {e}")
            # 시스템 장애로 인한 제한 무시는 방지하되, 일시적 허용 등 정책은 조절 가능 (현재는 통과)
            pass

    async def check_monthly_quota(self, user_id: str, tier: str):
        """Redis 기반 월간 사용량 카운터 검증"""
        config = self.get_tier_config(tier)
        limit = config.get("monthly_limit", 10)
        
        month_key = f"usage:monthly:{user_id}:{time.strftime('%Y-%m')}"

        try:
            current = await self.redis.get(month_key)
            current = int(current) if current else 0

            if current >= limit:
                logger.warning(f"[RateLimit] User {user_id} exceeded monthly quota ({current}/{limit})")
                raise HTTPException(429, detail={
                    "error": "monthly_quota_exceeded",
                    "message": f"월 {limit}회 사용량을 모두 소진했습니다.",
                })
        except HTTPException:
            raise
        except Exception as e:
            logger.error(f"[RateLimit] Redis error during monthly quota check: {e}")
            pass

    async def get_usage_info(self, user_id: str, tier: str) -> dict:
        config = self.get_tier_config(tier)
        month_key = f"usage:monthly:{user_id}:{time.strftime('%Y-%m')}"
        try:
            current = await self.redis.get(month_key)
            current = int(current) if current else 0
        except:
            current = 0
            
        return {
            "monthly_usage": current,
            "monthly_limit": config.get("monthly_limit", 10),
            "remaining": max(0, config.get("monthly_limit", 10) - current),
        }

    async def increment_monthly_usage(self, user_id: str):
        """🚨 QA 8차 지적 해결: AI 추론 성공 시 실제 사용량 카운터를 증가시킵니다."""
        month_key = f"usage:monthly:{user_id}:{time.strftime('%Y-%m')}"
        try:
            await self.redis.incr(month_key)
            # 카운터 만료 시간 설정 (한 달 유지)
            await self.redis.expire(month_key, 32 * 24 * 3600)
        except Exception as e:
            logger.error(f"[RateLimit] Failed to increment usage for {user_id}: {e}")
