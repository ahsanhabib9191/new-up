"""MCP Paraphrase Tool - Core paraphrasing logic with deep content understanding.

Enhanced with:
- Auto-freeze term detection for domain-specific preservation
- Semantic similarity quality scoring (target: 0.75+)
- Sentiment and relationship preservation validation
- Optimized prompts for LLaMA models
"""
import time
from typing import Optional

from core.mcp_base import MCPTool
from core.redis_client import redis_client
from core.neo4j_client import neo4j_client
from core.config import get_settings
from core.content_understanding import content_understanding_engine, ContentUnderstanding
from core.intelligent_prompt_v2 import intelligent_prompt_v2
from core.output_validator import output_validator
from core.formatting_restorer import formatting_restorer
from core.user_learning import user_learning
from core.auto_freeze import auto_freeze_extractor
from core.prompt_builder import prompt_builder, PromptConstraints
from mcp.providers.chain import llm_chain
from models.paraphrase import (
    ParaphraseRequest,
    ParaphraseResponse,
    ParaphraseMode,
    LengthOption,
    ExtractedContent,
    ValidationInfo,
    HighlightPosition,
)
from utils.logger import get_logger


logger = get_logger(__name__)
settings = get_settings()


class ParaphraseTool(MCPTool[ParaphraseResponse]):
    """MCP tool for intelligent paraphrasing with content understanding."""
    
    def __init__(self):
        super().__init__(
            name="paraphrase",
            timeout=settings.llm_timeout,
            max_retries=settings.llm_max_retries,
        )
    
    def _get_cache_key(
        self,
        text: str,
        mode: ParaphraseMode,
        language: str,
        tone: Optional[str] = None,
        length: str = "balanced",
    ) -> str:
        """Generate cache key for paraphrase request."""
        import hashlib
        text_hash = hashlib.md5(text.encode()).hexdigest()[:16]
        tone_str = tone or "none"
        return f"paraphrase:{mode.value}:{tone_str}:{length}:{language}:{text_hash}"
    
    async def _check_cache(self, cache_key: str) -> Optional[ParaphraseResponse]:
        """Check cache for existing paraphrase."""
        cached = await redis_client.get_json(cache_key)
        if cached:
            logger.debug("paraphrase_cache_hit", key=cache_key)
            cached["cached"] = True
            return ParaphraseResponse(**cached)
        return None
    
    async def _save_to_cache(
        self,
        cache_key: str,
        response: ParaphraseResponse,
        ttl: int = 3600,
    ):
        """Save paraphrase to cache."""
        data = response.model_dump()
        data.pop("cached", None)
        await redis_client.set_json(cache_key, data, ttl)
    
    def _build_highlight_positions(
        self,
        understanding: ContentUnderstanding,
    ) -> list[HighlightPosition]:
        """Build highlight positions for frontend."""
        positions = []
        
        for entity in understanding.entities:
            if entity.position:
                positions.append(HighlightPosition(
                    start=entity.position.start,
                    end=entity.position.end,
                    text=entity.text,
                    highlight_type=f"entity_{entity.entity_type}",
                    preserve=entity.preserve,
                ))
        
        for emphasis in understanding.emphasis_points:
            if emphasis.position:
                positions.append(HighlightPosition(
                    start=emphasis.position.start,
                    end=emphasis.position.end,
                    text=emphasis.text,
                    highlight_type=f"emphasis_{emphasis.emphasis_type}",
                    preserve=False,
                ))
        
        positions.sort(key=lambda p: p.start)
        
        return positions
    
    async def _execute(self, **kwargs) -> ParaphraseResponse:
        """Execute intelligent paraphrasing."""
        request: ParaphraseRequest = kwargs["request"]
        start_time = time.time()
        
        tone_str = request.tone.value if request.tone else None
        cache_key = self._get_cache_key(
            request.text,
            request.mode,
            request.language,
            tone_str,
            request.length.value,
        )
        cached_response = await self._check_cache(cache_key)
        if cached_response:
            cached_response.latency_ms = (time.time() - start_time) * 1000
            return cached_response
        
        understanding = None
        extracted_content = None
        auto_frozen_by_system = []
        
        if request.enable_deep_understanding:
            understanding = await content_understanding_engine.extract_understanding(
                text=request.text,
                user_preserve_terms=list(request.preserve_terms),
            )
            
            try:
                auto_freeze_result = await auto_freeze_extractor.detect_auto_freeze_terms(
                    text=request.text,
                    detected_domain=understanding.domain.value if understanding else None,
                )
                auto_frozen_by_system = auto_freeze_result.get_terms()
                
                for term in auto_frozen_by_system:
                    if term not in understanding.preserve_terms:
                        understanding.preserve_terms.append(term)
                
                logger.info(
                    "auto_freeze_detected",
                    count=len(auto_frozen_by_system),
                    terms=auto_frozen_by_system[:5],
                    domain=auto_freeze_result.domain,
                )
            except Exception as e:
                logger.warning("auto_freeze_detection_failed", error=str(e))
            
            if request.user_id:
                user_auto_freeze_terms = await user_learning.get_auto_freeze_terms(
                    user_id=request.user_id,
                    domain=understanding.domain.value,
                )
                for term in user_auto_freeze_terms:
                    if term not in understanding.preserve_terms:
                        understanding.preserve_terms.append(term)
            
            highlight_positions = self._build_highlight_positions(understanding)
            
            extracted_content = ExtractedContent(
                entities=[e.to_dict() for e in understanding.entities],
                relationships=[r.to_dict() for r in understanding.relationships],
                preserve_terms=understanding.preserve_terms,
                domain=understanding.domain.value,
                highlight_positions=highlight_positions,
            )
            
            system_prompt, user_prompt = intelligent_prompt_v2.create(
                text=request.text,
                understanding=understanding,
                mode=request.mode.value,
                tone=tone_str,
                length=request.length.value,
                preserve_formatting=request.preserve_formatting,
            )
        else:
            system_prompt = self._get_simple_system_prompt(request.mode)
            user_prompt = request.text
            
            if request.preserve_terms:
                system_prompt += f"\n\nIMPORTANT: Keep these terms unchanged: {', '.join(request.preserve_terms)}"
        
        if request.language != "en":
            system_prompt += f"\n\nThe text is in language code '{request.language}'. Maintain the same language in your output."
        
        temperature = 0.7 if request.mode == ParaphraseMode.CREATIVE else 0.5
        
        word_count = len(request.text.split())
        max_tokens = int(word_count * 1.5 * 1.3)
        max_tokens = max(100, min(max_tokens, 2048))
        
        llm_response = await llm_chain.generate(
            prompt=user_prompt,
            system_prompt=system_prompt,
            temperature=temperature,
            max_tokens=max_tokens,
        )
        
        paraphrased_text = llm_response.content.strip()
        
        if request.preserve_formatting and understanding:
            paraphrased_text = formatting_restorer.restore_formatting(
                original_text=request.text,
                paraphrased_text=paraphrased_text,
                understanding=understanding,
            )
        
        validation_info = None
        if understanding:
            try:
                validation_result = await output_validator.validate_enhanced(
                    original_text=request.text,
                    paraphrased_text=paraphrased_text,
                    understanding=understanding,
                    target_length=request.length.value,
                    frozen_terms=auto_frozen_by_system,
                )
            except Exception as e:
                logger.warning("enhanced_validation_fallback", error=str(e))
                validation_result = output_validator.validate(
                    original_text=request.text,
                    paraphrased_text=paraphrased_text,
                    understanding=understanding,
                    target_length=request.length.value,
                )
            
            validation_info = ValidationInfo(
                is_valid=validation_result.is_valid,
                quality_score=validation_result.quality_score,
                terms_preserved=validation_result.preserved_terms_found,
                terms_expected=validation_result.preserved_terms_expected,
                relationships_preserved=validation_result.relationships_preserved,
                relationships_expected=validation_result.relationships_expected,
                issues=[
                    {"type": i.issue_type, "message": i.message, "severity": i.severity}
                    for i in validation_result.issues
                ],
            )
        
        auto_frozen = list(auto_frozen_by_system)
        if request.user_id and understanding:
            user_recorded = await user_learning.record_preserved_terms(
                user_id=request.user_id,
                terms=understanding.preserve_terms,
                mode=request.mode.value,
                domain=understanding.domain.value,
            )
            for term in user_recorded:
                if term not in auto_frozen:
                    auto_frozen.append(term)
        
        latency = (time.time() - start_time) * 1000
        
        response = ParaphraseResponse(
            original_text=request.text,
            paraphrased_text=paraphrased_text,
            mode=request.mode,
            tone=request.tone,
            length=request.length,
            language=request.language,
            latency_ms=latency,
            provider=llm_response.provider,
            model=llm_response.model,
            extracted=extracted_content,
            validation=validation_info,
            auto_frozen_terms=auto_frozen,
        )
        
        await self._save_to_cache(cache_key, response, ttl=settings.cache_ttl_phrase)
        
        if neo4j_client.is_connected:
            try:
                await neo4j_client.save_paraphrase_history(
                    user_id=request.user_id or "anonymous",
                    input_text=request.text,
                    output_text=paraphrased_text,
                    mode=request.mode.value,
                )
            except Exception as e:
                logger.warning("neo4j_history_save_failed", error=str(e))
        
        logger.info(
            "paraphrase_completed",
            mode=request.mode.value,
            tone=tone_str,
            length=request.length.value,
            input_length=len(request.text),
            output_length=len(paraphrased_text),
            latency_ms=latency,
            provider=llm_response.provider,
            deep_understanding=request.enable_deep_understanding,
            entities_extracted=len(understanding.entities) if understanding else 0,
            relationships_extracted=len(understanding.relationships) if understanding else 0,
            quality_score=validation_info.quality_score if validation_info else None,
        )
        
        return response
    
    def _get_simple_system_prompt(self, mode: ParaphraseMode) -> str:
        """Get simple system prompt for non-deep understanding mode."""
        prompts = {
            ParaphraseMode.STANDARD: """You are an expert paraphraser. Rewrite the given text while:
- Preserving the original meaning exactly
- Using different sentence structures and vocabulary
- Maintaining the same tone and formality level
- Keeping any technical terms accurate
Return only the paraphrased text, no explanations.""",

            ParaphraseMode.FLUENT: """You are an expert at making text flow naturally. Rewrite the given text to:
- Sound more natural and conversational
- Remove awkward phrasing
- Improve readability and flow
- Keep the original meaning intact
Return only the paraphrased text, no explanations.""",

            ParaphraseMode.FORMAL: """You are an expert at formal writing. Rewrite the given text to:
- Use formal, professional language
- Employ sophisticated vocabulary appropriately
- Maintain proper academic or business tone
- Keep the original meaning intact
Return only the paraphrased text, no explanations.""",

            ParaphraseMode.SIMPLE: """You are an expert at simplification. Rewrite the given text to:
- Use simpler words and shorter sentences
- Make it easy to understand for general audiences
- Remove jargon and complex terminology
- Keep the core meaning intact
Return only the paraphrased text, no explanations.""",

            ParaphraseMode.CREATIVE: """You are a creative writer. Rewrite the given text to:
- Use more creative and engaging language
- Add vivid descriptions and varied vocabulary
- Make it more interesting to read
- Keep the original meaning while enhancing expression
Return only the paraphrased text, no explanations.""",

            ParaphraseMode.ACADEMIC: """You are an academic writing expert. Rewrite the given text to:
- Use scholarly language and proper academic tone
- Include appropriate hedging and qualifications
- Employ discipline-appropriate terminology
- Maintain objectivity and precision
Return only the paraphrased text, no explanations.""",

            ParaphraseMode.HUMANIZE: """You are an expert at making AI-generated text sound human. Rewrite the given text to:
- Add natural variations and imperfections
- Include conversational elements where appropriate
- Vary sentence structure and length naturally
- Remove overly perfect or robotic phrasing
- Keep the original meaning and key information
Return only the paraphrased text, no explanations.""",
        }
        return prompts.get(mode, prompts[ParaphraseMode.STANDARD])


paraphrase_tool = ParaphraseTool()
