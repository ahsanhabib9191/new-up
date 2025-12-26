"""Content Understanding Engine using LangExtract for deep text analysis.

This module extracts entities, relationships, emotions, and emphasis from text
with character-level positions for source grounding. It enables intelligent
paraphrasing that preserves meaning, relationships, and domain-specific terms.
"""
import asyncio
from dataclasses import dataclass, field
from typing import Any, Optional
from enum import Enum

from utils.logger import get_logger

logger = get_logger(__name__)


class DomainType(str, Enum):
    """Domain types for specialized extraction."""
    GENERAL = "general"
    MEDICAL = "medical"
    LEGAL = "legal"
    ENGINEERING = "engineering"
    ACADEMIC = "academic"
    BUSINESS = "business"


@dataclass
class CharPosition:
    """Character position in source text for highlighting."""
    start: int
    end: int
    
    def __post_init__(self):
        if self.start < 0:
            self.start = 0
        if self.end < self.start:
            self.end = self.start


@dataclass
class ExtractedEntity:
    """An entity extracted from text with position and attributes."""
    text: str
    entity_type: str
    role: Optional[str] = None
    position: Optional[CharPosition] = None
    attributes: dict = field(default_factory=dict)
    preserve: bool = False
    
    def to_dict(self) -> dict:
        return {
            "text": self.text,
            "type": self.entity_type,
            "role": self.role,
            "position": {"start": self.position.start, "end": self.position.end} if self.position else None,
            "attributes": self.attributes,
            "preserve": self.preserve,
        }


@dataclass
class ExtractedRelationship:
    """A relationship between entities."""
    text: str
    source: str
    target: str
    relationship_type: str
    position: Optional[CharPosition] = None
    
    def to_dict(self) -> dict:
        return {
            "text": self.text,
            "source": self.source,
            "target": self.target,
            "type": self.relationship_type,
            "position": {"start": self.position.start, "end": self.position.end} if self.position else None,
        }


@dataclass
class ExtractedEmotion:
    """Emotion or sentiment extracted from text."""
    trigger_text: str
    sentiment: str
    intensity: str
    subject: Optional[str] = None
    position: Optional[CharPosition] = None
    
    def to_dict(self) -> dict:
        return {
            "trigger": self.trigger_text,
            "sentiment": self.sentiment,
            "intensity": self.intensity,
            "subject": self.subject,
            "position": {"start": self.position.start, "end": self.position.end} if self.position else None,
        }


@dataclass 
class ExtractedEmphasis:
    """Emphasis point in text that should be preserved."""
    text: str
    emphasis_type: str
    position: Optional[CharPosition] = None
    
    def to_dict(self) -> dict:
        return {
            "text": self.text,
            "type": self.emphasis_type,
            "position": {"start": self.position.start, "end": self.position.end} if self.position else None,
        }


@dataclass
class ContentUnderstanding:
    """Complete understanding of text content."""
    original_text: str
    entities: list[ExtractedEntity] = field(default_factory=list)
    relationships: list[ExtractedRelationship] = field(default_factory=list)
    emotions: list[ExtractedEmotion] = field(default_factory=list)
    emphasis_points: list[ExtractedEmphasis] = field(default_factory=list)
    domain: DomainType = DomainType.GENERAL
    preserve_terms: list[str] = field(default_factory=list)
    alignment_quality: float = 0.0
    
    def to_dict(self) -> dict:
        return {
            "original_text": self.original_text,
            "entities": [e.to_dict() for e in self.entities],
            "relationships": [r.to_dict() for r in self.relationships],
            "emotions": [e.to_dict() for e in self.emotions],
            "emphasis_points": [e.to_dict() for e in self.emphasis_points],
            "domain": self.domain.value,
            "preserve_terms": self.preserve_terms,
            "alignment_quality": self.alignment_quality,
            "total_extractions": len(self.entities) + len(self.relationships) + len(self.emotions),
        }
    
    def get_terms_to_preserve(self) -> list[str]:
        """Get all terms that should be preserved during paraphrasing."""
        terms = list(self.preserve_terms)
        for entity in self.entities:
            if entity.preserve and entity.text not in terms:
                terms.append(entity.text)
        return terms


