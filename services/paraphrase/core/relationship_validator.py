"""Relationship validation module for semantic relationship preservation.

Validates that subject-verb-object relationships are preserved in paraphrases.
"""
import asyncio
from dataclasses import dataclass, field
from typing import Optional
import re

from utils.logger import get_logger

logger = get_logger(__name__)


@dataclass
class Relationship:
    """A subject-verb-object relationship."""
    subject: str
    verb: str
    obj: str
    full_relation: str
    verb_lemma: Optional[str] = None
    
    def to_dict(self) -> dict:
        return {
            "subject": self.subject,
            "verb": self.verb,
            "object": self.obj,
            "full_relation": self.full_relation,
            "verb_lemma": self.verb_lemma,
        }


@dataclass
class RelationshipValidation:
    """Result of relationship preservation validation."""
    preserved: bool
    preservation_rate: float
    matched: int
    total: int
    threshold: float
    original_relationships: list[dict] = field(default_factory=list)
    paraphrased_relationships: list[dict] = field(default_factory=list)
    similarity_scores: list[list[float]] = field(default_factory=list)
    
    def to_dict(self) -> dict:
        return {
            "preserved": self.preserved,
            "preservation_rate": round(self.preservation_rate, 3),
            "matched": self.matched,
            "total": self.total,
            "threshold": self.threshold,
        }


