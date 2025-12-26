"""FastAPI Paraphrase Microservice - Main Application."""
import uuid
from contextlib import asynccontextmanager
from typing import Callable

import socketio
from fastapi import FastAPI, Request, Response
from fastapi.middleware.cors import CORSMiddleware
from prometheus_client import generate_latest, CONTENT_TYPE_LATEST, Counter, Histogram

from core.config import get_settings
from core.redis_client import redis_client
from core.neo4j_client import neo4j_client
from core.socket_manager import socket_manager
from utils.logger import configure_logging, get_logger, set_request_id
from routes.paraphrase import router as paraphrase_router
from mcp.providers.chain import llm_chain


settings = get_settings()
configure_logging(debug=settings.debug)
logger = get_logger(__name__)


http_requests_total = Counter(
    "http_requests_total",
    "Total HTTP requests",
    ["method", "path", "status"]
)

http_request_duration = Histogram(
    "http_request_duration_seconds",
    "HTTP request duration",
    ["method", "path"]
)


@asynccontextmanager
async def lifespan(app: FastAPI):
    """Application lifespan manager."""
    logger.info("starting_paraphrase_service", version=settings.app_version)
    
    await redis_client.connect()
    await neo4j_client.connect()
    
    yield
    
    logger.info("shutting_down_paraphrase_service")
    await neo4j_client.disconnect()
    await redis_client.disconnect()


fastapi_app = FastAPI(
    title=settings.app_name,
    version=settings.app_version,
    lifespan=lifespan,
)

fastapi_app.add_middleware(
    CORSMiddleware,
    allow_origins=["*"],
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)

fastapi_app.include_router(paraphrase_router, prefix="/api/v1")


@fastapi_app.middleware("http")
async def request_middleware(request: Request, call_next: Callable) -> Response:
    """Add request ID, logging, and metrics to each request."""
    request_id = request.headers.get("X-Request-ID", str(uuid.uuid4())[:8])
    set_request_id(request_id)
    
    import time
    start_time = time.time()
    
    logger.info(
        "request_started",
        method=request.method,
        path=request.url.path,
    )
    
    response = await call_next(request)
    
    duration = time.time() - start_time
    
    http_requests_total.labels(
        method=request.method,
        path=request.url.path,
        status=response.status_code,
    ).inc()
    
    http_request_duration.labels(
        method=request.method,
        path=request.url.path,
    ).observe(duration)
    
    response.headers["X-Request-ID"] = request_id
    
    logger.info(
        "request_completed",
        method=request.method,
        path=request.url.path,
        status=response.status_code,
        duration=duration,
    )
    
    return response


@fastapi_app.get("/health")
async def health_check():
    """Health check endpoint."""
    redis_health = await redis_client.health_check()
    neo4j_health = await neo4j_client.health_check()
    llm_health = await llm_chain.health_check()
    
    llm_providers_healthy = any(
        provider.get("healthy", False) 
        for provider in llm_health.values()
    )
    
    overall_healthy = redis_health["healthy"] and llm_providers_healthy
    
    return {
        "status": "healthy" if overall_healthy else "degraded",
        "version": settings.app_version,
        "components": {
            "redis": redis_health,
            "neo4j": neo4j_health,
            "llm_providers": llm_health,
        }
    }


@fastapi_app.get("/health/ready")
async def readiness_check():
    """Readiness check for load balancers."""
    redis_health = await redis_client.health_check()
    
    if not redis_health["healthy"]:
        return Response(status_code=503, content="Service not ready")
    
    return {"status": "ready"}


@fastapi_app.get("/health/live")
async def liveness_check():
    """Liveness check for container orchestration."""
    return {"status": "alive"}


@fastapi_app.get("/metrics")
async def metrics():
    """Prometheus metrics endpoint."""
    return Response(
        content=generate_latest(),
        media_type=CONTENT_TYPE_LATEST,
    )


@fastapi_app.get("/")
async def root():
    """Root endpoint."""
    return {
        "service": settings.app_name,
        "version": settings.app_version,
        "status": "running",
        "socket_io": True,
    }


app = socketio.ASGIApp(
    socket_manager.sio,
    fastapi_app,
    socketio_path='socket.io',
)


if __name__ == "__main__":
    import uvicorn
    uvicorn.run(
        "services.paraphrase.main:app",
        host=settings.host,
        port=settings.port,
        reload=settings.debug,
    )
