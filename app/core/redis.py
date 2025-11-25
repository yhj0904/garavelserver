import redis.asyncio as aioredis
from typing import Optional

from app.core.config import settings


class RedisManager:

    def __init__(self):
        self.redis_client: Optional[aioredis.Redis] = None
        self.cache_client: Optional[aioredis.Redis] = None
        self.session_client: Optional[aioredis.Redis] = None

    async def init(self):
        self.redis_client = await aioredis.from_url(
            settings.REDIS_URL,
            encoding="utf-8",
            decode_responses=True,
        )

        cache_url = settings.REDIS_URL.rsplit("/", 1)[0] + f"/{settings.REDIS_CACHE_DB}"
        self.cache_client = await aioredis.from_url(
            cache_url,
            encoding="utf-8",
            decode_responses=True,
        )

        session_url = settings.REDIS_URL.rsplit("/", 1)[0] + f"/{settings.REDIS_SESSION_DB}"
        self.session_client = await aioredis.from_url(
            session_url,
            encoding="utf-8",
            decode_responses=True,
        )

    async def close(self):
        if self.redis_client:
            await self.redis_client.close()
        if self.cache_client:
            await self.cache_client.close()
        if self.session_client:
            await self.session_client.close()

    async def get_redis(self) -> aioredis.Redis:
        if not self.redis_client:
            await self.init()
        return self.redis_client

    async def get_cache(self) -> aioredis.Redis:
        if not self.cache_client:
            await self.init()
        return self.cache_client

    async def get_session(self) -> aioredis.Redis:
        if not self.session_client:
            await self.init()
        return self.session_client


redis_manager = RedisManager()