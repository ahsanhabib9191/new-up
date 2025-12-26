"""Sentiment analysis module for tone preservation in paraphrasing.

Uses LangExtract with Gemini 2.5 Flash to extract and compare emotional tone.
"""
import asyncio
from dataclasses import dataclass, field
from typing import Optional
import os

from utils.logger import get_logger

logger = get_logger(__name__)


@dataclass
class SentimentExtraction:
    """A sentiment/emotion extraction from text."""
    text: str
    sentiment: str  # positive, negative, neutral
    emotion: Optional[str] = None  # joy, sadness, anger, trust, fear, etc.
    intensity: float = 0.5  # 0-1 scale
    
    def to_dict(self) -> dict:
        return {
            "text": self.text,
            "sentiment": self.sentiment,
            "emotion": self.emotion,
            "intensity": self.intensity,
        }


@dataclass
class SentimentAnalysis:
    """Complete sentiment analysis of text."""
    extractions: list[SentimentExtraction] = field(default_factory=list)
    overall_sentiment: str = "neutral"
    overall_intensity: float = 0.5
    dominant_emotions: list[str] = field(default_factory=list)
    
    def to_dict(self) -> dict:
        return {
            "extractions": [e.to_dict() for e in self.extractions],
            "overall_sentiment": self.overall_sentiment,
            "overall_intensity": self.overall_intensity,
            "dominant_emotions": self.dominant_emotions,
        }


