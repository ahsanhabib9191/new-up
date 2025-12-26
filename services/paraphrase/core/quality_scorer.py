"""Quality scoring module with semantic similarity and comprehensive metrics.

Targets 0.75+ quality score through multi-dimensional analysis:
- Semantic similarity (embedding chain with GitHub/OpenRouter)
- Paraphrase quality (embedding cosine comparison)
- Length preservation
- Term preservation
- Sentiment preservation
- Relationship preservation

Uses the existing embedding chain which supports GitHub Models, Ollama, and OpenRouter
instead of heavy local models (sentence-transformers), avoiding disk space issues.
"""
import asyncio
from dataclasses import dataclass, field
from typing import Optional
import numpy as np

from utils.logger import get_logger

logger = get_logger(__name__)

_embedding_chain = None

def _get_embedding_chain():
    """Lazy-load embedding chain to avoid circular imports."""
    global _embedding_chain
    if _embedding_chain is None:
        try:
            from core.embedding_chain import EmbeddingProviderChain
            _embedding_chain = EmbeddingProviderChain()
        except ImportError as e:
            logger.warning("embedding_chain_not_available", error=str(e))
    return _embedding_chain


@dataclass
class QualityMetrics:
    """Comprehensive quality metrics for paraphrase evaluation."""
    semantic_similarity: float = 0.0
    paraphrase_quality: float = 0.0
    length_preservation: float = 0.0
    term_preservation: float = 0.0
    sentiment_preservation: float = 1.0
    relationship_preservation: float = 1.0
    
    quality_score: float = 0.0
    passed: bool = False
    recommendations: list = field(default_factory=list)
    
    WEIGHTS = {
        "semantic_similarity": 0.25,
        "paraphrase_quality": 0.15,
        "length_preservation": 0.20,
        "term_preservation": 0.25,
        "sentiment_preservation": 0.08,
        "relationship_preservation": 0.07,
    }
    TARGET_SCORE = 0.75
    
    def calculate_weighted_score(self) -> float:
        """Calculate weighted quality score from individual metrics."""
        score = (
            self.semantic_similarity * self.WEIGHTS["semantic_similarity"] +
            self.paraphrase_quality * self.WEIGHTS["paraphrase_quality"] +
            self.length_preservation * self.WEIGHTS["length_preservation"] +
            self.term_preservation * self.WEIGHTS["term_preservation"] +
            self.sentiment_preservation * self.WEIGHTS["sentiment_preservation"] +
            self.relationship_preservation * self.WEIGHTS["relationship_preservation"]
        )
        self.quality_score = round(score, 3)
        self.passed = score >= self.TARGET_SCORE
        return self.quality_score
    
    def generate_recommendations(self) -> list[str]:
        """Generate actionable recommendations based on metrics."""
        recs = []
        
        if self.semantic_similarity < 0.7:
            recs.append("Semantic meaning drifted. Consider stricter prompt constraints.")
        
        if self.paraphrase_quality < 0.7:
            recs.append("Paraphrase quality low. Try adjusting model temperature.")
        
        if self.length_preservation < 0.7:
            recs.append("Output length exceeds 30% of original. Add length validation.")
        
        if self.term_preservation < 0.9:
            lost_pct = int((1 - self.term_preservation) * 100)
            recs.append(f"{lost_pct}% of frozen terms lost. Review term extraction.")
        
        if self.sentiment_preservation < 0.8:
            recs.append("Emotional tone may have changed. Enable sentiment preservation.")
        
        if self.relationship_preservation < 0.7:
            recs.append("Key relationships not preserved. Check subject-verb-object chains.")
        
        if self.passed:
            recs.append("Quality threshold met!")
        
        self.recommendations = recs
        return recs
    
    def to_dict(self) -> dict:
        """Convert metrics to dictionary for API response."""
        return {
            "is_valid": self.passed,
            "quality_score": self.quality_score,
            "target": self.TARGET_SCORE,
            "passed": self.passed,
            "metrics": {
                "semantic_similarity": round(self.semantic_similarity, 3),
                "paraphrase_quality": round(self.paraphrase_quality, 3),
                "length_preservation": round(self.length_preservation, 3),
                "term_preservation": round(self.term_preservation, 3),
                "sentiment_preservation": round(self.sentiment_preservation, 3),
                "relationship_preservation": round(self.relationship_preservation, 3),
            },
            "weights": self.WEIGHTS,
            "recommendations": self.recommendations,
        }


