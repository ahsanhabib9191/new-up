"""Output Validator for paraphrased text.

Validates that the paraphrased output preserves:
- All required relationships
- All preserve_terms (domain-specific terminology)
- Emotional tone and sentiment
- Approximate length targets

Enhanced with semantic similarity scoring for 0.75+ quality target.
"""
import asyncio
import re
from dataclasses import dataclass, field
from typing import Optional

from core.content_understanding import ContentUnderstanding, ExtractedRelationship
from utils.logger import get_logger


logger = get_logger(__name__)

_quality_scorer = None
_sentiment_analyzer = None
_relationship_validator = None

def _get_quality_scorer():
    global _quality_scorer
    if _quality_scorer is None:
        try:
            from core.quality_scorer import quality_scorer
            _quality_scorer = quality_scorer
        except ImportError:
            pass
    return _quality_scorer

def _get_sentiment_analyzer():
    global _sentiment_analyzer
    if _sentiment_analyzer is None:
        try:
            from core.sentiment_analyzer import sentiment_analyzer
            _sentiment_analyzer = sentiment_analyzer
        except ImportError:
            pass
    return _sentiment_analyzer

def _get_relationship_validator():
    global _relationship_validator
    if _relationship_validator is None:
        try:
            from core.relationship_validator import relationship_validator
            _relationship_validator = relationship_validator
        except ImportError:
            pass
    return _relationship_validator


@dataclass
class ValidationIssue:
    """A single validation issue found."""
    issue_type: str
    severity: str
    message: str
    original: Optional[str] = None
    suggestion: Optional[str] = None


@dataclass
class ValidationResult:
    """Result of output validation."""
    is_valid: bool
    quality_score: float
    issues: list[ValidationIssue] = field(default_factory=list)
    preserved_terms_found: int = 0
    preserved_terms_expected: int = 0
    relationships_preserved: int = 0
    relationships_expected: int = 0
    length_ratio: float = 1.0
    
    def to_dict(self) -> dict:
        return {
            "is_valid": self.is_valid,
            "quality_score": self.quality_score,
            "issues": [
                {
                    "type": issue.issue_type,
                    "severity": issue.severity,
                    "message": issue.message,
                }
                for issue in self.issues
            ],
            "preserved_terms": {
                "found": self.preserved_terms_found,
                "expected": self.preserved_terms_expected,
            },
            "relationships": {
                "preserved": self.relationships_preserved,
                "expected": self.relationships_expected,
            },
            "length_ratio": self.length_ratio,
        }


