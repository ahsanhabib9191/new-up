"""Auto-freeze term detection using LangExtract.

Automatically detects domain-specific terms that should not be paraphrased.
"""
import asyncio
from dataclasses import dataclass, field
from typing import Optional
import os
import re

from utils.logger import get_logger

logger = get_logger(__name__)


@dataclass
class AutoFrozenTerm:
    """A term that should be preserved during paraphrasing."""
    term: str
    term_class: str
    term_type: Optional[str] = None
    char_position: Optional[int] = None
    
    def to_dict(self) -> dict:
        return {
            "term": self.term,
            "class": self.term_class,
            "type": self.term_type,
            "position": self.char_position,
        }


@dataclass
class AutoFreezeResult:
    """Result of auto-freeze term detection."""
    auto_frozen_terms: list[AutoFrozenTerm] = field(default_factory=list)
    domain: Optional[str] = None
    
    def get_terms(self) -> list[str]:
        """Get list of term strings."""
        return [t.term for t in self.auto_frozen_terms]
    
    def to_dict(self) -> dict:
        return {
            "auto_frozen_terms": [t.to_dict() for t in self.auto_frozen_terms],
            "count": len(self.auto_frozen_terms),
            "domain": self.domain,
        }


DOMAIN_PATTERNS = {
    "medical": {
        "patterns": [
            r"\b\d+\s*(?:mg|ml|mcg|g|kg|iu)\b",  # Dosages
            r"\b(?:BID|TID|QID|PRN|QD|HS|AC|PC)\b",  # Medical abbreviations
            r"\b(?:COVID-19|SARS-CoV-2|HIV|AIDS|MRI|CT|ECG|EKG)\b",
            r"\b(?:Metformin|Lisinopril|Aspirin|Ibuprofen|Amoxicillin)\b",
        ],
        "preserve_classes": ["medication", "dosage", "disease", "symptom", "procedure"],
    },
    "legal": {
        "patterns": [
            r"\bSection\s+\d+(?:\([a-z]\))*\b",
            r"\bRule\s+\d+(?:\([a-z]\))*\b",
            r"\b(?:U\.S\.C\.|C\.F\.R\.|Fed\.\s*R\.)\s*\d+",
            r"\bPursuant to\b",
            r"\b(?:plaintiff|defendant|appellant|appellee)\b",
        ],
        "preserve_classes": ["statute", "regulation", "citation", "party", "motion"],
    },
    "financial": {
        "patterns": [
            r"\$\d+(?:,\d{3})*(?:\.\d{2})?\s*(?:billion|million|thousand)?",
            r"\b\d+(?:\.\d+)?%\b",
            r"\bQ[1-4]\s*\d{4}\b",
            r"\b(?:NYSE|NASDAQ|S&P|DOW)\b",
            r"\b(?:CEO|CFO|CTO|COO)\b",
        ],
        "preserve_classes": ["currency", "percentage", "period", "ticker", "title"],
    },
    "engineering": {
        "patterns": [
            r"\bv?\d+\.\d+(?:\.\d+)?\b",  # Version numbers
            r"\b(?:API|SDK|REST|GraphQL|OAuth)\s*\d*(?:\.\d+)?\b",
            r"\b\d+\s*(?:ms|sec|s|min|MB|GB|TB|Mbps|Gbps)\b",
            r"\b(?:HTTP|HTTPS|TCP|UDP|IP)\b",
        ],
        "preserve_classes": ["version", "protocol", "metric", "technology"],
    },
    "academic": {
        "patterns": [
            r"\bp\s*[<>=]\s*0?\.\d+\b",
            r"\br\s*=\s*0?\.\d+\b",
            r"\bn\s*=\s*\d+\b",
            r"\b(?:et al\.|ibid\.|op\. cit\.)\b",
        ],
        "preserve_classes": ["statistic", "citation", "variable", "methodology"],
    },
}


