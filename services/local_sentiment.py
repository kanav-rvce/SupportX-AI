"""
Local Sentiment Analysis - No AWS Required
Simple rule-based sentiment analysis for customer service
"""

import re
from typing import Dict, Any, Optional

class LocalSentimentAnalyzer:
    def __init__(self):
        """Initialize local sentiment analyzer with predefined patterns"""
        
        # Positive sentiment keywords and phrases
        self.positive_patterns = {
            'strong_positive': [
                'amazing', 'excellent', 'fantastic', 'wonderful', 'perfect', 'outstanding',
                'love it', 'love this', 'so happy', 'very happy', 'extremely happy',
                'thank you so much', 'thanks a lot', 'really appreciate', 'great job',
                'awesome', 'brilliant', 'superb', 'incredible', 'best ever'
            ],
            'positive': [
                'good', 'great', 'nice', 'happy', 'satisfied', 'pleased', 'glad',
                'thank you', 'thanks', 'appreciate', 'helpful', 'quick', 'fast',
                'easy', 'smooth', 'works well', 'no problem', 'all good'
            ]
        }
        
        # Negative sentiment keywords and phrases
        self.negative_patterns = {
            'strong_negative': [
                'terrible', 'horrible', 'awful', 'disgusting', 'hate', 'worst',
                'completely useless', 'total disaster', 'extremely disappointed',
                'absolutely terrible', 'never again', 'want refund immediately',
                'this is ridiculous', 'unacceptable', 'furious', 'outraged',
                # Insults and rude language
                'stupid', 'dumb', 'idiot', 'moron', 'useless', 'pathetic',
                'are you stupid', 'are you dumb', 'are you an idiot',
                'you are stupid', 'you are dumb', 'you are useless',
                'this is stupid', 'this is dumb', 'what a joke',
                'piece of crap', 'piece of shit', 'bullshit', 'crap',
                'scam', 'fraud', 'rip off', 'ripoff', 'waste of money',
                'go to hell', 'shut up', 'fuck', 'damn', 'shit'
            ],
            'negative': [
                'bad', 'poor', 'disappointed', 'frustrated', 'annoyed', 'upset',
                'problem', 'issue', 'wrong', 'error', 'broken', 'not working',
                'delayed', 'late', 'slow', 'difficult', 'confusing', 'unhappy',
                'concerned', 'worried', 'trouble', 'help', 'fix',
                # Mild insults and complaints
                'silly', 'ridiculous', 'nonsense', 'pointless', 'worthless',
                'lame', 'weak', 'sucks', 'blows', 'stinks', 'garbage',
                'trash', 'junk', 'cheap', 'crappy', 'lousy', 'mediocre',
                'incompetent', 'unprofessional', 'careless', 'irresponsible',
                'dont understand', 'not listening', 'not helping',
                'wasting my time', 'waste of time', 'fed up', 'sick of this'
            ]
        }
        
        # Neutral patterns (questions and help requests)
        self.neutral_patterns = [
            'can you help', 'could you help', 'please help', 'need help',
            'how do i', 'how can i', 'what is', 'where is', 'when will',
            'order status', 'track order', 'check order', 'my order',
            'customer service', 'support', 'assistance', 'information',
            'details about', 'tell me about', 'explain', 'clarify',
            'question about', 'inquiry', 'wondering', 'curious'
        ]
        
        # Escalation triggers (very negative)
        self.escalation_triggers = [
            'want refund', 'full refund', 'money back', 'cancel order', 'speak to manager',
            'file complaint', 'report this', 'legal action', 'never shopping again',
            'worst service', 'completely unacceptable', 'this is ridiculous'
        ]
    
    def analyze_sentiment(self, text: str) -> Dict[str, Any]:
        """
        Analyze sentiment of text using rule-based approach
        
        Args:
            text (str): Text to analyze
            
        Returns:
            Dict with sentiment analysis results
        """
        if not text or not text.strip():
            return self._create_neutral_result()
        
        text_lower = text.lower().strip()
        
        # Check for neutral patterns first (help requests, questions)
        neutral_score = self._count_patterns(text_lower, self.neutral_patterns)
        
        # If it's clearly a help request or question, lean towards neutral
        if neutral_score > 0:
            # Still check for strong negative language in help requests
            strong_negative_score = self._count_patterns(text_lower, self.negative_patterns['strong_negative'])
            if strong_negative_score > 0:
                # It's a frustrated help request
                sentiment = 'NEGATIVE'
                confidence = min(0.8, 0.6 + (strong_negative_score * 0.1))
            else:
                # It's a polite help request
                sentiment = 'NEUTRAL'
                confidence = 0.8
        else:
            # Count positive and negative indicators
            strong_positive_score = self._count_patterns(text_lower, self.positive_patterns['strong_positive']) * 2
            positive_score = self._count_patterns(text_lower, self.positive_patterns['positive'])
            strong_negative_score = self._count_patterns(text_lower, self.negative_patterns['strong_negative']) * 2
            negative_score = self._count_patterns(text_lower, self.negative_patterns['negative'])
            
            total_positive = strong_positive_score + positive_score
            total_negative = strong_negative_score + negative_score
            
            # Determine dominant sentiment
            if total_positive > total_negative and total_positive > 0:
                if strong_positive_score > 0:
                    sentiment = 'POSITIVE'
                    confidence = min(0.9, 0.6 + (total_positive * 0.1))
                else:
                    sentiment = 'POSITIVE'
                    confidence = min(0.8, 0.5 + (total_positive * 0.1))
            elif total_negative > total_positive and total_negative > 0:
                if strong_negative_score > 0:
                    sentiment = 'NEGATIVE'
                    confidence = min(0.95, 0.7 + (total_negative * 0.1))
                else:
                    sentiment = 'NEGATIVE'
                    confidence = min(0.8, 0.5 + (total_negative * 0.1))
            elif total_positive > 0 and total_negative > 0:
                sentiment = 'MIXED'
                confidence = 0.6
            else:
                sentiment = 'NEUTRAL'
                confidence = 0.7
        
        # Check for escalation triggers
        escalation_score = self._count_patterns(text_lower, self.escalation_triggers)
        should_escalate = escalation_score > 0 or (sentiment == 'NEGATIVE' and confidence > 0.8)
        
        # Create confidence scores
        if sentiment == 'POSITIVE':
            positive_conf = confidence
            negative_conf = max(0.1, 1 - confidence - 0.3)
            neutral_conf = max(0.1, 1 - confidence - 0.2)
            mixed_conf = max(0.05, 1 - confidence - 0.4)
        elif sentiment == 'NEGATIVE':
            negative_conf = confidence
            positive_conf = max(0.1, 1 - confidence - 0.3)
            neutral_conf = max(0.1, 1 - confidence - 0.2)
            mixed_conf = max(0.05, 1 - confidence - 0.4)
        elif sentiment == 'MIXED':
            mixed_conf = confidence
            positive_conf = max(0.2, (1 - confidence) / 3)
            negative_conf = max(0.2, (1 - confidence) / 3)
            neutral_conf = max(0.1, (1 - confidence) / 3)
        else:  # NEUTRAL
            neutral_conf = confidence
            positive_conf = max(0.1, (1 - confidence) / 3)
            negative_conf = max(0.1, (1 - confidence) / 3)
            mixed_conf = max(0.05, (1 - confidence) / 3)
        
        return {
            'sentiment': sentiment,
            'confidence_scores': {
                'Positive': positive_conf,
                'Negative': negative_conf,
                'Neutral': neutral_conf,
                'Mixed': mixed_conf
            },
            'dominant_sentiment': sentiment,
            'positive_score': positive_conf,
            'negative_score': negative_conf,
            'neutral_score': neutral_conf,
            'mixed_score': mixed_conf,
            'should_escalate': should_escalate,
            'escalation_triggers': escalation_score,
            'analysis_method': 'local_rules'
        }
    
    def _count_patterns(self, text: str, patterns: list) -> int:
        """Count how many patterns match in the text"""
        count = 0
        for pattern in patterns:
            if pattern in text:
                count += 1
        return count
    
    def _create_neutral_result(self) -> Dict[str, Any]:
        """Create a neutral sentiment result"""
        return {
            'sentiment': 'NEUTRAL',
            'confidence_scores': {
                'Positive': 0.25,
                'Negative': 0.25,
                'Neutral': 0.4,
                'Mixed': 0.1
            },
            'dominant_sentiment': 'NEUTRAL',
            'positive_score': 0.25,
            'negative_score': 0.25,
            'neutral_score': 0.4,
            'mixed_score': 0.1,
            'should_escalate': False,
            'escalation_triggers': 0,
            'analysis_method': 'local_rules'
        }
    
    def get_sentiment_emoji(self, sentiment: str) -> str:
        """Get emoji for sentiment"""
        emoji_map = {
            'POSITIVE': '😊',
            'NEGATIVE': '😞',
            'NEUTRAL': '😐',
            'MIXED': '🤔'
        }
        return emoji_map.get(sentiment, '😐')
    
    def get_response_tone(self, sentiment_result: Dict[str, Any]) -> str:
        """Get recommended response tone"""
        sentiment = sentiment_result.get('sentiment', 'NEUTRAL')
        should_escalate = sentiment_result.get('should_escalate', False)
        
        if should_escalate:
            return 'urgent_empathetic'
        elif sentiment == 'NEGATIVE':
            return 'empathetic'
        elif sentiment == 'POSITIVE':
            return 'enthusiastic'
        elif sentiment == 'MIXED':
            return 'careful'
        else:
            return 'neutral'

# Global instance
local_sentiment = LocalSentimentAnalyzer()

def analyze_local_sentiment(message: str) -> Dict[str, Any]:
    """Analyze sentiment using local rules"""
    sentiment_result = local_sentiment.analyze_sentiment(message)
    
    return {
        'message': message,
        'sentiment': sentiment_result,
        'should_escalate': sentiment_result.get('should_escalate', False),
        'tone_adjustment': local_sentiment.get_response_tone(sentiment_result),
        'analysis_available': True,
        'service': 'Local Rules-Based Analysis'
    }