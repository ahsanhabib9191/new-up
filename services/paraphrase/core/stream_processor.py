"""Stream processor for real-time paraphrase output."""
import asyncio
import re
from typing import Optional
from difflib import SequenceMatcher

from core.socket_manager import socket_manager
from utils.logger import get_logger

logger = get_logger(__name__)


class StreamProcessor:
    """Processes paraphrase output and emits Socket.IO events."""
    
    def __init__(
        self,
        socket_id: str,
        event_id: str,
        original_text: str,
        language: str = "English",
    ):
        self.socket_id = socket_id
        self.event_id = event_id
        self.original_text = original_text
        self.language = language
        self.sentence_separator = (
            r'(?:।\s+|\.\r?\n+)' if language == "Bangla" 
            else r'(?:\.\s+|\.\r?\n+)'
        )
    
    async def stream_paraphrase(
        self,
        paraphrased_text: str,
        chunk_size: int = 50,
        delay_ms: int = 30,
    ):
        """Stream paraphrased text to client in chunks.
        
        Args:
            paraphrased_text: Full paraphrased text
            chunk_size: Characters per chunk for streaming effect
            delay_ms: Delay between chunks in milliseconds
        """
        if not self.socket_id:
            logger.warning("stream_no_socket_id", event_id=self.event_id)
            return
        
        for i in range(0, len(paraphrased_text), chunk_size):
            chunk = paraphrased_text[i:i + chunk_size]
            await socket_manager.emit_plain(
                self.socket_id,
                chunk,
                self.event_id,
            )
            if delay_ms > 0:
                await asyncio.sleep(delay_ms / 1000)
        
        await socket_manager.emit_end(self.socket_id, 'plain')
    
    async def emit_tagging(self, paraphrased_text: str):
        """Compute and emit word-level change tagging.
        
        Compares original and paraphrased text to tag words as:
        - 'none': Unchanged
        - 'delete': Word was removed
        - 'insert': Word was added
        - 'replace': Word was changed
        """
        if not self.socket_id:
            return
        
        original_sentences = self._split_sentences(self.original_text)
        paraphrased_sentences = self._split_sentences(paraphrased_text)
        
        for idx, para_sentence in enumerate(paraphrased_sentences):
            orig_sentence = (
                original_sentences[idx] 
                if idx < len(original_sentences) 
                else ""
            )
            
            tagged_words = self._compute_tagging(orig_sentence, para_sentence)
            
            await socket_manager.emit_tagging(
                self.socket_id,
                idx,
                tagged_words,
                self.event_id,
            )
            await asyncio.sleep(0.01)
        
        await socket_manager.emit_end(self.socket_id, 'tagging')
    
    async def emit_synonyms(self, paraphrased_text: str):
        """Emit synonym suggestions for each sentence.
        
        For now, emits empty synonyms - can be enhanced with
        actual synonym lookup later.
        """
        if not self.socket_id:
            return
        
        paraphrased_sentences = self._split_sentences(paraphrased_text)
        
        for idx, sentence in enumerate(paraphrased_sentences):
            words = sentence.strip().split()
            word_objects = [
                {'word': w, 'type': 'none', 'synonyms': []}
                for w in words
            ]
            
            await socket_manager.emit_synonyms(
                self.socket_id,
                idx,
                word_objects,
                self.event_id,
            )
            await asyncio.sleep(0.01)
        
        await socket_manager.emit_end(self.socket_id, 'synonyms')
    
    def _split_sentences(self, text: str) -> list[str]:
        """Split text into sentences based on language."""
        sentences = re.split(self.sentence_separator, text)
        return [s.strip() for s in sentences if s.strip()]
    
    def _compute_tagging(
        self,
        original: str,
        paraphrased: str,
    ) -> list[dict]:
        """Compute word-level tagging between original and paraphrased.
        
        Uses SequenceMatcher to identify changes.
        """
        orig_words = original.split()
        para_words = paraphrased.split()
        
        matcher = SequenceMatcher(None, orig_words, para_words)
        
        tagged = []
        
        for tag, i1, i2, j1, j2 in matcher.get_opcodes():
            if tag == 'equal':
                for w in para_words[j1:j2]:
                    tagged.append({
                        'word': w,
                        'type': 'none',
                        'synonyms': [],
                    })
            elif tag == 'replace':
                for w in para_words[j1:j2]:
                    tagged.append({
                        'word': w,
                        'type': 'replace',
                        'synonyms': [],
                    })
            elif tag == 'insert':
                for w in para_words[j1:j2]:
                    tagged.append({
                        'word': w,
                        'type': 'insert',
                        'synonyms': [],
                    })
        
        return tagged
    
    async def process_full_response(self, paraphrased_text: str):
        """Process and emit all streams for a paraphrase response.
        
        Emits plain text, tagging, and synonyms in sequence.
        """
        logger.info(
            "stream_processing_start",
            socket_id=self.socket_id,
            event_id=self.event_id,
            text_length=len(paraphrased_text),
        )
        
        await self.stream_paraphrase(paraphrased_text)
        
        await asyncio.gather(
            self.emit_tagging(paraphrased_text),
            self.emit_synonyms(paraphrased_text),
        )
        
        logger.info(
            "stream_processing_complete",
            socket_id=self.socket_id,
            event_id=self.event_id,
        )
