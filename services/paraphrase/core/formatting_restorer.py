"""Formatting Restorer for paraphrased text.

Detects and restores formatting markers from the original text
to the paraphrased output, including:
- Bold (**text** or __text__)
- Italic (*text* or _text_)
- Headers (# ## ### etc.)
- Lists (bullet and numbered)
- Code blocks
"""
import re
from dataclasses import dataclass, field
from typing import Optional

from core.content_understanding import ContentUnderstanding, CharPosition
from utils.logger import get_logger


logger = get_logger(__name__)


@dataclass
class FormattingMarker:
    """A formatting marker in text."""
    marker_type: str
    text: str
    position: CharPosition
    opening_marker: str
    closing_marker: str


@dataclass
class FormattingMap:
    """Map of all formatting in original text."""
    bold_items: list[FormattingMarker] = field(default_factory=list)
    italic_items: list[FormattingMarker] = field(default_factory=list)
    headers: list[FormattingMarker] = field(default_factory=list)
    list_items: list[FormattingMarker] = field(default_factory=list)
    code_items: list[FormattingMarker] = field(default_factory=list)
    
    def has_formatting(self) -> bool:
        return bool(
            self.bold_items or self.italic_items or 
            self.headers or self.list_items or self.code_items
        )


class FormattingRestorer:
    """Detects and restores formatting in paraphrased text."""
    
    BOLD_PATTERN = re.compile(r'\*\*(.+?)\*\*|__(.+?)__')
    ITALIC_PATTERN = re.compile(r'(?<!\*)\*(?!\*)(.+?)(?<!\*)\*(?!\*)|(?<!_)_(?!_)(.+?)(?<!_)_(?!_)')
    HEADER_PATTERN = re.compile(r'^(#{1,6})\s+(.+)$', re.MULTILINE)
    BULLET_PATTERN = re.compile(r'^(\s*[-*+])\s+(.+)$', re.MULTILINE)
    NUMBERED_PATTERN = re.compile(r'^(\s*\d+\.)\s+(.+)$', re.MULTILINE)
    CODE_INLINE_PATTERN = re.compile(r'`([^`]+)`')
    CODE_BLOCK_PATTERN = re.compile(r'```[\s\S]*?```', re.MULTILINE)
    
    def detect_formatting(self, text: str) -> FormattingMap:
        """
        Detect all formatting in the original text.
        
        Args:
            text: Original text to analyze
            
        Returns:
            FormattingMap with all detected formatting
        """
        formatting = FormattingMap()
        
        for match in self.BOLD_PATTERN.finditer(text):
            content = match.group(1) or match.group(2)
            formatting.bold_items.append(FormattingMarker(
                marker_type="bold",
                text=content,
                position=CharPosition(match.start(), match.end()),
                opening_marker="**" if match.group(1) else "__",
                closing_marker="**" if match.group(1) else "__",
            ))
        
        temp_text = self.BOLD_PATTERN.sub(lambda m: " " * len(m.group(0)), text)
        for match in self.ITALIC_PATTERN.finditer(temp_text):
            content = match.group(1) or match.group(2)
            if content:
                original_match = self.ITALIC_PATTERN.search(text[match.start():match.start()+len(match.group(0))+10])
                formatting.italic_items.append(FormattingMarker(
                    marker_type="italic",
                    text=content,
                    position=CharPosition(match.start(), match.end()),
                    opening_marker="*" if match.group(1) else "_",
                    closing_marker="*" if match.group(1) else "_",
                ))
        
        for match in self.HEADER_PATTERN.finditer(text):
            hashes = match.group(1)
            content = match.group(2)
            formatting.headers.append(FormattingMarker(
                marker_type=f"h{len(hashes)}",
                text=content,
                position=CharPosition(match.start(), match.end()),
                opening_marker=hashes + " ",
                closing_marker="",
            ))
        
        for match in self.BULLET_PATTERN.finditer(text):
            bullet = match.group(1)
            content = match.group(2)
            formatting.list_items.append(FormattingMarker(
                marker_type="bullet",
                text=content,
                position=CharPosition(match.start(), match.end()),
                opening_marker=bullet + " ",
                closing_marker="",
            ))
        
        for match in self.NUMBERED_PATTERN.finditer(text):
            number = match.group(1)
            content = match.group(2)
            formatting.list_items.append(FormattingMarker(
                marker_type="numbered",
                text=content,
                position=CharPosition(match.start(), match.end()),
                opening_marker=number + " ",
                closing_marker="",
            ))
        
        for match in self.CODE_INLINE_PATTERN.finditer(text):
            content = match.group(1)
            formatting.code_items.append(FormattingMarker(
                marker_type="code_inline",
                text=content,
                position=CharPosition(match.start(), match.end()),
                opening_marker="`",
                closing_marker="`",
            ))
        
        logger.debug(
            "formatting_detected",
            bold=len(formatting.bold_items),
            italic=len(formatting.italic_items),
            headers=len(formatting.headers),
            lists=len(formatting.list_items),
            code=len(formatting.code_items),
        )
        
        return formatting
    
    def restore_formatting(
        self,
        original_text: str,
        paraphrased_text: str,
        understanding: Optional[ContentUnderstanding] = None,
    ) -> str:
        """
        Attempt to restore formatting from original to paraphrased text.
        
        Strategy:
        1. Detect formatting in original
        2. Find corresponding content in paraphrase
        3. Apply same formatting markers
        
        Args:
            original_text: Original text with formatting
            paraphrased_text: Generated paraphrase
            understanding: Optional content understanding for entity matching
            
        Returns:
            Paraphrased text with restored formatting
        """
        formatting = self.detect_formatting(original_text)
        
        if not formatting.has_formatting():
            return paraphrased_text
        
        result = paraphrased_text
        
        for bold in formatting.bold_items:
            result = self._try_restore_inline_formatting(
                result, bold.text, bold.opening_marker, bold.closing_marker
            )
        
        for italic in formatting.italic_items:
            result = self._try_restore_inline_formatting(
                result, italic.text, italic.opening_marker, italic.closing_marker
            )
        
        for code in formatting.code_items:
            result = self._try_restore_inline_formatting(
                result, code.text, code.opening_marker, code.closing_marker
            )
        
        if understanding:
            for entity in understanding.entities:
                if entity.preserve and entity.text in paraphrased_text:
                    for bold in formatting.bold_items:
                        if self._text_similarity(entity.text, bold.text) > 0.8:
                            result = self._try_restore_inline_formatting(
                                result, entity.text, 
                                bold.opening_marker, bold.closing_marker
                            )
        
        logger.debug(
            "formatting_restored",
            original_has_formatting=formatting.has_formatting(),
            original_length=len(original_text),
            result_length=len(result),
        )
        
        return result
    
    def _try_restore_inline_formatting(
        self,
        text: str,
        target_text: str,
        opening_marker: str,
        closing_marker: str,
    ) -> str:
        """Try to restore inline formatting to target text."""
        if target_text in text:
            already_formatted = (
                f"{opening_marker}{target_text}{closing_marker}" in text
            )
            if not already_formatted:
                text = text.replace(
                    target_text,
                    f"{opening_marker}{target_text}{closing_marker}",
                    1
                )
        else:
            words = target_text.split()
            if len(words) <= 3:
                pattern = r'\b' + r'\s+'.join(re.escape(w) for w in words) + r'\b'
                match = re.search(pattern, text, re.IGNORECASE)
                if match:
                    matched_text = match.group(0)
                    already_formatted = (
                        f"{opening_marker}{matched_text}{closing_marker}" in text
                    )
                    if not already_formatted:
                        text = text[:match.start()] + \
                               f"{opening_marker}{matched_text}{closing_marker}" + \
                               text[match.end():]
        
        return text
    
    def _text_similarity(self, text1: str, text2: str) -> float:
        """Calculate simple text similarity (0-1)."""
        if not text1 or not text2:
            return 0.0
        
        words1 = set(text1.lower().split())
        words2 = set(text2.lower().split())
        
        if not words1 or not words2:
            return 0.0
        
        intersection = words1 & words2
        union = words1 | words2
        
        return len(intersection) / len(union)
    
    def preserve_structure(
        self,
        original_text: str,
        paraphrased_text: str,
    ) -> str:
        """
        Preserve structural elements like paragraph breaks and lists.
        
        Args:
            original_text: Original text with structure
            paraphrased_text: Generated paraphrase
            
        Returns:
            Paraphrased text with preserved structure
        """
        original_paragraphs = original_text.split('\n\n')
        paraphrased_paragraphs = paraphrased_text.split('\n\n')
        
        if len(original_paragraphs) == len(paraphrased_paragraphs):
            result_paragraphs = []
            for orig, para in zip(original_paragraphs, paraphrased_paragraphs):
                if orig.strip().startswith(('-', '*', '+')):
                    lines = para.split('\n')
                    orig_lines = orig.split('\n')
                    if len(lines) == len(orig_lines):
                        new_lines = []
                        for o_line, p_line in zip(orig_lines, lines):
                            match = re.match(r'^(\s*[-*+]\s+)', o_line)
                            if match:
                                p_line = p_line.lstrip()
                                if not re.match(r'^[-*+]\s+', p_line):
                                    p_line = match.group(1) + p_line
                            new_lines.append(p_line)
                        para = '\n'.join(new_lines)
                result_paragraphs.append(para)
            return '\n\n'.join(result_paragraphs)
        
        return paraphrased_text


formatting_restorer = FormattingRestorer()