class OutputValidator:
    """Validates paraphrased output against extracted understanding."""
    
    def __init__(self):
        self.min_quality_score = 0.7
    
    def validate(
        self,
        original_text: str,
        paraphrased_text: str,
        understanding: ContentUnderstanding,
        target_length: str = "balanced",
    ) -> ValidationResult:
        """
        Validate the paraphrased output.
        
        Args:
            original_text: The original input text
            paraphrased_text: The generated paraphrase
            understanding: Extracted content understanding
            target_length: Target length adjustment (concise/balanced/expanded)
            
        Returns:
            ValidationResult with quality metrics and issues
        """
        issues = []
        
        terms_found, terms_expected, term_issues = self._check_preserved_terms(
            paraphrased_text, understanding
        )
        issues.extend(term_issues)
        
        rels_preserved, rels_expected, rel_issues = self._check_relationships(
            paraphrased_text, understanding
        )
        issues.extend(rel_issues)
        
        length_ratio, length_issues = self._check_length(
            original_text, paraphrased_text, target_length
        )
        issues.extend(length_issues)
        
        plagiarism_issues = self._check_plagiarism(original_text, paraphrased_text)
        issues.extend(plagiarism_issues)
        
        quality_score = self._calculate_quality_score(
            terms_found, terms_expected,
            rels_preserved, rels_expected,
            length_ratio, target_length,
            issues,
        )
        
        is_valid = quality_score >= self.min_quality_score
        
        result = ValidationResult(
            is_valid=is_valid,
            quality_score=quality_score,
            issues=issues,
            preserved_terms_found=terms_found,
            preserved_terms_expected=terms_expected,
            relationships_preserved=rels_preserved,
            relationships_expected=rels_expected,
            length_ratio=length_ratio,
        )
        
        logger.info(
            "validation_completed",
            is_valid=is_valid,
            quality_score=quality_score,
            issues_count=len(issues),
            terms_preserved=f"{terms_found}/{terms_expected}",
            relationships_preserved=f"{rels_preserved}/{rels_expected}",
            length_ratio=length_ratio,
        )
        
        return result
    
    def _check_preserved_terms(
        self,
        paraphrased_text: str,
        understanding: ContentUnderstanding,
    ) -> tuple[int, int, list[ValidationIssue]]:
        """Check that all preserve_terms appear in the output."""
        issues = []
        terms = understanding.get_terms_to_preserve()
        
        if not terms:
            return 0, 0, issues
        
        found = 0
        paraphrased_lower = paraphrased_text.lower()
        
        for term in terms:
            if term.lower() in paraphrased_lower:
                found += 1
            else:
                issues.append(ValidationIssue(
                    issue_type="missing_term",
                    severity="high",
                    message=f"Required term '{term}' not found in output",
                    original=term,
                ))
        
        return found, len(terms), issues
    
    def _check_relationships(
        self,
        paraphrased_text: str,
        understanding: ContentUnderstanding,
    ) -> tuple[int, int, list[ValidationIssue]]:
        """Check that key relationships are preserved."""
        issues = []
        relationships = understanding.relationships
        
        if not relationships:
            return 0, 0, issues
        
        preserved = 0
        paraphrased_lower = paraphrased_text.lower()
        
        for rel in relationships:
            # Skip relationships with missing source or target
            if not rel.source or not rel.target:
                continue
                
            source_present = rel.source.lower() in paraphrased_lower
            target_present = rel.target.lower() in paraphrased_lower
            
            if source_present and target_present:
                preserved += 1
            else:
                missing = []
                if not source_present:
                    missing.append(rel.source)
                if not target_present:
                    missing.append(rel.target)
                
                issues.append(ValidationIssue(
                    issue_type="broken_relationship",
                    severity="medium",
                    message=f"Relationship '{rel.source} → {rel.target}' may be broken. Missing: {', '.join(missing)}",
                    original=f"{rel.source} {rel.text} {rel.target}",
                ))
        
        return preserved, len(relationships), issues
    
    def _check_length(
        self,
        original_text: str,
        paraphrased_text: str,
        target_length: str,
    ) -> tuple[float, list[ValidationIssue]]:
        """Check that the output length matches the target."""
        issues = []
        
        original_len = len(original_text)
        paraphrased_len = len(paraphrased_text)
        
        if original_len == 0:
            return 1.0, issues
        
        ratio = paraphrased_len / original_len
        
        if target_length == "concise":
            if ratio > 0.9:
                issues.append(ValidationIssue(
                    issue_type="length_mismatch",
                    severity="low",
                    message=f"Output should be 20-30% shorter but is {(ratio-1)*100:.0f}% of original",
                ))
            elif ratio < 0.5:
                issues.append(ValidationIssue(
                    issue_type="length_mismatch",
                    severity="medium",
                    message="Output may have lost content (too short)",
                ))
        
        elif target_length == "expanded":
            if ratio < 1.2:
                issues.append(ValidationIssue(
                    issue_type="length_mismatch",
                    severity="low",
                    message=f"Output should be 30-50% longer but is only {(ratio-1)*100:.0f}% change",
                ))
            elif ratio > 2.0:
                issues.append(ValidationIssue(
                    issue_type="length_mismatch",
                    severity="medium",
                    message="Output may have added new information (too long)",
                ))
        
        else:
            if ratio < 0.7:
                issues.append(ValidationIssue(
                    issue_type="length_mismatch",
                    severity="medium",
                    message="Output is significantly shorter than original, may have lost content",
                ))
            elif ratio > 1.5:
                issues.append(ValidationIssue(
                    issue_type="length_mismatch",
                    severity="medium",
                    message="Output is significantly longer than original, may have added content",
                ))
        
        return ratio, issues
    
    def _check_plagiarism(
        self,
        original_text: str,
        paraphrased_text: str,
    ) -> list[ValidationIssue]:
        """Check for excessive copying from the original."""
        issues = []
        
        original_words = set(original_text.lower().split())
        paraphrased_words = set(paraphrased_text.lower().split())
        
        if not original_words or not paraphrased_words:
            return issues
        
        common_words = {"the", "a", "an", "is", "are", "was", "were", "be", "been",
                       "being", "have", "has", "had", "do", "does", "did", "will",
                       "would", "could", "should", "may", "might", "must", "shall",
                       "can", "need", "dare", "ought", "used", "to", "of", "in",
                       "for", "on", "with", "at", "by", "from", "as", "into", "through",
                       "during", "before", "after", "above", "below", "between", "under",
                       "again", "further", "then", "once", "and", "but", "or", "nor",
                       "so", "yet", "both", "either", "neither", "not", "only", "own",
                       "same", "than", "too", "very", "just", "also", "now", "here",
                       "there", "when", "where", "why", "how", "all", "each", "every",
                       "any", "some", "no", "other", "such", "this", "that", "these",
                       "those", "i", "you", "he", "she", "it", "we", "they", "who",
                       "which", "what", "whose", "whom"}
        
        original_content = original_words - common_words
        paraphrased_content = paraphrased_words - common_words
        
        if not original_content:
            return issues
        
        overlap = original_content & paraphrased_content
        overlap_ratio = len(overlap) / len(original_content)
        
        if overlap_ratio > 0.6:
            issues.append(ValidationIssue(
                issue_type="high_similarity",
                severity="high",
                message=f"Output shares {overlap_ratio*100:.0f}% vocabulary with original (may be too similar)",
            ))
        
        return issues
    
    def _calculate_quality_score(
        self,
        terms_found: int,
        terms_expected: int,
        rels_preserved: int,
        rels_expected: int,
        length_ratio: float,
        target_length: str,
        issues: list[ValidationIssue],
    ) -> float:
        """Calculate overall quality score (0-1)."""
        score = 1.0
        
        if terms_expected > 0:
            term_score = terms_found / terms_expected
            score *= (0.6 + 0.4 * term_score)
        
        if rels_expected > 0:
            rel_score = rels_preserved / rels_expected
            score *= (0.7 + 0.3 * rel_score)
        
        if target_length == "concise":
            if 0.7 <= length_ratio <= 0.9:
                score *= 1.0
            elif 0.5 <= length_ratio <= 1.0:
                score *= 0.9
            else:
                score *= 0.7
        elif target_length == "expanded":
            if 1.3 <= length_ratio <= 1.5:
                score *= 1.0
            elif 1.1 <= length_ratio <= 1.8:
                score *= 0.9
            else:
                score *= 0.7
        else:
            if 0.8 <= length_ratio <= 1.2:
                score *= 1.0
            elif 0.6 <= length_ratio <= 1.5:
                score *= 0.9
            else:
                score *= 0.7
        
        for issue in issues:
            if issue.severity == "high":
                score *= 0.85
            elif issue.severity == "medium":
                score *= 0.95
        
        return max(0.0, min(1.0, score))
    
    async def validate_enhanced(
        self,
        original_text: str,
        paraphrased_text: str,
        understanding: ContentUnderstanding,
        target_length: str = "balanced",
        frozen_terms: Optional[list[str]] = None,
    ) -> ValidationResult:
        """
        Enhanced validation using semantic similarity and sentiment analysis.
        Target: 0.75+ quality score.
        """
        base_result = self.validate(
            original_text, paraphrased_text, understanding, target_length
        )
        
        quality_scorer = _get_quality_scorer()
        if quality_scorer is None:
            return base_result
        
        try:
            all_frozen = list(frozen_terms or [])
            all_frozen.extend(understanding.get_terms_to_preserve())
            all_frozen = list(set(all_frozen))
            
            sentiment_preserved = True
            relationships_preserved = True
            
            sentiment_analyzer = _get_sentiment_analyzer()
            if sentiment_analyzer:
                try:
                    sentiment_result = await sentiment_analyzer.check_sentiment_preserved(
                        original_text, paraphrased_text
                    )
                    sentiment_preserved = sentiment_result.get("preserved", True)
                except Exception as e:
                    logger.warning("sentiment_check_failed", error=str(e))
            
            rel_validator = _get_relationship_validator()
            if rel_validator:
                try:
                    rel_result = await rel_validator.validate_relationships_preserved(
                        original_text, paraphrased_text
                    )
                    relationships_preserved = rel_result.preserved
                except Exception as e:
                    logger.warning("relationship_check_failed", error=str(e))
            
            quality_metrics = await quality_scorer.calculate_quality(
                original=original_text,
                paraphrase=paraphrased_text,
                frozen_terms=all_frozen,
                sentiment_preserved=sentiment_preserved,
                relationships_preserved=relationships_preserved,
            )
            
            enhanced_result = ValidationResult(
                is_valid=quality_metrics.passed,
                quality_score=quality_metrics.quality_score,
                issues=base_result.issues,
                preserved_terms_found=base_result.preserved_terms_found,
                preserved_terms_expected=base_result.preserved_terms_expected,
                relationships_preserved=base_result.relationships_preserved,
                relationships_expected=base_result.relationships_expected,
                length_ratio=base_result.length_ratio,
            )
            
            if not sentiment_preserved:
                enhanced_result.issues.append(ValidationIssue(
                    issue_type="sentiment_drift",
                    severity="medium",
                    message="Emotional tone may have changed from original",
                ))
            
            if not relationships_preserved:
                enhanced_result.issues.append(ValidationIssue(
                    issue_type="relationship_loss",
                    severity="medium",
                    message="Some semantic relationships may not be preserved",
                ))
            
            logger.info(
                "enhanced_validation_completed",
                base_score=base_result.quality_score,
                enhanced_score=quality_metrics.quality_score,
                semantic_sim=quality_metrics.semantic_similarity,
                sentiment_ok=sentiment_preserved,
                relationships_ok=relationships_preserved,
            )
            
            return enhanced_result
            
        except Exception as e:
            logger.error("enhanced_validation_error", error=str(e))
            return base_result


output_validator = OutputValidator()