DOMAIN_INDICATORS = {
    DomainType.MEDICAL: [
        "diagnosis", "treatment", "patient", "symptoms", "medication", "dosage",
        "mg", "ml", "prognosis", "chronic", "acute", "syndrome", "disease",
        "infarction", "artery", "vein", "cardiac", "hepatic", "renal",
        "bilateral", "unilateral", "malignant", "benign", "metastasis",
    ],
    DomainType.LEGAL: [
        "plaintiff", "defendant", "jurisdiction", "statute", "liability",
        "damages", "breach", "contract", "tort", "precedent", "ruling",
        "pursuant to", "hereby", "whereas", "notwithstanding", "hereinafter",
        "indemnify", "arbitration", "litigation", "injunction", "subpoena",
    ],
    DomainType.ENGINEERING: [
        "specification", "tolerance", "coefficient", "algorithm", "protocol",
        "bandwidth", "latency", "throughput", "iteration", "optimization",
        "API", "SDK", "framework", "architecture", "implementation",
        "microservice", "database", "query", "cache", "throughput",
    ],
    DomainType.ACADEMIC: [
        "hypothesis", "methodology", "analysis", "correlation", "significance",
        "regression", "variable", "coefficient", "sampling", "population",
        "citation", "peer-reviewed", "longitudinal", "cross-sectional",
        "qualitative", "quantitative", "empirical", "theoretical", "paradigm",
    ],
    DomainType.BUSINESS: [
        "ROI", "KPI", "stakeholder", "revenue", "margin", "quarterly",
        "fiscal", "acquisition", "merger", "synergy", "leverage",
        "strategic", "initiative", "benchmark", "deliverable", "scalable",
    ],
}


