"""Prompt builder for LLaMA-optimized paraphrasing with constraints.

Builds optimized prompts for Meta-Llama-3.1-8B-Instruct (GitHub Models)
with length control, term preservation, and sentiment constraints.
"""
from dataclasses import dataclass
from typing import Optional

from utils.logger import get_logger

logger = get_logger(__name__)


MODE_INSTRUCTIONS = {
    "standard": "Rewrite this text with different wording while preserving all meaning and tone.",
    "fluent": "Rewrite this text in a more natural, conversational style while preserving all meaning.",
    "fluency": "Rewrite this text in a more natural, conversational style while preserving all meaning.",
    "formal": "Rephrase this text in formal, professional language while preserving all key information.",
    "academic": "Rephrase this text in formal academic language, preserving citations and technical terms.",
    "simple": "Simplify this text for a general audience without losing key information.",
    "creative": "Rewrite this text with different phrasing and structure, maintaining semantic equivalence.",
    "expand": "Expand this text with additional detail while maintaining the core message.",
    "shorten": "Condense this text to be more concise while preserving essential meaning.",
}


DOMAIN_GUIDELINES = {
    "medical": "This is medical text. Preserve all medication names, dosages, and clinical terminology exactly.",
    "legal": "This is legal text. Preserve all legal citations, statute references, and procedural terms exactly.",
    "financial": "This is financial text. Preserve all monetary amounts, percentages, and company names exactly.",
    "engineering": "This is technical text. Preserve all version numbers, API names, and specifications exactly.",
    "academic": "This is academic text. Preserve all statistical values, citations, and methodology terms exactly.",
    "general": "",
}


@dataclass
class PromptConstraints:
    """Constraints for paraphrase prompt generation."""
    frozen_terms: list[str] = None
    preserve_sentiment: bool = True
    preserve_relationships: bool = True
    target_length_words: Optional[int] = None
    domain: Optional[str] = None
    sentiment_info: Optional[str] = None
    
    def __post_init__(self):
        if self.frozen_terms is None:
            self.frozen_terms = []


