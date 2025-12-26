"""Intelligent Prompt Builder for constraint-aware paraphrasing.

This module builds intelligent prompts that inject extracted constraints
(relationships, entities, emotions, emphasis) into the LLM prompt to ensure
perfect meaning preservation while allowing style/tone transformation.
"""
import json
from dataclasses import dataclass
from typing import Optional
from enum import Enum

from core.content_understanding import ContentUnderstanding, DomainType
from utils.logger import get_logger


logger = get_logger(__name__)


class ToneAdjustment(str, Enum):
    """Tone adjustment options."""
    POSITIVE = "positive"
    NEUTRAL = "neutral"
    CRITICAL = "critical"


class LengthAdjustment(str, Enum):
    """Length adjustment options."""
    CONCISE = "concise"
    BALANCED = "balanced"
    EXPANDED = "expanded"


@dataclass
class PromptConfig:
    """Configuration for prompt building."""
    mode: str = "standard"
    tone: Optional[ToneAdjustment] = None
    length: LengthAdjustment = LengthAdjustment.BALANCED
    preserve_formatting: bool = True
    max_relationship_constraints: int = 10
    max_emotion_constraints: int = 5
    max_emphasis_constraints: int = 5


MODE_INSTRUCTIONS = {
    "standard": """MODE: STANDARD
- Preserve the original meaning exactly
- Use different sentence structures and vocabulary
- Maintain the same tone and formality level
- Keep any technical terms accurate
- Sound natural, not robotic""",

    "fluent": """MODE: FLUENT
- Make the text flow more naturally
- Remove awkward phrasing and improve readability
- Use smooth transitions between ideas
- Keep the original meaning intact
- Prioritize natural speech patterns""",

    "formal": """MODE: FORMAL
- Use sophisticated, professional vocabulary
- Employ formal tone with no contractions
- Create complex, well-structured sentences
- Maintain business/academic appropriateness
- Keep technical accuracy intact""",

    "simple": """MODE: SIMPLIFIED
- Use simpler, common vocabulary
- Create short, clear sentences
- Make content easy to understand for general audiences
- Remove jargon and explain complex concepts
- Keep the core meaning intact""",

    "creative": """MODE: CREATIVE
- Use engaging and imaginative language
- Employ metaphors and vivid imagery where appropriate
- Add narrative elements to make content compelling
- Create emotional appeal while preserving meaning
- Maintain storytelling quality""",

    "academic": """MODE: ACADEMIC
- Use scholarly vocabulary and precise terminology
- Include appropriate hedging and qualifications
- Employ evidence-based language patterns
- Maintain objectivity and precision
- Preserve citations and references exactly""",

    "humanize": """MODE: HUMANIZE (AI Detection Bypass)
- Add natural variations and slight imperfections
- Include conversational elements where appropriate
- Vary sentence structure and length naturally
- Remove overly perfect or robotic phrasing
- Add subtle personal touches while keeping meaning""",
}

TONE_INSTRUCTIONS = {
    ToneAdjustment.POSITIVE: """TONE SHIFT: POSITIVE
- Shift language toward optimistic and encouraging
- Use hopeful and constructive phrasing
- Emphasize opportunities and benefits
- Maintain original facts while improving tone""",

    ToneAdjustment.NEUTRAL: """TONE SHIFT: NEUTRAL
- Shift toward objective, fact-based language
- Remove emotional language and bias
- Present information without judgment
- Use balanced, impartial phrasing""",

    ToneAdjustment.CRITICAL: """TONE SHIFT: CRITICAL
- Shift toward analytical and evaluative language
- Include questioning and examination
- Present logical analysis of claims
- Use measured, thoughtful critique""",
}

LENGTH_INSTRUCTIONS = {
    LengthAdjustment.CONCISE: """LENGTH: CONCISE (20-30% shorter)
- Reduce word count while preserving ALL key information
- Remove redundant phrases and filler words
- Combine related sentences where possible
- Prioritize clarity over elaboration
- Do NOT omit any important details""",

    LengthAdjustment.BALANCED: """LENGTH: BALANCED
- Maintain approximately the same length as original
- Keep the same level of detail and explanation
- Match the original's information density""",

    LengthAdjustment.EXPANDED: """LENGTH: EXPANDED (30-50% longer)
- Add explanatory context without new information
- Elaborate on existing points for clarity
- Include transitional phrases for flow
- Expand abbreviations and technical terms
- Do NOT add information not implied by the original""",
}