DOMAIN_EXTRACTION_EXAMPLES = {
    DomainType.GENERAL: {
        "prompt": """Extract the complete structure of this text:
1. Main entities (people, places, things, concepts)
2. Relationships between entities (who does what to whom)
3. Emotional tone and sentiment
4. Key emphasis areas

CRITICAL: Preserve exact text and character positions. Do not paraphrase.""",
        "examples": [
            {
                "text": "Alice works at Google in Mountain View. She loves her job deeply.",
                "extractions": [
                    {"class": "entity", "text": "Alice", "attrs": {"type": "person", "role": "subject"}},
                    {"class": "entity", "text": "Google", "attrs": {"type": "organization", "role": "object"}},
                    {"class": "entity", "text": "Mountain View", "attrs": {"type": "location", "role": "location"}},
                    {"class": "relationship", "text": "works at", "attrs": {"source": "Alice", "target": "Google", "type": "employment"}},
                    {"class": "relationship", "text": "in", "attrs": {"source": "Google", "target": "Mountain View", "type": "location"}},
                    {"class": "emotion", "text": "loves", "attrs": {"sentiment": "positive", "intensity": "high", "subject": "Alice"}},
                    {"class": "emphasis", "text": "deeply", "attrs": {"type": "intensity_marker"}},
                ]
            }
        ]
    },
    DomainType.MEDICAL: {
        "prompt": """Extract medical entities, relationships, and clinical information:
1. Medical terms (diagnoses, procedures, medications, anatomy)
2. Clinical relationships (patient-condition, treatment-outcome)
3. Severity and urgency indicators
4. Dosages and measurements (MUST preserve exactly)

CRITICAL: Medical terminology MUST be preserved exactly. Do not simplify or paraphrase medical terms.""",
        "examples": [
            {
                "text": "The patient presented with acute myocardial infarction. Started on aspirin 325mg daily and metoprolol 50mg BID.",
                "extractions": [
                    {"class": "entity", "text": "patient", "attrs": {"type": "patient", "role": "subject", "preserve": True}},
                    {"class": "entity", "text": "acute myocardial infarction", "attrs": {"type": "diagnosis", "role": "condition", "preserve": True}},
                    {"class": "entity", "text": "aspirin 325mg", "attrs": {"type": "medication", "role": "treatment", "preserve": True}},
                    {"class": "entity", "text": "metoprolol 50mg", "attrs": {"type": "medication", "role": "treatment", "preserve": True}},
                    {"class": "relationship", "text": "presented with", "attrs": {"source": "patient", "target": "acute myocardial infarction", "type": "diagnosis"}},
                    {"class": "relationship", "text": "Started on", "attrs": {"source": "patient", "target": "aspirin", "type": "treatment"}},
                    {"class": "emphasis", "text": "acute", "attrs": {"type": "severity", "level": "high"}},
                    {"class": "emphasis", "text": "daily", "attrs": {"type": "frequency", "preserve": True}},
                    {"class": "emphasis", "text": "BID", "attrs": {"type": "frequency", "preserve": True}},
                ]
            }
        ]
    },
    DomainType.LEGAL: {
        "prompt": """Extract legal entities, relationships, and procedural information:
1. Legal parties (plaintiff, defendant, court, counsel)
2. Legal concepts (statutes, precedents, claims, defenses)
3. Procedural relationships (filed by, ruled on, pursuant to)
4. Legal citations and references (MUST preserve exactly)

CRITICAL: Legal terminology and citations MUST be preserved exactly.""",
        "examples": [
            {
                "text": "Pursuant to Section 230 of the Communications Decency Act, the defendant moves for summary judgment.",
                "extractions": [
                    {"class": "entity", "text": "Section 230 of the Communications Decency Act", "attrs": {"type": "statute", "role": "legal_basis", "preserve": True}},
                    {"class": "entity", "text": "defendant", "attrs": {"type": "party", "role": "moving_party"}},
                    {"class": "entity", "text": "summary judgment", "attrs": {"type": "motion", "role": "relief_sought", "preserve": True}},
                    {"class": "relationship", "text": "Pursuant to", "attrs": {"source": "motion", "target": "Section 230", "type": "legal_basis"}},
                    {"class": "relationship", "text": "moves for", "attrs": {"source": "defendant", "target": "summary judgment", "type": "procedural_action"}},
                    {"class": "emphasis", "text": "Pursuant to", "attrs": {"type": "legal_connector", "preserve": True}},
                ]
            }
        ]
    },
    DomainType.ENGINEERING: {
        "prompt": """Extract technical entities, relationships, and specifications:
1. Technical terms (APIs, protocols, algorithms, components)
2. Technical specifications (versions, measurements, parameters)
3. System relationships (depends on, integrates with, extends)
4. Performance metrics and thresholds

CRITICAL: Technical specifications, version numbers, and API names MUST be preserved exactly.""",
        "examples": [
            {
                "text": "The REST API endpoint requires OAuth 2.0 authentication with a 5-second timeout and 99.9% SLA.",
                "extractions": [
                    {"class": "entity", "text": "REST API endpoint", "attrs": {"type": "component", "role": "subject", "preserve": True}},
                    {"class": "entity", "text": "OAuth 2.0", "attrs": {"type": "protocol", "role": "requirement", "preserve": True}},
                    {"class": "entity", "text": "5-second timeout", "attrs": {"type": "specification", "role": "constraint", "preserve": True}},
                    {"class": "entity", "text": "99.9% SLA", "attrs": {"type": "metric", "role": "requirement", "preserve": True}},
                    {"class": "relationship", "text": "requires", "attrs": {"source": "REST API endpoint", "target": "OAuth 2.0", "type": "dependency"}},
                    {"class": "emphasis", "text": "authentication", "attrs": {"type": "security_requirement"}},
                ]
            }
        ]
    },
    DomainType.ACADEMIC: {
        "prompt": """Extract academic entities, relationships, and research elements:
1. Research concepts (hypotheses, variables, methodologies)
2. Statistical elements (p-values, correlations, sample sizes)
3. Citation relationships (according to, as demonstrated by)
4. Academic qualifiers (suggests, indicates, may)

CRITICAL: Statistical values, citations, and methodological terms MUST be preserved exactly.""",
        "examples": [
            {
                "text": "The results showed a significant correlation (r=0.85, p<0.001) between exercise frequency and cognitive performance.",
                "extractions": [
                    {"class": "entity", "text": "r=0.85", "attrs": {"type": "statistic", "role": "correlation_coefficient", "preserve": True}},
                    {"class": "entity", "text": "p<0.001", "attrs": {"type": "statistic", "role": "significance", "preserve": True}},
                    {"class": "entity", "text": "exercise frequency", "attrs": {"type": "variable", "role": "independent"}},
                    {"class": "entity", "text": "cognitive performance", "attrs": {"type": "variable", "role": "dependent"}},
                    {"class": "relationship", "text": "correlation", "attrs": {"source": "exercise frequency", "target": "cognitive performance", "type": "statistical_relationship"}},
                    {"class": "emotion", "text": "significant", "attrs": {"sentiment": "positive", "intensity": "high", "subject": "results"}},
                ]
            }
        ]
    },
}


