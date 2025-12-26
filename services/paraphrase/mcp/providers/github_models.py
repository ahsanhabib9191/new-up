"""GitHub Models provider using Azure AI inference endpoint."""
import time
from typing import Optional

import httpx

from utils.logger import get_logger
from core.config import get_settings
from mcp.providers.base import BaseLLMProvider, LLMResponse


logger = get_logger(__name__)
settings = get_settings()


class GitHubModelsProvider(BaseLLMProvider):
    """GitHub Models provider using PAT authentication."""
    
    def __init__(
        self,
        model: str = "Meta-Llama-3.1-8B-Instruct",
        timeout: float = 30.0,
    ):
        super().__init__("github_models", model, timeout)
        self.endpoint = settings.github_models_endpoint
        self.api_key = settings.github_pat
    
    async def generate(
        self,
        prompt: str,
        system_prompt: Optional[str] = None,
        temperature: float = 0.7,
        max_tokens: int = 1024,
        **kwargs
    ) -> LLMResponse:
        """Generate completion using GitHub Models."""
        if not self.api_key:
            raise ValueError("GitHub PAT not configured")
        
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
                    "github_models_error",
                    status=response.status_code,
                    response=response.text[:200],
                )
                raise Exception(f"GitHub Models API error: {response.status_code}")
            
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
        """Check GitHub Models availability."""
        if not self.api_key:
            self._healthy = False
            return False
        
        try:
            async with httpx.AsyncClient(timeout=5.0) as client:
                response = await client.get(
                    self.endpoint,
                    headers={"Authorization": f"Bearer {self.api_key}"},
                )
                self._healthy = response.status_code < 500
                return self._healthy
        except Exception as e:
            logger.warning("github_models_health_failed", error=str(e))
            self._healthy = False
            return False