class SentimentAnalyzer:
    """Analyzes and compares sentiment between original and paraphrased text."""
    
    def __init__(self):
        self._langextract_available = False
        self._check_langextract()
    
    def _check_langextract(self):
        """Check if LangExtract is available."""
        try:
            import langextract
            self._langextract_available = bool(os.getenv("LANGEXTRACT_API_KEY"))
            logger.info("sentiment_analyzer_init", langextract_available=self._langextract_available)
        except ImportError:
            logger.warning("langextract_not_available_for_sentiment")
    
    async def analyze_sentiment(self, text: str) -> SentimentAnalysis:
        """Extract sentiment and emotions from text."""
        if self._langextract_available:
            return await self._analyze_with_langextract(text)
        return await self._analyze_with_keywords(text)
    
    async def _analyze_with_langextract(self, text: str) -> SentimentAnalysis:
        """Use LangExtract for sophisticated sentiment analysis."""
        import langextract as lx
        
        prompt = """
        Analyze the emotional tone and sentiment of this text.
        Extract:
        - Overall sentiment (positive/negative/neutral)
        - Emotion types (joy, sadness, anger, trust, fear, surprise, anticipation, disgust)
        - Intensity (0-1 scale)
        - Key sentiment-bearing phrases
        """
        
        examples = [
            lx.data.ExampleData(
                text="I absolutely love this! It makes me so happy!",
                extractions=[
                    lx.data.Extraction(
                        extraction_class="sentiment",
                        extraction_text="absolutely love",
                        attributes={"sentiment": "positive", "emotion": "joy", "intensity": 0.9}
                    ),
                    lx.data.Extraction(
                        extraction_class="sentiment",
                        extraction_text="so happy",
                        attributes={"sentiment": "positive", "emotion": "joy", "intensity": 0.85}
                    ),
                ]
            ),
            lx.data.ExampleData(
                text="This is frustrating and disappointing.",
                extractions=[
                    lx.data.Extraction(
                        extraction_class="sentiment",
                        extraction_text="frustrating",
                        attributes={"sentiment": "negative", "emotion": "anger", "intensity": 0.7}
                    ),
                    lx.data.Extraction(
                        extraction_class="sentiment",
                        extraction_text="disappointing",
                        attributes={"sentiment": "negative", "emotion": "sadness", "intensity": 0.6}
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
            
            return self._process_langextract_result(result)
        except Exception as e:
            logger.error("langextract_sentiment_error", error=str(e))
            return await self._analyze_with_keywords(text)
    
    def _process_langextract_result(self, result) -> SentimentAnalysis:
        """Process LangExtract result into SentimentAnalysis."""
        extractions = []
        sentiments = []
        emotions = []
        intensities = []
        
        for extraction in result.extractions:
            if extraction.extraction_class == "sentiment":
                attrs = extraction.attributes or {}
                sentiment_val = attrs.get("sentiment", "neutral")
                emotion_val = attrs.get("emotion")
                intensity_val = float(attrs.get("intensity", 0.5))
                
                extractions.append(SentimentExtraction(
                    text=extraction.extraction_text,
                    sentiment=sentiment_val,
                    emotion=emotion_val,
                    intensity=intensity_val,
                ))
                
                sentiments.append(sentiment_val)
                if emotion_val:
                    emotions.append(emotion_val)
                intensities.append(intensity_val)
        
        overall_sentiment = "neutral"
        if sentiments:
            positive_count = sentiments.count("positive")
            negative_count = sentiments.count("negative")
            
            if positive_count > negative_count:
                overall_sentiment = "positive"
            elif negative_count > positive_count:
                overall_sentiment = "negative"
        
        overall_intensity = sum(intensities) / len(intensities) if intensities else 0.5
        
        from collections import Counter
        emotion_counts = Counter(emotions)
        dominant = [e for e, _ in emotion_counts.most_common(3)]
        
        return SentimentAnalysis(
            extractions=extractions,
            overall_sentiment=overall_sentiment,
            overall_intensity=overall_intensity,
            dominant_emotions=dominant,
        )
    
    async def _analyze_with_keywords(self, text: str) -> SentimentAnalysis:
        """Fallback keyword-based sentiment analysis."""
        positive_words = {
            "love", "happy", "great", "excellent", "amazing", "wonderful", "fantastic",
            "good", "best", "joy", "delighted", "pleased", "excited", "grateful",
            "brilliant", "awesome", "perfect", "beautiful", "lovely", "incredible",
        }
        negative_words = {
            "hate", "sad", "bad", "terrible", "awful", "horrible", "disappointing",
            "worst", "angry", "frustrated", "upset", "annoyed", "disgusted", "afraid",
            "worried", "anxious", "miserable", "painful", "dreadful", "pathetic",
        }
        
        text_lower = text.lower()
        words = set(text_lower.split())
        
        positive_found = words & positive_words
        negative_found = words & negative_words
        
        extractions = []
        for word in positive_found:
            extractions.append(SentimentExtraction(
                text=word, sentiment="positive", emotion="joy", intensity=0.7
            ))
        for word in negative_found:
            extractions.append(SentimentExtraction(
                text=word, sentiment="negative", emotion="sadness", intensity=0.7
            ))
        
        if len(positive_found) > len(negative_found):
            overall = "positive"
        elif len(negative_found) > len(positive_found):
            overall = "negative"
        else:
            overall = "neutral"
        
        return SentimentAnalysis(
            extractions=extractions,
            overall_sentiment=overall,
            overall_intensity=0.7 if extractions else 0.5,
            dominant_emotions=list(set(e.emotion for e in extractions if e.emotion))[:3],
        )
    
    def calculate_sentiment_match(
        self,
        original: SentimentAnalysis,
        output: SentimentAnalysis,
    ) -> tuple[bool, float]:
        """
        Compare sentiment between original and output.
        Returns (preserved: bool, match_score: float)
        """
        if not original.extractions and not output.extractions:
            return True, 1.0
        
        if original.overall_sentiment != output.overall_sentiment:
            if original.overall_sentiment != "neutral" and output.overall_sentiment != "neutral":
                return False, 0.3
        
        orig_emotions = set(original.dominant_emotions)
        output_emotions = set(output.dominant_emotions)
        
        if orig_emotions and output_emotions:
            overlap = len(orig_emotions & output_emotions) / max(len(orig_emotions), 1)
        else:
            overlap = 1.0
        
        intensity_diff = abs(original.overall_intensity - output.overall_intensity)
        intensity_match = max(0, 1.0 - intensity_diff * 2)
        
        sentiment_match = 1.0 if original.overall_sentiment == output.overall_sentiment else 0.5
        
        score = (sentiment_match * 0.4) + (overlap * 0.4) + (intensity_match * 0.2)
        preserved = score >= 0.5
        
        return preserved, score
    
    async def check_sentiment_preserved(
        self,
        original_text: str,
        paraphrased_text: str,
    ) -> dict:
        """
        Check if sentiment is preserved between original and paraphrase.
        Returns detailed comparison.
        """
        original_sentiment, output_sentiment = await asyncio.gather(
            self.analyze_sentiment(original_text),
            self.analyze_sentiment(paraphrased_text),
        )
        
        preserved, match_score = self.calculate_sentiment_match(
            original_sentiment, output_sentiment
        )
        
        return {
            "preserved": preserved,
            "match_score": round(match_score, 3),
            "original": original_sentiment.to_dict(),
            "output": output_sentiment.to_dict(),
        }
    
    def get_sentiment_constraint_prompt(self, sentiment: SentimentAnalysis) -> str:
        """Generate prompt addition for sentiment preservation."""
        if not sentiment.extractions:
            return ""
        
        emotions_str = ", ".join(sentiment.dominant_emotions) if sentiment.dominant_emotions else "neutral"
        
        return f"""
SENTIMENT PRESERVATION:
- Original emotional tone: {sentiment.overall_sentiment} (intensity: {sentiment.overall_intensity:.1f})
- Key emotions: {emotions_str}
- Maintain the same emotional feeling in your paraphrase
"""


sentiment_analyzer = SentimentAnalyzer()