class IntelligentPromptBuilder:
    """Builds intelligent prompts with extracted constraints."""
    
    def __init__(self):
        self.mode_instructions = MODE_INSTRUCTIONS
        self.tone_instructions = TONE_INSTRUCTIONS
        self.length_instructions = LENGTH_INSTRUCTIONS
    
    def build_system_prompt(
        self,
        understanding: ContentUnderstanding,
        config: PromptConfig,
    ) -> str:
        """
        Build a comprehensive system prompt with all constraints.
        
        Args:
            understanding: Extracted content understanding
            config: Prompt configuration options
            
        Returns:
            System prompt string with all constraints
        """
        sections = []
        
        sections.append(self._build_core_rules())
        sections.append(self._build_mode_section(config.mode))
        
        if config.tone:
            sections.append(self._build_tone_section(config.tone))
        
        sections.append(self._build_length_section(config.length))
        
        relationship_section = self._build_relationship_constraints(
            understanding, config.max_relationship_constraints
        )
        if relationship_section:
            sections.append(relationship_section)
        
        preserve_section = self._build_preserve_terms_section(understanding)
        if preserve_section:
            sections.append(preserve_section)
        
        emotion_section = self._build_emotion_constraints(
            understanding, config.max_emotion_constraints
        )
        if emotion_section:
            sections.append(emotion_section)
        
        emphasis_section = self._build_emphasis_constraints(
            understanding, config.max_emphasis_constraints
        )
        if emphasis_section:
            sections.append(emphasis_section)
        
        if config.preserve_formatting:
            sections.append(self._build_formatting_section())
        
        sections.append(self._build_output_rules())
        
        system_prompt = "\n\n".join(sections)
        
        logger.debug(
            "system_prompt_built",
            mode=config.mode,
            tone=config.tone.value if config.tone else None,
            length=config.length.value,
            prompt_length=len(system_prompt),
            relationships=len(understanding.relationships),
            preserve_terms=len(understanding.preserve_terms),
        )
        
        return system_prompt
    
    def _build_core_rules(self) -> str:
        """Build fundamental paraphrasing rules."""
        return """CORE PARAPHRASING RULES:
You are an expert paraphraser. Follow these inviolable rules:

1. MAINTAIN MEANING - Preserve the original meaning exactly
2. MAINTAIN INTENT - Keep the original writer's intent intact
3. MAINTAIN RELATIONSHIPS - All entity relationships must be preserved
4. NO SUMMARIZATION - Don't compress or reduce content
5. NO ADDITION - Don't add new information not in the original
6. NO OMISSION - Don't remove important details
7. AUTHENTIC VOICE - Sound natural, not robotic or mechanical"""

    def _build_mode_section(self, mode: str) -> str:
        """Build mode-specific instructions."""
        mode_lower = mode.lower()
        return self.mode_instructions.get(
            mode_lower,
            self.mode_instructions["standard"]
        )
    
    def _build_tone_section(self, tone: ToneAdjustment) -> str:
        """Build tone adjustment instructions."""
        return self.tone_instructions.get(tone, "")
    
    def _build_length_section(self, length: LengthAdjustment) -> str:
        """Build length adjustment instructions."""
        return self.length_instructions.get(
            length,
            self.length_instructions[LengthAdjustment.BALANCED]
        )
    
    def _build_relationship_constraints(
        self,
        understanding: ContentUnderstanding,
        max_constraints: int,
    ) -> str:
        """Build relationship preservation constraints."""
        if not understanding.relationships:
            return ""
        
        lines = ["RELATIONSHIP CONSTRAINTS - PRESERVE EXACTLY:"]
        
        for rel in understanding.relationships[:max_constraints]:
            rel_str = f"- {rel.source} → {rel.text} → {rel.target}"
            if rel.relationship_type:
                rel_str += f" ({rel.relationship_type})"
            lines.append(rel_str)
        
        lines.append("\nThese relationships MUST appear in your paraphrase with the same meaning.")
        
        return "\n".join(lines)
    
    def _build_preserve_terms_section(
        self,
        understanding: ContentUnderstanding,
    ) -> str:
        """Build terms that must be preserved exactly."""
        terms = understanding.get_terms_to_preserve()
        if not terms:
            return ""
        
        lines = ["PRESERVE THESE TERMS EXACTLY (do not change, synonym, or paraphrase):"]
        for term in terms[:20]:
            lines.append(f"- \"{term}\"")
        
        return "\n".join(lines)
    
    def _build_emotion_constraints(
        self,
        understanding: ContentUnderstanding,
        max_constraints: int,
    ) -> str:
        """Build emotion/sentiment preservation constraints."""
        if not understanding.emotions:
            return ""
        
        lines = ["EMOTION/SENTIMENT CONSTRAINTS:"]
        
        for emotion in understanding.emotions[:max_constraints]:
            subject = f" (felt by {emotion.subject})" if emotion.subject else ""
            lines.append(
                f"- \"{emotion.trigger_text}\" conveys {emotion.sentiment} "
                f"sentiment with {emotion.intensity} intensity{subject}"
            )
        
        lines.append("\nMaintain these emotional tones in your paraphrase.")
        
        return "\n".join(lines)
    
    def _build_emphasis_constraints(
        self,
        understanding: ContentUnderstanding,
        max_constraints: int,
    ) -> str:
        """Build emphasis preservation constraints."""
        if not understanding.emphasis_points:
            return ""
        
        lines = ["EMPHASIS POINTS - MAINTAIN EMPHASIS ON:"]
        
        for emphasis in understanding.emphasis_points[:max_constraints]:
            lines.append(f"- \"{emphasis.text}\" ({emphasis.emphasis_type})")
        
        lines.append("\nThese points should remain emphasized in your paraphrase.")
        
        return "\n".join(lines)
    
    def _build_formatting_section(self) -> str:
        """Build formatting preservation instructions."""
        return """FORMATTING RULES:
- Preserve bold text markers (** or __)
- Preserve italic text markers (* or _)
- Preserve bullet lists and numbered lists
- Preserve paragraph breaks
- Preserve headings and subheadings
- Maintain the same structural organization"""

    def _build_output_rules(self) -> str:
        """Build output format rules."""
        return """OUTPUT RULES:
- Return ONLY the paraphrased text
- Do NOT include explanations, notes, or meta-commentary
- Do NOT prefix with phrases like "Here's the paraphrase:"
- Start directly with the paraphrased content"""