class AutoFreezeExtractor:
    """Extracts terms that should be automatically frozen during paraphrasing."""
    
    def __init__(self):
        self._langextract_available = False
        self._check_langextract()
    
    def _check_langextract(self):
        """Check if LangExtract is available."""
        try:
            import langextract
            self._langextract_available = bool(os.getenv("LANGEXTRACT_API_KEY"))
            logger.info("auto_freeze_init", langextract_available=self._langextract_available)
        except ImportError:
            logger.warning("langextract_not_available_for_auto_freeze")
    
    def _detect_domain(self, text: str) -> Optional[str]:
        """Detect text domain based on pattern matches."""
        text_lower = text.lower()
        domain_scores = {}
        
        for domain, config in DOMAIN_PATTERNS.items():
            score = sum(1 for pattern in config["patterns"] 
                       if re.search(pattern, text, re.IGNORECASE))
            if score > 0:
                domain_scores[domain] = score
        
        if domain_scores:
            return max(domain_scores, key=domain_scores.get)
        return None
    
    def _extract_with_patterns(self, text: str, domain: Optional[str] = None) -> list[AutoFrozenTerm]:
        """Extract terms using regex patterns."""
        terms = []
        seen = set()
        
        domains_to_check = [domain] if domain else list(DOMAIN_PATTERNS.keys())
        
        for dom in domains_to_check:
            if dom not in DOMAIN_PATTERNS:
                continue
            
            config = DOMAIN_PATTERNS[dom]
            for pattern in config["patterns"]:
                for match in re.finditer(pattern, text, re.IGNORECASE):
                    term_text = match.group()
                    if term_text.lower() not in seen:
                        seen.add(term_text.lower())
                        terms.append(AutoFrozenTerm(
                            term=term_text,
                            term_class="pattern_match",
                            term_type=dom,
                            char_position=match.start(),
                        ))
        
        proper_noun_pattern = r"\b[A-Z][a-z]+(?:\s+[A-Z][a-z]+)*\b"
        for match in re.finditer(proper_noun_pattern, text):
            term_text = match.group()
            if len(term_text) >= 2 and term_text.lower() not in seen:
                words = term_text.split()
                if any(word.lower() not in ["the", "a", "an", "and", "or", "but", "in", "on", "at", "to", "for", "of", "with", "by"] for word in words):
                    seen.add(term_text.lower())
                    terms.append(AutoFrozenTerm(
                        term=term_text,
                        term_class="proper_noun",
                        term_type="entity",
                        char_position=match.start(),
                    ))
        
        return terms[:20]
    
    async def detect_auto_freeze_terms(
        self,
        text: str,
        detected_domain: Optional[str] = None,
    ) -> AutoFreezeResult:
        """
        Detect terms that should be automatically frozen.
        Uses LangExtract when available, falls back to pattern matching.
        """
        domain = detected_domain or self._detect_domain(text)
        
        if self._langextract_available:
            return await self._extract_with_langextract(text, domain)
        
        terms = self._extract_with_patterns(text, domain)
        
        return AutoFreezeResult(
            auto_frozen_terms=terms,
            domain=domain,
        )
    
    async def _extract_with_langextract(
        self,
        text: str,
        domain: Optional[str] = None,
    ) -> AutoFreezeResult:
        """Use LangExtract for intelligent term detection."""
        import langextract as lx
        
        prompt = """
        Extract critical entities that should NOT be paraphrased or modified.
        These include:
        - Specific names (people, organizations, products)
        - Numbers with units (dosages, measurements, percentages)
        - Technical terms and abbreviations
        - Legal citations and references
        - Version numbers and specifications
        
        Mark each extraction with preserve=true.
        """
        
        examples = [
            lx.data.ExampleData(
                text="The patient was prescribed Lisinopril 10mg daily for hypertension.",
                extractions=[
                    lx.data.Extraction(
                        extraction_class="medication",
                        extraction_text="Lisinopril",
                        attributes={"preserve": True, "type": "drug_name"}
                    ),
                    lx.data.Extraction(
                        extraction_class="dosage",
                        extraction_text="10mg",
                        attributes={"preserve": True, "type": "quantity"}
                    ),
                ]
            ),
            lx.data.ExampleData(
                text="Apple Inc. reported $89.5 billion in Q4 2024 revenue.",
                extractions=[
                    lx.data.Extraction(
                        extraction_class="organization",
                        extraction_text="Apple Inc.",
                        attributes={"preserve": True, "type": "company"}
                    ),
                    lx.data.Extraction(
                        extraction_class="currency",
                        extraction_text="$89.5 billion",
                        attributes={"preserve": True, "type": "amount"}
                    ),
                    lx.data.Extraction(
                        extraction_class="period",
                        extraction_text="Q4 2024",
                        attributes={"preserve": True, "type": "time"}
                    ),
                ]
            ),
        ]
        
        try:
            loop = asyncio.get_event_loop()
            result = await loop.run_in_executor(
                None,
                lambda: lx.extract(
                    text_or_documents=text,
                    prompt_description=prompt,
                    examples=examples,
                    model_id="gemini-2.5-flash",
                    extraction_passes=1,
                )
            )
            
            terms = []
            seen = set()
            
            for extraction in result.extractions:
                attrs = extraction.attributes or {}
                if attrs.get("preserve", False):
                    term_text = extraction.extraction_text
                    if term_text.lower() not in seen:
                        seen.add(term_text.lower())
                        
                        char_pos = None
                        if hasattr(extraction, 'char_interval') and extraction.char_interval:
                            char_pos = (extraction.char_interval.start_pos 
                                       if hasattr(extraction.char_interval, 'start_pos') 
                                       else extraction.char_interval[0])
                        
                        terms.append(AutoFrozenTerm(
                            term=term_text,
                            term_class=extraction.extraction_class,
                            term_type=attrs.get("type"),
                            char_position=char_pos,
                        ))
            
            pattern_terms = self._extract_with_patterns(text, domain)
            for pt in pattern_terms:
                if pt.term.lower() not in seen:
                    terms.append(pt)
                    seen.add(pt.term.lower())
            
            logger.info(
                "auto_freeze_extracted",
                langextract_terms=len([t for t in terms if t.term_class != "pattern_match"]),
                pattern_terms=len([t for t in terms if t.term_class == "pattern_match"]),
                domain=domain,
            )
            
            return AutoFreezeResult(
                auto_frozen_terms=terms[:20],
                domain=domain,
            )
            
        except Exception as e:
            logger.error("langextract_auto_freeze_error", error=str(e))
            terms = self._extract_with_patterns(text, domain)
            return AutoFreezeResult(auto_frozen_terms=terms, domain=domain)


auto_freeze_extractor = AutoFreezeExtractor()