class QualityScorer:
    """Quality scoring engine using API-based embeddings (GitHub Models/OpenRouter)."""
    
    def __init__(self):
        self._embedding_chain = None
        self._initialized = False
    
    def _ensure_initialized(self):
        """Lazy initialize embedding chain."""
        if not self._initialized:
            self._embedding_chain = _get_embedding_chain()
            self._initialized = True
            logger.info("quality_scorer_initialized", using_embedding_chain=self._embedding_chain is not None)
    
    def _calculate_simple_similarity(self, text1: str, text2: str) -> float:
        """Fallback similarity using enhanced n-gram and word overlap."""
        words1 = set(text1.lower().split())
        words2 = set(text2.lower().split())
        
        if not words1 or not words2:
            return 0.0
        
        intersection = words1 & words2
        union = words1 | words2
        
        jaccard = len(intersection) / len(union) if union else 0.0
        overlap1 = len(intersection) / len(words1) if words1 else 0.0
        overlap2 = len(intersection) / len(words2) if words2 else 0.0
        
        word_score = (jaccard + overlap1 + overlap2) / 3
        
        bigrams1 = set()
        bigrams2 = set()
        t1_words = text1.lower().split()
        t2_words = text2.lower().split()
        
        for i in range(len(t1_words) - 1):
            bigrams1.add((t1_words[i], t1_words[i + 1]))
        for i in range(len(t2_words) - 1):
            bigrams2.add((t2_words[i], t2_words[i + 1]))
        
        if bigrams1 and bigrams2:
            bigram_intersection = bigrams1 & bigrams2
            bigram_union = bigrams1 | bigrams2
            bigram_score = len(bigram_intersection) / len(bigram_union) if bigram_union else 0.0
        else:
            bigram_score = word_score
        
        return 0.6 * word_score + 0.4 * bigram_score
    
    def _cosine_similarity(self, emb1: list[float], emb2: list[float]) -> float:
        """Calculate cosine similarity between two embedding vectors."""
        arr1 = np.array(emb1)
        arr2 = np.array(emb2)
        
        norm1 = np.linalg.norm(arr1)
        norm2 = np.linalg.norm(arr2)
        
        if norm1 == 0 or norm2 == 0:
            return 0.0
        
        similarity = float(np.dot(arr1, arr2) / (norm1 * norm2))
        return max(0.0, min(1.0, similarity))
    
    async def calculate_semantic_similarity(self, original: str, paraphrase: str) -> float:
        """Calculate semantic similarity using API-based embeddings."""
        self._ensure_initialized()
        
        if not self._embedding_chain:
            return self._calculate_simple_similarity(original, paraphrase)
        
        try:
            orig_resp, para_resp = await asyncio.gather(
                self._embedding_chain.get_embedding(original),
                self._embedding_chain.get_embedding(paraphrase),
            )
            
            similarity = self._cosine_similarity(orig_resp.embedding, para_resp.embedding)
            
            logger.debug(
                "semantic_similarity_calculated",
                provider=orig_resp.provider,
                similarity=similarity,
                cached_orig=orig_resp.cached,
                cached_para=para_resp.cached,
            )
            
            return similarity
        except Exception as e:
            logger.warning("embedding_similarity_fallback", error=str(e))
            return self._calculate_simple_similarity(original, paraphrase)
    
    async def calculate_paraphrase_quality(self, original: str, paraphrase: str) -> float:
        """Calculate paraphrase quality using semantic similarity with diversity bonus."""
        semantic_sim = await self.calculate_semantic_similarity(original, paraphrase)
        
        word_overlap = self._calculate_simple_similarity(original, paraphrase)
        
        vocabulary_diversity = 1.0 - word_overlap
        
        paraphrase_quality = 0.7 * semantic_sim + 0.3 * min(1.0, vocabulary_diversity + 0.5)
        
        return max(0.0, min(1.0, paraphrase_quality))
    
    def calculate_length_preservation(self, original: str, paraphrase: str) -> float:
        """Calculate length preservation score with 30% tolerance."""
        orig_len = len(original.split())
        para_len = len(paraphrase.split())
        
        if orig_len == 0:
            return 1.0 if para_len == 0 else 0.0
        
        if para_len > orig_len * 1.3:
            score = max(0.0, 1.0 - (para_len / orig_len - 1.3) / 0.5)
        elif para_len < orig_len * 0.7:
            score = max(0.0, 1.0 - (0.7 - para_len / orig_len) / 0.5)
        else:
            length_ratio = min(para_len / orig_len, orig_len / para_len)
            score = max(0.7, length_ratio)
        
        return score
    
    def calculate_term_preservation(
        self,
        paraphrase: str,
        frozen_terms: list[str],
    ) -> tuple[float, int, int]:
        """Calculate term preservation score for frozen terms."""
        if not frozen_terms:
            return 1.0, 0, 0
        
        preserved = 0
        para_lower = paraphrase.lower()
        
        for term in frozen_terms:
            if term.lower() in para_lower:
                preserved += 1
        
        score = preserved / len(frozen_terms)
        return score, preserved, len(frozen_terms)
    
    async def calculate_quality(
        self,
        original: str,
        paraphrase: str,
        frozen_terms: Optional[list[str]] = None,
        sentiment_preserved: bool = True,
        relationships_preserved: bool = True,
    ) -> QualityMetrics:
        """Calculate comprehensive quality metrics."""
        metrics = QualityMetrics()
        
        sem_sim, para_qual = await asyncio.gather(
            self.calculate_semantic_similarity(original, paraphrase),
            self.calculate_paraphrase_quality(original, paraphrase),
        )
        
        metrics.semantic_similarity = sem_sim
        metrics.paraphrase_quality = para_qual
        metrics.length_preservation = self.calculate_length_preservation(original, paraphrase)
        
        term_score, preserved, expected = self.calculate_term_preservation(
            paraphrase, frozen_terms or []
        )
        metrics.term_preservation = term_score
        
        metrics.sentiment_preservation = 1.0 if sentiment_preserved else 0.7
        metrics.relationship_preservation = 1.0 if relationships_preserved else 0.6
        
        metrics.calculate_weighted_score()
        metrics.generate_recommendations()
        
        logger.info(
            "quality_calculated",
            quality_score=metrics.quality_score,
            passed=metrics.passed,
            semantic_sim=metrics.semantic_similarity,
            length_pres=metrics.length_preservation,
            terms_preserved=preserved,
            terms_expected=expected,
        )
        
        return metrics


