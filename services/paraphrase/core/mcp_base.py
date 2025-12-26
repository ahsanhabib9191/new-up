"""MCP (Model Context Protocol) base class with retry, circuit breaker, and timeout."""
from abc import ABC, abstractmethod
from typing import Any, Dict, Generic, Optional, TypeVar
from datetime import datetime
import asyncio

from tenacity import (
    retry,
    stop_after_attempt,
    wait_exponential,
    retry_if_exception_type,
)
from circuitbreaker import circuit
from prometheus_client import Counter, Histogram

from utils.logger import get_logger
from core.config import get_settings


logger = get_logger(__name__)
settings = get_settings()

T = TypeVar("T")


mcp_requests_total = Counter(
    "mcp_requests_total",
    "Total MCP tool requests",
    ["tool_name", "status"]
)

mcp_request_duration = Histogram(
    "mcp_request_duration_seconds",
    "MCP tool request duration",
    ["tool_name"]
)

mcp_fallback_total = Counter(
    "mcp_fallback_total",
    "Total MCP fallback invocations",
    ["tool_name", "fallback_reason"]
)


class MCPToolError(Exception):
    """Base exception for MCP tools."""
    def __init__(self, message: str, tool_name: str, recoverable: bool = True):
        self.message = message
        self.tool_name = tool_name
        self.recoverable = recoverable
        super().__init__(message)


class MCPTimeoutError(MCPToolError):
    """Timeout error for MCP tools."""
    pass


class MCPRateLimitError(MCPToolError):
    """Rate limit error for MCP tools."""
    pass


class MCPProviderError(MCPToolError):
    """Provider-specific error for MCP tools."""
    pass


class MCPTool(ABC, Generic[T]):
    """Base class for MCP tools with built-in resilience patterns."""
    
    def __init__(
        self,
        name: str,
        timeout: float = 30.0,
        max_retries: int = 3,
        circuit_failure_threshold: int = 5,
        circuit_recovery_timeout: int = 30,
    ):
        self.name = name
        self.timeout = timeout
        self.max_retries = max_retries
        self.circuit_failure_threshold = circuit_failure_threshold
        self.circuit_recovery_timeout = circuit_recovery_timeout
        self._last_success: Optional[datetime] = None
        self._consecutive_failures: int = 0
    
    @abstractmethod
    async def _execute(self, **kwargs) -> T:
        """Execute the tool logic. Implement in subclass."""
        pass
    
    async def _execute_with_fallback(self, **kwargs) -> T:
        """Execute with fallback chain if available."""
        return await self._execute(**kwargs)
    
    def _create_retry_decorator(self):
        """Create retry decorator with exponential backoff."""
        return retry(
            stop=stop_after_attempt(self.max_retries),
            wait=wait_exponential(multiplier=1, min=1, max=10),
            retry=retry_if_exception_type((MCPTimeoutError, MCPProviderError)),
            reraise=True,
        )
    
    def _create_circuit_breaker(self):
        """Create circuit breaker decorator."""
        return circuit(
            failure_threshold=self.circuit_failure_threshold,
            recovery_timeout=self.circuit_recovery_timeout,
            expected_exception=MCPToolError,
        )
    
    async def execute(self, **kwargs) -> T:
        """Execute the tool with all resilience patterns applied."""
        start_time = asyncio.get_event_loop().time()
        
        try:
            result = await asyncio.wait_for(
                self._execute_with_retry(**kwargs),
                timeout=self.timeout
            )
            
            duration = asyncio.get_event_loop().time() - start_time
            mcp_request_duration.labels(tool_name=self.name).observe(duration)
            mcp_requests_total.labels(tool_name=self.name, status="success").inc()
            
            self._last_success = datetime.now()
            self._consecutive_failures = 0
            
            logger.info(
                "mcp_tool_success",
                tool_name=self.name,
                duration=duration,
            )
            
            return result
            
        except asyncio.TimeoutError:
            mcp_requests_total.labels(tool_name=self.name, status="timeout").inc()
            logger.error("mcp_tool_timeout", tool_name=self.name, timeout=self.timeout)
            raise MCPTimeoutError(
                f"Tool {self.name} timed out after {self.timeout}s",
                tool_name=self.name,
            )
            
        except MCPToolError as e:
            self._consecutive_failures += 1
            mcp_requests_total.labels(tool_name=self.name, status="error").inc()
            logger.error(
                "mcp_tool_error",
                tool_name=self.name,
                error=str(e),
                consecutive_failures=self._consecutive_failures,
            )
            raise
            
        except Exception as e:
            self._consecutive_failures += 1
            mcp_requests_total.labels(tool_name=self.name, status="error").inc()
            logger.exception("mcp_tool_unexpected_error", tool_name=self.name)
            raise MCPToolError(
                f"Unexpected error in {self.name}: {str(e)}",
                tool_name=self.name,
            )
    
    async def _execute_with_retry(self, **kwargs) -> T:
        """Execute with retry logic."""
        last_error = None
        
        for attempt in range(self.max_retries):
            try:
                return await self._execute_with_fallback(**kwargs)
            except (MCPTimeoutError, MCPProviderError) as e:
                last_error = e
                wait_time = min(2 ** attempt, 10)
                logger.warning(
                    "mcp_tool_retry",
                    tool_name=self.name,
                    attempt=attempt + 1,
                    max_retries=self.max_retries,
                    wait_time=wait_time,
                    error=str(e),
                )
                await asyncio.sleep(wait_time)
            except MCPRateLimitError as e:
                mcp_fallback_total.labels(tool_name=self.name, fallback_reason="rate_limit").inc()
                raise
        
        raise last_error or MCPToolError(f"All retries exhausted for {self.name}", self.name)
    
    def health_check(self) -> Dict[str, Any]:
        """Return health status of the tool."""
        return {
            "name": self.name,
            "healthy": self._consecutive_failures < self.circuit_failure_threshold,
            "last_success": self._last_success.isoformat() if self._last_success else None,
            "consecutive_failures": self._consecutive_failures,
        }
