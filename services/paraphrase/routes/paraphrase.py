"""Paraphrase API routes."""
import asyncio
from fastapi import APIRouter, HTTPException, BackgroundTasks

from models.paraphrase import (
    ParaphraseRequest,
    ParaphraseResponse,
    SynonymRequest,
    SynonymResponse,
)
from mcp.paraphrase_tool import paraphrase_tool
from mcp.providers.chain import llm_chain
from core.redis_client import redis_client
from core.stream_processor import StreamProcessor
from core.config import get_settings
from utils.logger import get_logger


logger = get_logger(__name__)
settings = get_settings()

router = APIRouter(prefix="/paraphrase", tags=["paraphrase"])


async def stream_response_to_socket(
    response: ParaphraseResponse,
    request: ParaphraseRequest,
):
    """Stream paraphrase response via Socket.IO in background."""
    if not request.socket_id or not request.event_id:
        return
    
    try:
        processor = StreamProcessor(
            socket_id=request.socket_id,
            event_id=request.event_id,
            original_text=request.text,
            language=request.language,
        )
        await processor.process_full_response(response.paraphrased_text)
    except Exception as e:
        logger.error(
            "stream_error",
            socket_id=request.socket_id,
            event_id=request.event_id,
            error=str(e),
        )


@router.post("", response_model=ParaphraseResponse)
@router.post("/", response_model=ParaphraseResponse)
async def paraphrase_text(
    request: ParaphraseRequest,
    background_tasks: BackgroundTasks,
) -> ParaphraseResponse:
    """Paraphrase text using AI with semantic awareness."""
    try:
        response = await paraphrase_tool.execute(request=request)
        
        if request.socket_id and request.event_id:
            background_tasks.add_task(
                stream_response_to_socket,
                response,
                request,
            )
        
        return response
    except Exception as e:
        logger.error("paraphrase_error", error=str(e))
        raise HTTPException(status_code=500, detail=str(e))


@router.post("/synonyms", response_model=SynonymResponse)
async def get_synonyms(request: SynonymRequest) -> SynonymResponse:
    """Get contextual synonyms for a word."""
    cache_key = f"syn:{request.word}:{request.mode.value}:{request.language}"
    
    cached = await redis_client.get_json(cache_key)
    if cached:
        cached["cached"] = True
        return SynonymResponse(**cached)
    
    try:
        system_prompt = f"""You are a vocabulary expert. Provide synonyms for the word that fit the following style: {request.mode.value}.
Return ONLY a JSON array of 5-8 synonym strings, ordered by relevance.
Example output: ["word1", "word2", "word3"]
Only output the JSON array, no other text or objects."""

        prompt = f"Word: {request.word}"
        if request.context:
            prompt += f"\nContext: {request.context}"
        
        llm_response = await llm_chain.generate(
            prompt=prompt,
            system_prompt=system_prompt,
            temperature=0.3,
            max_tokens=200,
        )
        
        import json
        content = llm_response.content.strip()
        if content.startswith("```"):
            content = content.split("```")[1]
            if content.startswith("json"):
                content = content[4:]
        
        synonyms = json.loads(content)
        
        if synonyms and isinstance(synonyms[0], dict):
            synonyms = [s.get("word", s.get("synonym", str(s))) for s in synonyms]
        synonyms = [str(s) for s in synonyms]
        
        response = SynonymResponse(
            word=request.word,
            synonyms=synonyms[:8],
            context_relevant=synonyms[:3] if request.context else [],
        )
        
        await redis_client.set_json(
            cache_key,
            response.model_dump(),
            ttl=settings.cache_ttl_synonym,
        )
        
        return response
        
    except Exception as e:
        logger.error("synonym_error", word=request.word, error=str(e))
        raise HTTPException(status_code=500, detail=str(e))


@router.get("/modes")
async def list_modes():
    """List available paraphrase modes."""
    from models.paraphrase import ParaphraseMode
    return {
        "modes": [
            {
                "id": mode.value,
                "name": mode.name.title(),
                "description": get_mode_description(mode),
            }
            for mode in ParaphraseMode
        ]
    }


def get_mode_description(mode) -> str:
    """Get human-readable description for a mode."""
    descriptions = {
        "standard": "Balanced paraphrasing that preserves meaning",
        "fluent": "Makes text flow more naturally",
        "formal": "Professional and business-appropriate language",
        "simple": "Easy to understand for general audiences",
        "creative": "More engaging and vivid expression",
        "academic": "Scholarly and research-appropriate tone",
        "humanize": "Makes AI-generated text sound more natural",
    }
    return descriptions.get(mode.value, "")