class LengthValidator:
    """Validates and controls output length."""
    
    def __init__(self, tolerance: float = 0.15):
        self.tolerance = tolerance
    
    def validate_length(self, original: str, output: str) -> dict:
        """Validate output length against constraints."""
        orig_words = len(original.split())
        output_words = len(output.split())
        
        if orig_words == 0:
            return {
                "original_length": 0,
                "output_length": output_words,
                "is_valid": output_words <= 3,
                "variance_percent": 0,
                "status": "PASS" if output_words <= 3 else "FAIL",
            }
        
        min_allowed = int(orig_words * (1 - self.tolerance))
        max_allowed = int(orig_words * (1 + self.tolerance))
        
        is_valid = min_allowed <= output_words <= max_allowed
        variance = round(((output_words - orig_words) / orig_words) * 100, 1)
        
        return {
            "original_length": orig_words,
            "output_length": output_words,
            "min_allowed": min_allowed,
            "max_allowed": max_allowed,
            "is_valid": is_valid,
            "variance_percent": variance,
            "status": "PASS" if is_valid else "FAIL",
        }
    
    def get_length_constraint_prompt(self, target_length: int) -> str:
        """Generate prompt addition for length control."""
        min_len = int(target_length * (1 - self.tolerance))
        max_len = int(target_length * (1 + self.tolerance))
        
        return f"""
CRITICAL LENGTH CONSTRAINT:
- Original text: ~{target_length} words
- Your output MUST be between {min_len} and {max_len} words
- Do NOT add explanations, just provide the paraphrase
"""


quality_scorer = QualityScorer()
length_validator = LengthValidator()
