"""Ollama Cloud LLM provider."""
import os
import time
import httpx
from typing import Optional

from mcp.providers.base import BaseLLMProvider, LLMResponse
from utils.logger import get_logger


logger = get_logger(__name__)


class OllamaProvider(BaseLLMProvider):
    """Ollama Cloud provider for LLM and embeddings."""
    
    def __init__(self):
        super().__init__(
            name="ollama",
            model=os.getenv("OLLAMA_MODEL", "nemotron-3-nano:30b-cloud"),
            timeout=120.0,  # Extended timeout for cloud models
        )
        self.api_key = os.getenv("OLLAMA_API_KEY")
        self.endpoint = os.getenv("OLLAMA_ENDPOINT", "https://ollama.com")
        self.embedding_model = "nomic-embed-text"
        self.enabled = os.getenv("OLLAMA_ENABLED", "true").lower() == "true"
        
        if not self.enabled:
            logger.info("ollama_disabled", msg="Ollama provider disabled via OLLAMA_ENABLED=false")
            self._healthy = False
        elif not self.api_key or not self.endpoint:
            logger.warning("ollama_not_configured", msg="OLLAMA_API_KEY or OLLAMA_ENDPOINT not configured")
            self._healthy = False
    
    async def generate(
        self,
        prompt: str,
        system_prompt: Optional[str] = None,
        temperature: float = 0.7,
        max_tokens: int = 1024,
        **kwargs
    ) -> LLMResponse:
        """Generate completion using Ollama Cloud."""
        if not self.enabled:
            raise Exception("Ollama provider is disabled")
        if not self.api_key or not self.endpoint:
            raise Exception("Ollama API key or endpoint not configured")
        
        start_time = time.time()
        
        messages = []
        if system_prompt:
            messages.append({"role": "system", "content": system_prompt})
        messages.append({"role": "user", "content": prompt})
        
        async with httpx.AsyncClient(timeout=self.timeout) as client:
            response = await client.post(
                f"{self.endpoint}/api/chat",
                headers={
                    "Authorization": f"Bearer {self.api_key}",
                    "Content-Type": "application/json",
                },
                json={
                    "model": self.model,
                    "messages": messages,
                    "options": {
                        "temperature": temperature,
                        "num_predict": max_tokens,
                    },
                    "stream": False,
                },
            )
            response.raise_for_status()
            data = response.json()
        
        latency_ms = (time.time() - start_time) * 1000
        content = data.get("message", {}).get("content", "")
        tokens_used = data.get("eval_count")
        
        return LLMResponse(
            content=content,
            model=self.model,
            provider=self.name,
            tokens_used=tokens_used,
            latency_ms=latency_ms,
        )
    
    async def get_embedding(self, text: str) -> list[float]:
        """Get text embedding using Ollama Cloud."""
        if not self.enabled:
            raise Exception("Ollama provider is disabled")
        if not self.api_key or not self.endpoint:
            raise Exception("Ollama API key or endpoint not configured")
        
        async with httpx.AsyncClient(timeout=self.timeout) as client:
            response = await client.post(
                f"{self.endpoint}/api/embed",
                headers={
                    "Authorization": f"Bearer {self.api_key}",
                    "Content-Type": "application/json",
                },
                json={
                    "model": self.embedding_model,
                    "input": text,
                },
            )
            response.raise_for_status()
            data = response.json()
        
        return data.get("embeddings", [[]])[0]
    
    async def health_check(self) -> bool:
        """Check if Ollama is accessible."""
        if not self.enabled or not self.api_key or not self.endpoint:
            return False
        
        try:
            async with httpx.AsyncClient(timeout=10.0) as client:
                response = await client.get(
                    f"{self.endpoint}/api/tags",
                    headers={"Authorization": f"Bearer {self.api_key}"},
                )
                self._healthy = response.status_code == 200
                return self._healthy
        except Exception:
            self._healthy = False
            return False
