"""Redis client with connection pooling, health checks, and fallback."""
import asyncio
from typing import Any, Dict, Optional
from datetime import timedelta

import redis.asyncio as redis
from redis.asyncio.connection import ConnectionPool

from utils.logger import get_logger
from core.config import get_settings


logger = get_logger(__name__)
settings = get_settings()


class RedisClient:
    """Redis client wrapper with resilience patterns."""
    
    def __init__(self):
        self._pool: Optional[ConnectionPool] = None
        self._client: Optional[redis.Redis] = None
        self._fallback_cache: Dict[str, Any] = {}
        self._healthy: bool = False
    
    async def connect(self) -> None:
        """Initialize Redis connection pool."""
        try:
            self._pool = ConnectionPool.from_url(
                settings.redis_url,
                max_connections=settings.redis_max_connections,
                socket_timeout=settings.redis_socket_timeout,
                decode_responses=True,
            )
            self._client = redis.Redis(connection_pool=self._pool)
            
            await self._client.ping()
            self._healthy = True
            logger.info("redis_connected", url=settings.redis_url[:20] + "...")
            
        except Exception as e:
            self._healthy = False
            logger.error("redis_connection_failed", error=str(e))
    
    async def disconnect(self) -> None:
        """Close Redis connection."""
        if self._client:
            await self._client.close()
        if self._pool:
            await self._pool.disconnect()
        logger.info("redis_disconnected")
    
    async def health_check(self) -> Dict[str, Any]:
        """Check Redis health."""
        try:
            if self._client:
                await self._client.ping()
                self._healthy = True
                return {"healthy": True, "message": "Redis is responsive"}
        except Exception as e:
            self._healthy = False
            return {"healthy": False, "message": str(e)}
        
        return {"healthy": False, "message": "Redis client not initialized"}
    
    async def get(self, key: str) -> Optional[str]:
        """Get value from Redis with fallback."""
        try:
            if self._client and self._healthy:
                value = await self._client.get(key)
                if value:
                    return value
        except Exception as e:
            logger.warning("redis_get_error", key=key, error=str(e))
            self._healthy = False
        
        return self._fallback_cache.get(key)
    
    async def set(
        self,
        key: str,
        value: str,
        ttl: Optional[int] = None,
    ) -> bool:
        """Set value in Redis with fallback."""
        self._fallback_cache[key] = value
        
        try:
            if self._client and self._healthy:
                if ttl:
                    await self._client.setex(key, ttl, value)
                else:
                    await self._client.set(key, value)
                return True
        except Exception as e:
            logger.warning("redis_set_error", key=key, error=str(e))
            self._healthy = False
        
        return False
    
    async def delete(self, key: str) -> bool:
        """Delete key from Redis."""
        self._fallback_cache.pop(key, None)
        
        try:
            if self._client and self._healthy:
                await self._client.delete(key)
                return True
        except Exception as e:
            logger.warning("redis_delete_error", key=key, error=str(e))
            self._healthy = False
        
        return False
    
    async def get_json(self, key: str) -> Optional[Dict]:
        """Get JSON value from Redis."""
        import json
        value = await self.get(key)
        if value:
            try:
                return json.loads(value)
            except json.JSONDecodeError:
                logger.warning("redis_json_decode_error", key=key)
        return None
    
    async def set_json(
        self,
        key: str,
        value: Dict,
        ttl: Optional[int] = None,
    ) -> bool:
        """Set JSON value in Redis."""
        import json
        return await self.set(key, json.dumps(value), ttl)
    
    async def incr(self, key: str) -> int:
        """Increment counter."""
        try:
            if self._client and self._healthy:
                return await self._client.incr(key)
        except Exception as e:
            logger.warning("redis_incr_error", key=key, error=str(e))
        
        current = int(self._fallback_cache.get(key, 0))
        self._fallback_cache[key] = str(current + 1)
        return current + 1
    
    async def expire(self, key: str, ttl: int) -> bool:
        """Set expiry on key."""
        try:
            if self._client and self._healthy:
                await self._client.expire(key, ttl)
                return True
        except Exception as e:
            logger.warning("redis_expire_error", key=key, error=str(e))
        
        return False
    
    async def get_embedding(self, text_hash: str) -> Optional[list]:
        """Get cached embedding for text."""
        import json
        key = f"embedding:{text_hash}"
        value = await self.get(key)
        if value:
            try:
                return json.loads(value)
            except json.JSONDecodeError:
                logger.warning("redis_embedding_decode_error", key=key)
        return None
    
    async def set_embedding(
        self,
        text_hash: str,
        embedding: list,
        ttl: int = 86400,
    ) -> bool:
        """Cache embedding for text (default 24h TTL)."""
        import json
        key = f"embedding:{text_hash}"
        return await self.set(key, json.dumps(embedding), ttl)


redis_client = RedisClient()


async def get_redis() -> RedisClient:
    """Get Redis client instance."""
    return redis_client