class ContentUnderstandingEngine:
    """Engine for deep content understanding using LangExtract."""
    
    def __init__(self):
        self._langextract_available = False
        self._check_langextract()
    
    def _check_langextract(self):
        """Check if LangExtract is available."""
        try:
            import langextract
            self._langextract_available = True
            logger.info("langextract_available", version=getattr(langextract, "__version__", "unknown"))
        except ImportError:
            logger.warning("langextract_not_available", 
                          message="Falling back to LLM-based extraction")
            self._langextract_available = False
    
    def detect_domain(self, text: str) -> DomainType:
        """Detect the domain of the text based on indicator words."""
        text_lower = text.lower()
        domain_scores = {}
        
        for domain, indicators in DOMAIN_INDICATORS.items():
            score = sum(1 for indicator in indicators if indicator.lower() in text_lower)
            domain_scores[domain] = score
        
        if not domain_scores or max(domain_scores.values()) < 2:
            return DomainType.GENERAL
        
        best_domain = max(domain_scores, key=lambda d: domain_scores[d])
        logger.debug("domain_detected", 
                    domain=best_domain.value, 
                    score=domain_scores[best_domain],
                    text_length=len(text))
        return best_domain
    
    async def extract_understanding(
        self,
        text: str,
        domain: Optional[DomainType] = None,
        user_preserve_terms: Optional[list[str]] = None,
    ) -> ContentUnderstanding:
        """
        Extract deep understanding of text content.
        
        Args:
            text: The text to analyze
            domain: Optional domain override (auto-detected if not provided)
            user_preserve_terms: Additional terms user wants preserved
            
        Returns:
            ContentUnderstanding with entities, relationships, emotions, etc.
        """
        if domain is None:
            domain = self.detect_domain(text)
        
        if self._langextract_available:
            return await self._extract_with_langextract(text, domain, user_preserve_terms or [])
        else:
            return await self._extract_with_llm(text, domain, user_preserve_terms or [])
    
    async def _extract_with_langextract(
        self,
        text: str,
        domain: DomainType,
        user_preserve_terms: list[str],
    ) -> ContentUnderstanding:
        """Extract using LangExtract library for precise source grounding."""
        import langextract as lx
        
        domain_config = DOMAIN_EXTRACTION_EXAMPLES.get(domain, DOMAIN_EXTRACTION_EXAMPLES[DomainType.GENERAL])
        
        examples = []
        for ex in domain_config["examples"]:
            extractions = []
            for ext in ex["extractions"]:
                extractions.append(
                    lx.data.Extraction(
                        extraction_class=ext["class"],
                        extraction_text=ext["text"],
                        attributes=ext.get("attrs", {}),
                    )
                )
            examples.append(
                lx.data.ExampleData(
                    text=ex["text"],
                    extractions=extractions,
                )
            )
        
        try:
            result = await asyncio.get_event_loop().run_in_executor(
                None,
                lambda: lx.extract(
                    text_or_documents=text,
                    prompt_description=domain_config["prompt"],
                    examples=examples,
                    model_id="gemini-2.5-flash",
                    extraction_passes=1,
                    max_workers=4,
                )
            )
            
            return self._process_langextract_result(text, result, domain, user_preserve_terms)
            
        except Exception as e:
            logger.error("langextract_extraction_failed", error=str(e))
            return await self._extract_with_llm(text, domain, user_preserve_terms)
    
    def _process_langextract_result(
        self,
        original_text: str,
        result,
        domain: DomainType,
        user_preserve_terms: list[str],
    ) -> ContentUnderstanding:
        """Process LangExtract result into ContentUnderstanding."""
        entities = []
        relationships = []
        emotions = []
        emphasis_points = []
        
        exact_matches = 0
        total = len(result.extractions) if result.extractions else 0
        
        for extraction in result.extractions:
            position = None
            if hasattr(extraction, 'char_interval') and extraction.char_interval:
                position = CharPosition(
                    start=extraction.char_interval.start_pos if hasattr(extraction.char_interval, 'start_pos') else extraction.char_interval[0],
                    end=extraction.char_interval.end_pos if hasattr(extraction.char_interval, 'end_pos') else extraction.char_interval[1],
                )
            
            if hasattr(extraction, 'alignment_status'):
                if extraction.alignment_status.name == "MATCH_EXACT":
                    exact_matches += 1
            
            attrs = extraction.attributes if hasattr(extraction, 'attributes') else {}
            should_preserve = attrs.get("preserve", False)
            
            if domain in [DomainType.MEDICAL, DomainType.LEGAL, DomainType.ENGINEERING]:
                if extraction.extraction_class == "entity":
                    entity_type = attrs.get("type", "")
                    if entity_type in ["diagnosis", "medication", "statute", "protocol", "specification", "statistic"]:
                        should_preserve = True
            
            if extraction.extraction_class == "entity":
                entities.append(ExtractedEntity(
                    text=extraction.extraction_text,
                    entity_type=attrs.get("type", "unknown"),
                    role=attrs.get("role"),
                    position=position,
                    attributes=attrs,
                    preserve=should_preserve,
                ))
            
            elif extraction.extraction_class == "relationship":
                relationships.append(ExtractedRelationship(
                    text=extraction.extraction_text,
                    source=attrs.get("source", ""),
                    target=attrs.get("target", ""),
                    relationship_type=attrs.get("type", "unknown"),
                    position=position,
                ))
            
            elif extraction.extraction_class == "emotion":
                emotions.append(ExtractedEmotion(
                    trigger_text=extraction.extraction_text,
                    sentiment=attrs.get("sentiment", "neutral"),
                    intensity=attrs.get("intensity", "medium"),
                    subject=attrs.get("subject"),
                    position=position,
                ))
            
            elif extraction.extraction_class == "emphasis":
                emphasis_points.append(ExtractedEmphasis(
                    text=extraction.extraction_text,
                    emphasis_type=attrs.get("type", "general"),
                    position=position,
                ))
        
        alignment_quality = exact_matches / total if total > 0 else 0.0
        
        preserve_terms = list(user_preserve_terms)
        for entity in entities:
            if entity.preserve and entity.text not in preserve_terms:
                preserve_terms.append(entity.text)
        
        understanding = ContentUnderstanding(
            original_text=original_text,
            entities=entities,
            relationships=relationships,
            emotions=emotions,
            emphasis_points=emphasis_points,
            domain=domain,
            preserve_terms=preserve_terms,
            alignment_quality=alignment_quality,
        )
        
        logger.info(
            "content_understanding_extracted",
            domain=domain.value,
            entities=len(entities),
            relationships=len(relationships),
            emotions=len(emotions),
            emphasis=len(emphasis_points),
            preserve_terms=len(preserve_terms),
            alignment_quality=alignment_quality,
        )
        
        return understanding
    
    async def _extract_with_llm(
        self,
        text: str,
        domain: DomainType,
        user_preserve_terms: list[str],
    ) -> ContentUnderstanding:
        """Fallback extraction using direct LLM call when LangExtract unavailable."""
        from mcp.providers.chain import llm_chain
        import json
        
        domain_config = DOMAIN_EXTRACTION_EXAMPLES.get(domain, DOMAIN_EXTRACTION_EXAMPLES[DomainType.GENERAL])
        
        system_prompt = f"""You are an expert at extracting structured information from text.
{domain_config["prompt"]}

Return a JSON object with this structure:
{{
    "entities": [
        {{"text": "exact text", "type": "entity_type", "role": "role", "preserve": true/false}}
    ],
    "relationships": [
        {{"text": "relationship verb", "source": "entity1", "target": "entity2", "type": "relationship_type"}}
    ],
    "emotions": [
        {{"trigger": "emotion word", "sentiment": "positive/negative/neutral", "intensity": "high/medium/low", "subject": "who feels it"}}
    ],
    "emphasis": [
        {{"text": "emphasis word/phrase", "type": "emphasis_type"}}
    ]
}}

ONLY output the JSON, no other text."""

        try:
            response = await llm_chain.generate(
                prompt=f"Extract from this text:\n\n{text}",
                system_prompt=system_prompt,
                temperature=0.3,
                max_tokens=2000,
            )
            
            content = response.content.strip()
            if content.startswith("```"):
                content = content.split("```")[1]
                if content.startswith("json"):
                    content = content[4:]
                content = content.strip()
            
            data = json.loads(content)
            
            entities = [
                ExtractedEntity(
                    text=e.get("text", ""),
                    entity_type=e.get("type", "unknown"),
                    role=e.get("role"),
                    preserve=e.get("preserve", False),
                    attributes=e,
                )
                for e in data.get("entities", [])
            ]
            
            relationships = [
                ExtractedRelationship(
                    text=r.get("text", ""),
                    source=r.get("source", ""),
                    target=r.get("target", ""),
                    relationship_type=r.get("type", "unknown"),
                )
                for r in data.get("relationships", [])
            ]
            
            emotions = [
                ExtractedEmotion(
                    trigger_text=e.get("trigger", ""),
                    sentiment=e.get("sentiment", "neutral"),
                    intensity=e.get("intensity", "medium"),
                    subject=e.get("subject"),
                )
                for e in data.get("emotions", [])
            ]
            
            emphasis_points = [
                ExtractedEmphasis(
                    text=e.get("text", ""),
                    emphasis_type=e.get("type", "general"),
                )
                for e in data.get("emphasis", [])
            ]
            
            preserve_terms = list(user_preserve_terms)
            for entity in entities:
                if entity.preserve and entity.text not in preserve_terms:
                    preserve_terms.append(entity.text)
            
            return ContentUnderstanding(
                original_text=text,
                entities=entities,
                relationships=relationships,
                emotions=emotions,
                emphasis_points=emphasis_points,
                domain=domain,
                preserve_terms=preserve_terms,
                alignment_quality=0.7,
            )
            
        except Exception as e:
            logger.error("llm_extraction_failed", error=str(e))
            return ContentUnderstanding(
                original_text=text,
                domain=domain,
                preserve_terms=user_preserve_terms,
            )


content_understanding_engine = ContentUnderstandingEngine()
