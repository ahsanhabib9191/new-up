"""Intelligent Prompt Builder V2 - Simplified, prioritized contract.

Design principles:
- Prioritize 3-4 core dimensions: meaning, style/mode, length, term preservation
- Single consolidated rules block (not scattered sections)
- Hard limits: 5 preserve terms, 3 relationships, 3 emphasis, 3 emotions
"""
from dataclasses import dataclass, field
from typing import Optional, List
from enum import Enum

from core.content_understanding import ContentUnderstanding
from utils.logger import get_logger


logger = get_logger(__name__)


class ModeV2(str, Enum):
    STANDARD = "standard"
    FLUENCY = "fluency"
    FLUENT = "fluent"
    HUMANIZE = "humanize"
    FORMAL = "formal"
    ACADEMIC = "academic"
    SIMPLE = "simple"
    CREATIVE = "creative"


class ToneV2(str, Enum):
    NEUTRAL = "neutral"
    PROFESSIONAL = "professional"
    CONVERSATIONAL = "conversational"
    ACADEMIC = "academic"


class LengthTargetV2(str, Enum):
    SHORTER = "shorter"
    SIMILAR = "similar"
    LONGER = "longer"


MODE_LABELS = {
    ModeV2.STANDARD: "natural and clear",
    ModeV2.FLUENCY: "high fluency, native-like",
    ModeV2.FLUENT: "high fluency, native-like",
    ModeV2.HUMANIZE: "natural human-like, avoiding AI-sounding patterns",
    ModeV2.FORMAL: "formal professional",
    ModeV2.ACADEMIC: "formal academic",
    ModeV2.SIMPLE: "simple and easy to understand",
    ModeV2.CREATIVE: "creative and engaging",
}

TONE_LABELS = {
    ToneV2.NEUTRAL: "neutral and balanced",
    ToneV2.PROFESSIONAL: "professional and polished",
    ToneV2.CONVERSATIONAL: "conversational and approachable",
    ToneV2.ACADEMIC: "scholarly and precise",
}

LENGTH_TARGETS = {
    LengthTargetV2.SHORTER: "20-30% shorter",
    LengthTargetV2.SIMILAR: "roughly the same",
    LengthTargetV2.LONGER: "slightly longer with added clarity",
}


@dataclass
class NormalizedConstraints:
    """Normalized constraint schema with hard caps."""
    mode: ModeV2 = ModeV2.STANDARD
    tone: ToneV2 = ToneV2.NEUTRAL
    target_length: LengthTargetV2 = LengthTargetV2.SIMILAR
    preserve_terms: List[str] = field(default_factory=list)
    relationship_constraints: List[str] = field(default_factory=list)
    emphasis_constraints: List[str] = field(default_factory=list)
    emotion_keywords: List[str] = field(default_factory=list)
    keep_paragraphs: bool = True
    keep_line_breaks: bool = True
    
    MAX_PRESERVE_TERMS = 5
    MAX_RELATIONSHIPS = 3
    MAX_EMPHASIS = 3
    MAX_EMOTIONS = 3
    
    def __post_init__(self):
        self.preserve_terms = self.preserve_terms[:self.MAX_PRESERVE_TERMS]
        self.relationship_constraints = self.relationship_constraints[:self.MAX_RELATIONSHIPS]
        self.emphasis_constraints = self.emphasis_constraints[:self.MAX_EMPHASIS]
        self.emotion_keywords = self.emotion_keywords[:self.MAX_EMOTIONS]


