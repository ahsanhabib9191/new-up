"""OpenRouter provider for fallback LLM access."""
import time
from typing import Optional

import httpx

from utils.logger import get_logger
from core.config import get_settings
from mcp.providers.base import BaseLLMProvider, LLMResponse


logger = get_logger(__name__)
settings = get_settings()


class OpenRouterProvider(BaseLLMProvider):
    """OpenRouter provider for multi-model access."""
    
    def __init__(
        self,
        model: str = "meta-llama/llama-3.1-8b-instruct",
        timeout: float = 30.0,
    ):
        super().__init__("openrouter", model, timeout)
        self.endpoint = settings.openrouter_endpoint
        self.api_key = settings.openrouter_api_key
    
    async def generate(
        self,
        prompt: str,
        system_prompt: Optional[str] = None,
        temperature: float = 0.7,
        max_tokens: int = 1024,
        **kwargs
    ) -> LLMResponse:
        """Generate completion using OpenRouter."""
        if not self.api_key:
            raise ValueError("OpenRouter API key not configured")
        
        start_time = time.time()
        
        messages = []
        if system_prompt:
            messages.append({"role": "system", "content": system_prompt})
        messages.append({"role": "user", "content": prompt})
        
        async with httpx.AsyncClient(timeout=self.timeout) as client:
            response = await client.post(
                f"{self.endpoint}/chat/completions",
                headers={
                    "Authorization": f"Bearer {self.api_key}",
                    "Content-Type": "application/json",
                    "HTTP-Referer": "https://shothik.ai",
                    "X-Title": "Shothik AI Paraphrase",
                },
                json={
                    "model": self.model,
                    "messages": messages,
                    "temperature": temperature,
                    "max_tokens": max_tokens,
                },
            )
            
            if response.status_code != 200:
                self._healthy = False
                logger.error(
                    "openrouter_error",
                    status=response.status_code,
                    response=response.text[:200],
                )
                raise Exception(f"OpenRouter API error: {response.status_code}")
            
            data = response.json()
            
        latency = (time.time() - start_time) * 1000
        
        self._healthy = True
        
        return LLMResponse(
            content=data["choices"][0]["message"]["content"],
            model=self.model,
            provider=self.name,
            tokens_used=data.get("usage", {}).get("total_tokens"),
            latency_ms=latency,
        )
    
    async def health_check(self) -> bool:
        """Check OpenRouter availability."""
        if not self.api_key:
            self._healthy = False
            return False
        
        try:
            async with httpx.AsyncClient(timeout=5.0) as client:
                response = await client.get(
                    f"{self.endpoint}/models",
                    headers={"Authorization": f"Bearer {self.api_key}"},
                )
                self._healthy = response.status_code == 200
                return self._healthy
        except Exception as e:
            logger.warning("openrouter_health_failed", error=str(e))
            self._healthy = False
            return False
