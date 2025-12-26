"""Pydantic models for paraphrase API."""
from typing import List, Optional, Dict, Any
from enum import Enum
from pydantic import BaseModel, Field


class ParaphraseMode(str, Enum):
    """Paraphrase mode options."""
    STANDARD = "standard"
    FLUENT = "fluent"
    FORMAL = "formal"
    SIMPLE = "simple"
    CREATIVE = "creative"
    ACADEMIC = "academic"
    HUMANIZE = "humanize"


class ToneOption(str, Enum):
    """Tone adjustment options."""
    POSITIVE = "positive"
    NEUTRAL = "neutral"
    CRITICAL = "critical"


class LengthOption(str, Enum):
    """Length adjustment options."""
    CONCISE = "concise"
    BALANCED = "balanced"
    EXPANDED = "expanded"


class ParaphraseRequest(BaseModel):
    """Request model for paraphrase endpoint."""
    text: str = Field(..., min_length=1, max_length=50000)
    mode: ParaphraseMode = ParaphraseMode.STANDARD
    tone: Optional[ToneOption] = None
    length: LengthOption = LengthOption.BALANCED
    language: str = Field(default="en", pattern=r"^[a-z]{2}(-[A-Z]{2})?$")
    preserve_terms: List[str] = Field(default_factory=list)
    preserve_formatting: bool = True
    enable_deep_understanding: bool = True
    session_id: Optional[str] = None
    user_id: Optional[str] = None
    socket_id: Optional[str] = Field(default=None, description="Socket.IO session ID for streaming")
    event_id: Optional[str] = Field(default=None, description="Event ID for tracking streamed responses")
    

class ParaphraseSegment(BaseModel):
    """A segment of paraphrased text."""
    original: str
    paraphrased: str
    alternatives: List[str] = Field(default_factory=list)
    confidence: float = Field(ge=0.0, le=1.0)


class HighlightPosition(BaseModel):
    """Position for frontend highlighting."""
    start: int
    end: int
    text: str
    highlight_type: str
    preserve: bool = False


class ExtractedContent(BaseModel):
    """Extracted content understanding for frontend display."""
    entities: List[Dict[str, Any]] = Field(default_factory=list)
    relationships: List[Dict[str, Any]] = Field(default_factory=list)
    preserve_terms: List[str] = Field(default_factory=list)
    domain: str = "general"
    highlight_positions: List[HighlightPosition] = Field(default_factory=list)


class ValidationInfo(BaseModel):
    """Validation results for the paraphrase."""
    is_valid: bool = True
    quality_score: float = 1.0
    terms_preserved: int = 0
    terms_expected: int = 0
    relationships_preserved: int = 0
    relationships_expected: int = 0
    issues: List[Dict[str, str]] = Field(default_factory=list)


class ParaphraseResponse(BaseModel):
    """Response model for paraphrase endpoint."""
    original_text: str
    paraphrased_text: str
    segments: List[ParaphraseSegment] = Field(default_factory=list)
    mode: ParaphraseMode
    tone: Optional[ToneOption] = None
    length: LengthOption = LengthOption.BALANCED
    language: str
    cached: bool = False
    latency_ms: float
    provider: str = ""
    model: str = ""
    extracted: Optional[ExtractedContent] = None
    validation: Optional[ValidationInfo] = None
    auto_frozen_terms: List[str] = Field(default_factory=list)


class SynonymRequest(BaseModel):
    """Request for synonym lookup."""
    word: str = Field(..., min_length=1, max_length=100)
    context: Optional[str] = None
    language: str = Field(default="en")
    mode: ParaphraseMode = ParaphraseMode.STANDARD


class SynonymResponse(BaseModel):
    """Response for synonym lookup."""
    word: str
    synonyms: List[str]
    context_relevant: List[str] = Field(default_factory=list)
    cached: bool = False


class HealthResponse(BaseModel):
    """Health check response."""
    status: str
    version: str
    components: Dict[str, Any]