class IntelligentParaphrasePrompt:
    """Complete intelligent paraphrase prompt with all components."""
    
    def __init__(self):
        self.builder = IntelligentPromptBuilder()
    
    def create(
        self,
        text: str,
        understanding: ContentUnderstanding,
        mode: str = "standard",
        tone: Optional[str] = None,
        length: str = "balanced",
        preserve_formatting: bool = True,
    ) -> tuple[str, str]:
        """
        Create complete prompt pair (system, user) for paraphrasing.
        
        Args:
            text: Original text to paraphrase
            understanding: Extracted content understanding
            mode: Paraphrase mode
            tone: Optional tone adjustment
            length: Length adjustment
            preserve_formatting: Whether to preserve formatting
            
        Returns:
            Tuple of (system_prompt, user_prompt)
        """
        tone_enum = None
        if tone:
            try:
                tone_enum = ToneAdjustment(tone.lower())
            except ValueError:
                pass
        
        try:
            length_enum = LengthAdjustment(length.lower())
        except ValueError:
            length_enum = LengthAdjustment.BALANCED
        
        config = PromptConfig(
            mode=mode,
            tone=tone_enum,
            length=length_enum,
            preserve_formatting=preserve_formatting,
        )
        
        system_prompt = self.builder.build_system_prompt(understanding, config)
        
        user_prompt = f"Paraphrase the following text:\n\n{text}"
        
        logger.info(
            "intelligent_prompt_created",
            mode=mode,
            tone=tone,
            length=length,
            text_length=len(text),
            system_prompt_length=len(system_prompt),
            domain=understanding.domain.value,
        )
        
        return system_prompt, user_prompt


intelligent_prompt = IntelligentParaphrasePrompt()