class IntelligentPromptBuilderV2:
    """Simplified prompt builder with hard constraint caps."""
    
    def normalize_constraints(
        self,
        understanding: Optional[ContentUnderstanding],
        mode: str,
        tone: Optional[str],
        length: str,
        preserve_formatting: bool,
    ) -> NormalizedConstraints:
        """Normalize all constraints into capped schema."""
        try:
            mode_enum = ModeV2(mode.lower())
        except ValueError:
            mode_enum = ModeV2.STANDARD
        
        try:
            tone_enum = ToneV2(tone.lower()) if tone else ToneV2.NEUTRAL
        except ValueError:
            tone_enum = ToneV2.NEUTRAL
        
        length_map = {
            "concise": LengthTargetV2.SHORTER,
            "shorter": LengthTargetV2.SHORTER,
            "balanced": LengthTargetV2.SIMILAR,
            "similar": LengthTargetV2.SIMILAR,
            "expanded": LengthTargetV2.LONGER,
            "longer": LengthTargetV2.LONGER,
        }
        length_enum = length_map.get(length.lower(), LengthTargetV2.SIMILAR)
        
        preserve_terms = []
        relationships = []
        emphasis = []
        emotions = []
        
        if understanding:
            preserve_terms = understanding.get_terms_to_preserve()[:5]
            
            for rel in understanding.relationships[:3]:
                relationships.append(f"{rel.source} → {rel.text} → {rel.target}")
            
            for emp in understanding.emphasis_points[:3]:
                emphasis.append(emp.text)
            
            for emo in understanding.emotions[:3]:
                emotions.append(emo.sentiment)
        
        return NormalizedConstraints(
            mode=mode_enum,
            tone=tone_enum,
            target_length=length_enum,
            preserve_terms=preserve_terms,
            relationship_constraints=relationships,
            emphasis_constraints=emphasis,
            emotion_keywords=emotions,
            keep_paragraphs=preserve_formatting,
            keep_line_breaks=preserve_formatting,
        )
    
    def build_prompt(self, constraints: NormalizedConstraints) -> str:
        """Build the simplified system prompt."""
        mode_label = MODE_LABELS.get(constraints.mode, "natural and clear")
        tone_label = TONE_LABELS.get(constraints.tone, "neutral and balanced")
        length_target = LENGTH_TARGETS.get(constraints.target_length, "roughly the same")
        
        prompt_lines = [
            "You are an expert English-language rewriting engine for high-stakes documents.",
            "Your **only** job is to rewrite the user's text according to the instructions below.",
            "",
            "**Global rules (always apply)**",
            "1. Preserve the original meaning exactly; never invent new facts, events, or entities.",
            "2. Do not explain, comment, or add notes.",
            "3. Output **only** the rewritten text, with no headings, labels, or markdown.",
            "4. Keep paragraph and line-break structure unless explicitly asked to change it.",
            "5. Do not change URLs, numbers, dates, or named entities unless clearly wrong.",
            "",
            "**Mode**",
            f"- Rewrite in **{mode_label}** style.",
            "",
            "**Tone & length**",
            f"- Tone: **{tone_label}**.",
            f"- Length: keep overall length **{length_target}** than the original.",
        ]
        
        if constraints.preserve_terms:
            prompt_lines.extend([
                "",
                "**Term preservation (strict)**",
                "These terms must appear exactly as written. Rephrase surrounding text but keep the term unchanged:",
            ])
            for term in constraints.preserve_terms:
                prompt_lines.append(f"- {term}")
        
        has_optional = (
            constraints.relationship_constraints or 
            constraints.emphasis_constraints or 
            constraints.emotion_keywords
        )
        
        if has_optional:
            prompt_lines.extend([
                "",
                "**Optional constraints (apply only if they fit naturally)**",
            ])
            
            if constraints.relationship_constraints:
                rels = "; ".join(constraints.relationship_constraints)
                prompt_lines.append(f"- Relationships to preserve: {rels}")
            
            if constraints.emphasis_constraints:
                emps = ", ".join(constraints.emphasis_constraints)
                prompt_lines.append(f"- Points to emphasize: {emps}")
            
            if constraints.emotion_keywords:
                emos = ", ".join(constraints.emotion_keywords)
                prompt_lines.append(f"- Emotional direction: {emos}")
        
        prompt_lines.extend([
            "",
            "**Formatting**",
            f"- Preserve paragraph breaks: {str(constraints.keep_paragraphs).lower()}.",
            f"- Preserve line breaks inside paragraphs: {str(constraints.keep_line_breaks).lower()}.",
            "",
            "**Output format**",
            "- Return only the final rewritten text.",
            "- Do not include bullet points or numbered lists unless they exist in the original.",
            "- Do not start with phrases like 'Here is' or 'The rewritten text is'.",
        ])
        
        return "\n".join(prompt_lines)
    
    def create(
        self,
        text: str,
        understanding: Optional[ContentUnderstanding],
        mode: str = "standard",
        tone: Optional[str] = None,
        length: str = "balanced",
        preserve_formatting: bool = True,
    ) -> tuple[str, str]:
        """Create complete prompt pair (system, user) for paraphrasing."""
        constraints = self.normalize_constraints(
            understanding=understanding,
            mode=mode,
            tone=tone,
            length=length,
            preserve_formatting=preserve_formatting,
        )
        
        system_prompt = self.build_prompt(constraints)
        user_prompt = text
        
        logger.info(
            "intelligent_prompt_v2_created",
            mode=constraints.mode.value,
            tone=constraints.tone.value,
            length=constraints.target_length.value,
            preserve_terms_count=len(constraints.preserve_terms),
            relationships_count=len(constraints.relationship_constraints),
            text_length=len(text),
            system_prompt_length=len(system_prompt),
        )
        
        return system_prompt, user_prompt


intelligent_prompt_v2 = IntelligentPromptBuilderV2()
