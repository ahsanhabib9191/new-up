"""LLM provider chain with fallback logic."""
from typing import List, Optional

from utils.logger import get_logger
from mcp.providers.base import BaseLLMProvider, LLMResponse
from mcp.providers.github_models import GitHubModelsProvider
from mcp.providers.ollama import OllamaProvider
from mcp.providers.openrouter import OpenRouterProvider


logger = get_logger(__name__)


class LLMProviderChain:
    """Chain of LLM providers with automatic fallback.
    
    Provider priority:
    1. GitHub Models (Llama 3.1 8B) - Primary
    2. Ollama Cloud - Secondary
    3. OpenRouter (Llama 3.2) - Fallback
    """
    
    def __init__(self):
        self.providers: List[BaseLLMProvider] = []
        self._initialize_providers()
    
    def _initialize_providers(self):
        """Initialize provider chain in priority order."""
        self.providers = [
            GitHubModelsProvider(),
            OllamaProvider(),
            OpenRouterProvider(),
        ]
        logger.info(
            "llm_chain_initialized",
            providers=[p.name for p in self.providers],
        )
    
    async def generate(
        self,
        prompt: str,
        system_prompt: Optional[str] = None,
        temperature: float = 0.7,
        max_tokens: int = 1024,
        **kwargs
    ) -> LLMResponse:
        """Generate using first healthy provider."""
        last_error = None
        
        for provider in self.providers:
            if not provider.is_healthy:
                logger.debug(
                    "skipping_unhealthy_provider",
                    provider=provider.name,
                )
                continue
            
            try:
                response = await provider.generate(
                    prompt=prompt,
                    system_prompt=system_prompt,
                    temperature=temperature,
                    max_tokens=max_tokens,
                    **kwargs,
                )
                logger.info(
                    "llm_generation_success",
                    provider=provider.name,
                    model=provider.model,
                    latency_ms=response.latency_ms,
                )
                return response
                
            except Exception as e:
                last_error = e
                logger.warning(
                    "llm_provider_failed",
                    provider=provider.name,
                    error=str(e),
                )
                continue
        
        for provider in self.providers:
            try:
                response = await provider.generate(
                    prompt=prompt,
                    system_prompt=system_prompt,
                    temperature=temperature,
                    max_tokens=max_tokens,
                    **kwargs,
                )
                return response
            except Exception as e:
                last_error = e
                continue
        
        raise Exception(f"All LLM providers failed. Last error: {last_error}")
    
    async def health_check(self) -> dict:
        """Check health of all providers."""
        results = {}
        for provider in self.providers:
            try:
                healthy = await provider.health_check()
                results[provider.name] = {
                    "healthy": healthy,
                    "model": provider.model,
                }
            except Exception as e:
                results[provider.name] = {
                    "healthy": False,
                    "error": str(e),
                }
        return results


llm_chain = LLMProviderChain()


async def get_llm_chain() -> LLMProviderChain:
    """Get LLM chain instance."""
    return llm_chain