class ParaphrasePromptBuilder:
    """Builds optimized prompts for LLM-based paraphrasing."""
    
    def build_llama_prompt(
        self,
        text: str,
        mode: str = "fluent",
        constraints: Optional[PromptConstraints] = None,
    ) -> str:
        """
        Build optimized prompt for LLaMA-3.1-8B-Instruct (GitHub Models).
        
        Args:
            text: Input text to paraphrase
            mode: Paraphrase mode (fluent, formal, academic, etc.)
            constraints: Optional constraints for the paraphrase
            
        Returns:
            Complete prompt string for LLaMA model
        """
        if constraints is None:
            constraints = PromptConstraints()
        
        instruction = MODE_INSTRUCTIONS.get(mode.lower(), MODE_INSTRUCTIONS["standard"])
        
        word_count = len(text.split())
        min_words = max(1, int(word_count * 0.85))
        max_words = int(word_count * 1.15)
        
        prompt_parts = [
            f"<s>[INST] You are an expert paraphrasing AI. Your task is to paraphrase the given text.",
            "",
            f"TASK: {instruction}",
            "",
            "INPUT TEXT:",
            text,
            "",
            "CRITICAL CONSTRAINTS:",
            f"1. LENGTH: Output must be between {min_words} and {max_words} words (original is ~{word_count} words)",
            "2. MEANING: Preserve all factual information and key concepts",
        ]
        
        constraint_num = 3
        
        if constraints.frozen_terms:
            terms_str = ", ".join(constraints.frozen_terms[:10])
            prompt_parts.append(f"{constraint_num}. PRESERVE EXACTLY: Do NOT modify these terms: {terms_str}")
            constraint_num += 1
        
        prompt_parts.append(f"{constraint_num}. FORMAT: Provide ONLY the paraphrased text, no explanations or preamble")
        constraint_num += 1
        
        prompt_parts.append(f"{constraint_num}. QUALITY: Ensure the paraphrase reads naturally and maintains proper grammar")
        constraint_num += 1
        
        if constraints.domain and constraints.domain in DOMAIN_GUIDELINES:
            guideline = DOMAIN_GUIDELINES[constraints.domain]
            if guideline:
                prompt_parts.append(f"{constraint_num}. DOMAIN: {guideline}")
                constraint_num += 1
        
        if constraints.preserve_sentiment:
            if constraints.sentiment_info:
                prompt_parts.append(f"{constraint_num}. TONE: {constraints.sentiment_info}")
            else:
                prompt_parts.append(f"{constraint_num}. TONE: Preserve the emotional tone of the original text")
            constraint_num += 1
        
        if constraints.preserve_relationships:
            prompt_parts.append(f"{constraint_num}. STRUCTURE: Maintain subject-verb-object relationships from the original")
        
        prompt_parts.append("")
        prompt_parts.append("OUTPUT: [/INST]")
        
        return "\n".join(prompt_parts)
    
    def build_simple_prompt(
        self,
        text: str,
        mode: str = "fluent",
        frozen_terms: Optional[list[str]] = None,
    ) -> str:
        """
        Build a simpler prompt for non-LLaMA models.
        
        Args:
            text: Input text to paraphrase
            mode: Paraphrase mode
            frozen_terms: Terms to preserve exactly
            
        Returns:
            Simple prompt string
        """
        instruction = MODE_INSTRUCTIONS.get(mode.lower(), MODE_INSTRUCTIONS["standard"])
        
        word_count = len(text.split())
        
        prompt = f"""Paraphrase the following text.

{instruction}

RULES:
- Keep output within 15% of original length (~{word_count} words)
- Preserve all factual information
- Output ONLY the paraphrase, no explanations
"""
        
        if frozen_terms:
            prompt += f"- Do NOT change these terms: {', '.join(frozen_terms[:10])}\n"
        
        prompt += f"\nTEXT:\n{text}\n\nPARAPHRASE:"
        
        return prompt
    
    def validate_output(
        self,
        original: str,
        output: str,
        frozen_terms: Optional[list[str]] = None,
    ) -> dict:
        """
        Validate paraphrase output against constraints.
        
        Returns:
            Validation result with pass/fail status and reasons
        """
        issues = []
        
        orig_len = len(original.split())
        output_len = len(output.split())
        
        if orig_len > 0:
            length_ratio = output_len / orig_len
            if length_ratio > 1.3:
                issues.append({
                    "type": "length",
                    "message": f"Output too long: {output_len} vs {orig_len} words ({int(length_ratio*100)}%)",
                    "action": "regenerate",
                })
            elif length_ratio < 0.7:
                issues.append({
                    "type": "length",
                    "message": f"Output too short: {output_len} vs {orig_len} words ({int(length_ratio*100)}%)",
                    "action": "regenerate",
                })
        
        if original.lower().strip() == output.lower().strip():
            issues.append({
                "type": "unchanged",
                "message": "Output identical to input",
                "action": "regenerate",
            })
        
        if frozen_terms:
            output_lower = output.lower()
            missing = [t for t in frozen_terms if t.lower() not in output_lower]
            if missing:
                issues.append({
                    "type": "missing_terms",
                    "message": f"Missing frozen terms: {', '.join(missing[:5])}",
                    "action": "warn",
                })
        
        preambles = [
            "here is", "here's", "i have", "the paraphrase", "paraphrased version",
            "below is", "following is", "the following", "sure,", "certainly,",
        ]
        output_start = output.lower()[:50]
        for preamble in preambles:
            if preamble in output_start:
                issues.append({
                    "type": "preamble",
                    "message": f"Output contains preamble text: '{preamble}'",
                    "action": "clean",
                })
                break
        
        critical_issues = [i for i in issues if i["action"] == "regenerate"]
        
        return {
            "valid": len(critical_issues) == 0,
            "issues": issues,
            "action": "regenerate" if critical_issues else ("clean" if issues else "accept"),
        }
    
    def clean_output(self, output: str) -> str:
        """
        Clean preamble and formatting from LLM output.
        
        Args:
            output: Raw LLM output
            
        Returns:
            Cleaned paraphrase text
        """
        output = output.strip()
        
        preamble_patterns = [
            "Here is the paraphrased text:",
            "Here's the paraphrased version:",
            "Here is my paraphrase:",
            "Paraphrased version:",
            "The paraphrased text is:",
            "Sure, here is",
            "Certainly!",
            "Here's",
            "Here is",
        ]
        
        for pattern in preamble_patterns:
            if output.lower().startswith(pattern.lower()):
                output = output[len(pattern):].strip()
                break
        
        if output.startswith('"') and output.endswith('"'):
            output = output[1:-1]
        elif output.startswith("'") and output.endswith("'"):
            output = output[1:-1]
        
        return output.strip()


prompt_builder = ParaphrasePromptBuilder()
