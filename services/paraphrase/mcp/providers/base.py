"""Base LLM provider interface."""
from abc import ABC, abstractmethod
from typing import Any, Dict, Optional
from dataclasses import dataclass


@dataclass
class LLMResponse:
    """Standard LLM response format."""
    content: str
    model: str
    provider: str
    tokens_used: Optional[int] = None
    latency_ms: Optional[float] = None
    cached: bool = False


class BaseLLMProvider(ABC):
    """Abstract base class for LLM providers."""
    
    def __init__(self, name: str, model: str, timeout: float = 30.0):
        self.name = name
        self.model = model
        self.timeout = timeout
        self._healthy = True
    
    @abstractmethod
    async def generate(
        self,
        prompt: str,
        system_prompt: Optional[str] = None,
        temperature: float = 0.7,
        max_tokens: int = 1024,
        **kwargs
    ) -> LLMResponse:
        """Generate completion from the LLM."""
        pass
    
    @abstractmethod
    async def health_check(self) -> bool:
        """Check if the provider is healthy."""
        pass
    
    @property
    def is_healthy(self) -> bool:
        """Return current health status."""
        return self._healthy
