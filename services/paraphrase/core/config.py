"""Configuration management for paraphrase service."""
import os
from functools import lru_cache
from pydantic_settings import BaseSettings
from typing import Optional


class Settings(BaseSettings):
    """Application settings loaded from environment variables."""
    
    app_name: str = "Paraphrase Service"
    app_version: str = "1.0.0"
    debug: bool = False
    
    host: str = "0.0.0.0"
    port: int = 8000
    
    redis_url: str = os.getenv("REDIS_URL", "redis://localhost:6379")
    redis_max_connections: int = 10
    redis_socket_timeout: float = 5.0
    
    neo4j_uri: Optional[str] = os.getenv("NEO4J_URI")
    neo4j_user: str = os.getenv("NEO4J_USER", "neo4j")
    neo4j_password: Optional[str] = os.getenv("NEO4J_PASSWORD")
    
    github_pat: Optional[str] = (
        os.getenv("GITHUB_PAT") or 
        os.getenv("GITHUB_PAT_NEW") or 
        os.getenv("GITHUB_PERSONAL_ACCESS_TOKEN")
    )
    github_models_endpoint: str = "https://models.inference.ai.azure.com"
    
    ollama_api_key: Optional[str] = os.getenv("OLLAMA_API_KEY")
    ollama_endpoint: Optional[str] = os.getenv("OLLAMA_ENDPOINT")
    ollama_enabled: bool = os.getenv("OLLAMA_ENABLED", "false").lower() == "true"
    
    openrouter_api_key: Optional[str] = os.getenv("OPENROUTER_API_KEY")
    openrouter_endpoint: str = "https://openrouter.ai/api/v1"
    
    default_llm_model: str = "Meta-Llama-3.1-8B-Instruct"
    llm_timeout: float = 30.0
    llm_max_retries: int = 3
    
    cache_ttl_synonym: int = 86400  # 24 hours
    cache_ttl_phrase: int = 3600    # 1 hour
    cache_ttl_session: int = 1800   # 30 minutes
    
    circuit_breaker_failure_threshold: int = 5
    circuit_breaker_recovery_timeout: int = 30
    
    paraphrase_use_legacy: bool = os.getenv("PARAPHRASE_USE_LEGACY", "false").lower() == "true"
    
    class Config:
        env_file = ".env"
        extra = "ignore"


@lru_cache()
def get_settings() -> Settings:
    """Get cached settings instance."""
    return Settings()