class RelationshipValidator:
    """Validates relationship preservation in paraphrases."""
    
    def __init__(self):
        self._nlp = None
        self._encoder = None
        self._models_loaded = False
        self._load_lock = asyncio.Lock()
    
    async def _load_models(self):
        """Lazy load spaCy and sentence-transformers models."""
        if self._models_loaded:
            return
        
        async with self._load_lock:
            if self._models_loaded:
                return
            
            loop = asyncio.get_event_loop()
            
            try:
                import spacy
                self._nlp = await loop.run_in_executor(
                    None,
                    lambda: spacy.load("en_core_web_sm")
                )
                logger.info("spacy_model_loaded", model="en_core_web_sm")
            except Exception as e:
                logger.warning("spacy_load_failed", error=str(e))
            
            try:
                from sentence_transformers import SentenceTransformer
                self._encoder = await loop.run_in_executor(
                    None,
                    lambda: SentenceTransformer("all-MiniLM-L6-v2")
                )
                logger.info("relationship_encoder_loaded", model="all-MiniLM-L6-v2")
            except Exception as e:
                logger.warning("encoder_load_failed", error=str(e))
            
            self._models_loaded = True
    
    def _extract_simple_relationships(self, text: str) -> list[Relationship]:
        """Fallback relationship extraction using regex patterns."""
        relationships = []
        
        patterns = [
            r"(\w+)\s+(is|are|was|were|has|have|had)\s+(\w+)",
            r"(\w+)\s+(said|says|told|reported|stated)\s+(?:that\s+)?(.+?)(?:\.|$)",
            r"(\w+)\s+(works?|worked)\s+(?:at|for)\s+(\w+)",
            r"(\w+)\s+(loves?|hates?|likes?)\s+(\w+)",
        ]
        
        for pattern in patterns:
            matches = re.findall(pattern, text, re.IGNORECASE)
            for match in matches:
                if len(match) >= 3:
                    relationships.append(Relationship(
                        subject=match[0],
                        verb=match[1],
                        obj=match[2] if len(match[2]) < 50 else match[2][:50],
                        full_relation=f"{match[0]} {match[1]} {match[2][:30]}",
                    ))
        
        return relationships[:10]
    
    async def extract_relationships(self, text: str) -> list[Relationship]:
        """Extract subject-verb-object relationships using spaCy."""
        await self._load_models()
        
        if not self._nlp:
            return self._extract_simple_relationships(text)
        
        try:
            loop = asyncio.get_event_loop()
            
            def extract():
                doc = self._nlp(text)
                relationships = []
                
                for token in doc:
                    if token.pos_ == "VERB":
                        subjects = [child for child in token.children 
                                   if child.dep_ in ("nsubj", "nsubjpass")]
                        objects = [child for child in token.children 
                                  if child.dep_ in ("dobj", "attr", "pobj")]
                        
                        for subj in subjects:
                            for obj in objects:
                                relationships.append(Relationship(
                                    subject=subj.text,
                                    verb=token.text,
                                    obj=obj.text,
                                    full_relation=f"{subj.text} {token.text} {obj.text}",
                                    verb_lemma=token.lemma_,
                                ))
                
                return relationships[:10]
            
            return await loop.run_in_executor(None, extract)
        except Exception as e:
            logger.error("spacy_extraction_error", error=str(e))
            return self._extract_simple_relationships(text)
    
    def _calculate_simple_similarity(self, rels1: list[str], rels2: list[str]) -> list[list[float]]:
        """Calculate simple word overlap similarity matrix."""
        matrix = []
        
        for r1 in rels1:
            row = []
            words1 = set(r1.lower().split())
            for r2 in rels2:
                words2 = set(r2.lower().split())
                if words1 and words2:
                    overlap = len(words1 & words2) / max(len(words1), len(words2))
                else:
                    overlap = 0.0
                row.append(overlap)
            matrix.append(row)
        
        return matrix
    
    async def validate_relationships_preserved(
        self,
        original_text: str,
        paraphrased_text: str,
        threshold: float = 0.6,
    ) -> RelationshipValidation:
        """
        Validate if key relationships are preserved in paraphrase.
        Uses semantic similarity to find corresponding relationships.
        """
        orig_rels, para_rels = await asyncio.gather(
            self.extract_relationships(original_text),
            self.extract_relationships(paraphrased_text),
        )
        
        if not orig_rels:
            return RelationshipValidation(
                preserved=True,
                preservation_rate=1.0,
                matched=0,
                total=0,
                threshold=threshold,
            )
        
        orig_rel_texts = [rel.full_relation for rel in orig_rels]
        para_rel_texts = [rel.full_relation for rel in para_rels]
        
        if not para_rel_texts:
            return RelationshipValidation(
                preserved=False,
                preservation_rate=0.0,
                matched=0,
                total=len(orig_rels),
                threshold=threshold,
                original_relationships=[r.to_dict() for r in orig_rels],
                paraphrased_relationships=[],
            )
        
        await self._load_models()
        
        if self._encoder:
            try:
                from sentence_transformers import util
                import numpy as np
                
                loop = asyncio.get_event_loop()
                
                def calculate_similarity():
                    orig_emb = self._encoder.encode(orig_rel_texts)
                    para_emb = self._encoder.encode(para_rel_texts)
                    sim_matrix = util.cos_sim(orig_emb, para_emb)
                    return sim_matrix.numpy().tolist()
                
                similarity_matrix = await loop.run_in_executor(None, calculate_similarity)
            except Exception as e:
                logger.error("relationship_similarity_error", error=str(e))
                similarity_matrix = self._calculate_simple_similarity(orig_rel_texts, para_rel_texts)
        else:
            similarity_matrix = self._calculate_simple_similarity(orig_rel_texts, para_rel_texts)
        
        matched = 0
        for row in similarity_matrix:
            if row and max(row) >= threshold:
                matched += 1
        
        preservation_rate = matched / len(orig_rels)
        
        result = RelationshipValidation(
            preserved=preservation_rate >= threshold,
            preservation_rate=preservation_rate,
            matched=matched,
            total=len(orig_rels),
            threshold=threshold,
            original_relationships=[r.to_dict() for r in orig_rels],
            paraphrased_relationships=[r.to_dict() for r in para_rels],
            similarity_scores=similarity_matrix,
        )
        
        logger.info(
            "relationships_validated",
            preserved=result.preserved,
            rate=result.preservation_rate,
            matched=matched,
            total=len(orig_rels),
        )
        
        return result


relationship_validator = RelationshipValidator()
