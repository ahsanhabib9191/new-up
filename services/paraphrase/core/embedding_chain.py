"""Embedding provider chain with fallback logic and Redis caching."""
import os
import time
import hashlib
import httpx
from typing import List, Optional
from dataclasses import dataclass

from utils.logger import get_logger
from core.redis_client import redis_client


logger = get_logger(__name__)


@dataclass
class EmbeddingResponse:
    """Standard embedding response format."""
    embedding: List[float]
    model: str
    provider: str
    dimensions: int
    latency_ms: float
    cached: bool = False


class EmbeddingProviderChain:
    """Chain of embedding providers with automatic fallback.
    
    Provider priority:
    1. GitHub Models (text-embedding-3-small) - Primary
    2. Ollama Cloud (embeddinggemma) - Secondary
    3. OpenRouter (text-embedding-3-small) - Fallback
    """
    
    def __init__(self):
        self.github_pat = os.getenv("GITHUB_PAT")
        self.github_endpoint = "https://models.inference.ai.azure.com"
        
        self.ollama_api_key = os.getenv("OLLAMA_API_KEY")
        self.ollama_endpoint = os.getenv("OLLAMA_ENDPOINT", "https://ollama.com")
        
        self.openrouter_api_key = os.getenv("OPENROUTER_API_KEY")
        self.openrouter_endpoint = "https://openrouter.ai/api/v1"
        
        self.timeout = 30.0
        self.cache_ttl = 86400
        
        logger.info(
            "embedding_chain_initialized",
            github_configured=bool(self.github_pat),
            ollama_configured=bool(self.ollama_api_key),
            openrouter_configured=bool(self.openrouter_api_key),
        )
    
    def _hash_text(self, text: str) -> str:
        """Generate hash for text caching."""
        return hashlib.md5(text.encode()).hexdigest()
    
    async def get_embedding(self, text: str) -> EmbeddingResponse:
        """Get embedding using first available provider, with Redis caching."""
        start_time = time.time()
        text_hash = self._hash_text(text)
        
        cached_embedding = await redis_client.get_embedding(text_hash)
        if cached_embedding:
            latency_ms = (time.time() - start_time) * 1000
            logger.debug("embedding_cache_hit", text_hash=text_hash)
            return EmbeddingResponse(
                embedding=cached_embedding,
                model="cached",
                provider="redis",
                dimensions=len(cached_embedding),
                latency_ms=latency_ms,
                cached=True,
            )
        
        last_error = None
        
        if self.github_pat:
            try:
                result = await self._github_embedding(text)
                await redis_client.set_embedding(text_hash, result.embedding, self.cache_ttl)
                return result
            except Exception as e:
                last_error = e
                logger.warning(
                    "embedding_provider_failed",
                    provider="github_models",
                    error=str(e),
                )
        
        if self.ollama_api_key:
            try:
                result = await self._ollama_embedding(text)
                await redis_client.set_embedding(text_hash, result.embedding, self.cache_ttl)
                return result
            except Exception as e:
                last_error = e
                logger.warning(
                    "embedding_provider_failed",
                    provider="ollama",
                    error=str(e),
                )
        
        if self.openrouter_api_key:
            try:
                result = await self._openrouter_embedding(text)
                await redis_client.set_embedding(text_hash, result.embedding, self.cache_ttl)
                return result
            except Exception as e:
                last_error = e
                logger.warning(
                    "embedding_provider_failed",
                    provider="openrouter",
                    error=str(e),
                )
        
        raise Exception(f"All embedding providers failed. Last error: {last_error}")
    
    async def _github_embedding(self, text: str) -> EmbeddingResponse:
        """Get embedding from GitHub Models using text-embedding-3-small."""
        start_time = time.time()
        model = "text-embedding-3-small"
        
        async with httpx.AsyncClient(timeout=self.timeout) as client:
            response = await client.post(
                f"{self.github_endpoint}/embeddings",
                headers={
                    "Authorization": f"Bearer {self.github_pat}",
                    "Content-Type": "application/json",
                },
                json={
                    "model": model,
                    "input": text,
                },
            )
            response.raise_for_status()
            data = response.json()
        
        embedding = data["data"][0]["embedding"]
        latency_ms = (time.time() - start_time) * 1000
        
        logger.info(
            "embedding_success",
            provider="github_models",
            model=model,
            dimensions=len(embedding),
            latency_ms=latency_ms,
        )
        
        return EmbeddingResponse(
            embedding=embedding,
            model=model,
            provider="github_models",
            dimensions=len(embedding),
            latency_ms=latency_ms,
        )
    
    async def _ollama_embedding(self, text: str) -> EmbeddingResponse:
        """Get embedding from Ollama Cloud using /api/embed endpoint."""
        start_time = time.time()
        model = "all-minilm"
        
        async with httpx.AsyncClient(timeout=self.timeout) as client:
            response = await client.post(
                f"{self.ollama_endpoint}/api/embed",
                headers={
                    "Authorization": f"Bearer {self.ollama_api_key}",
                    "Content-Type": "application/json",
                },
                json={
                    "model": model,
                    "input": text,
                },
            )
            response.raise_for_status()
            data = response.json()
        
        embedding = data["embeddings"][0]
        latency_ms = (time.time() - start_time) * 1000
        
        logger.info(
            "embedding_success",
            provider="ollama",
            model=model,
            dimensions=len(embedding),
            latency_ms=latency_ms,
        )
        
        return EmbeddingResponse(
            embedding=embedding,
            model=model,
            provider="ollama",
            dimensions=len(embedding),
            latency_ms=latency_ms,
        )
    
    async def _openrouter_embedding(self, text: str) -> EmbeddingResponse:
        """Get embedding from OpenRouter using text-embedding-3-small.
        """
        start_time = time.time()
        model = "openai/text-embedding-3-small"
        
        async with httpx.AsyncClient(timeout=self.timeout) as client:
            response = await client.post(
                f"{self.openrouter_endpoint}/embeddings",
                headers={
                    "Authorization": f"Bearer {self.openrouter_api_key}",
                    "Content-Type": "application/json",
                    "HTTP-Referer": "https://shothik.ai",
                    "X-Title": "Shothik AI",
                },
                json={
                    "model": model,
                    "input": text,
                },
            )
            response.raise_for_status()
            data = response.json()
        
        embedding = data["data"][0]["embedding"]
        latency_ms = (time.time() - start_time) * 1000
        
        logger.info(
            "embedding_success",
            provider="openrouter",
            model=model,
            dimensions=len(embedding),
            latency_ms=latency_ms,
        )
        
        return EmbeddingResponse(
            embedding=embedding,
            model=model,
            provider="openrouter",
            dimensions=len(embedding),
            latency_ms=latency_ms,
        )
    
    async def health_check(self) -> dict:
        """Check health of all embedding providers."""
        return {
            "github_models": {
                "configured": bool(self.github_pat),
            },
            "ollama": {
                "configured": bool(self.ollama_api_key),
            },
            "openrouter": {
                "configured": bool(self.openrouter_api_key),
            },
        }


embedding_chain = EmbeddingProviderChain()


async def get_embedding_chain() -> EmbeddingProviderChain:
    """Get embedding chain instance."""
    return embedding_chain
