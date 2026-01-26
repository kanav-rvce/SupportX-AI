"""
Amazon Comprehend Sentiment Analysis Service
Analyzes customer messages for sentiment and emotion to improve responses
"""

import boto3
import os
import json
from typing import Dict, Any, Optional, Tuple
from botocore.exceptions import ClientError, NoCredentialsError
import logging

# Configure logging
logging.basicConfig(level=logging.INFO)
logger = logging.getLogger(__name__)

class SentimentAnalyzer:
    def __init__(self):
        """Initialize Amazon Comprehend client"""
        self.comprehend = None
        self.is_available = False
        self.region = os.getenv('AWS_REGION', 'us-east-1')
        
        # Initialize AWS Comprehend
        self._initialize_comprehend()
    
    def _initialize_comprehend(self):
        """Initialize Amazon Comprehend service"""
        try:
            # Check for AWS credentials
            aws_access_key = os.getenv('AWS_ACCESS_KEY_ID')
            aws_secret_key = os.getenv('AWS_SECRET_ACCESS_KEY')
            
            if aws_access_key and aws_secret_key:
                # Use explicit credentials
                self.comprehend = boto3.client(
                    'comprehend',
                    region_name=self.region,
                    aws_access_key_id=aws_access_key,
                    aws_secret_access_key=aws_secret_key
                )
                logger.info("✅ Amazon Comprehend initialized with explicit credentials")
            else:
                # Try to use default credentials (IAM role, AWS CLI, etc.)
                self.comprehend = boto3.client('comprehend', region_name=self.region)
                logger.info("✅ Amazon Comprehend initialized with default credentials")
            
            # Test the connection
            self._test_connection()
            self.is_available = True
            
        except NoCredentialsError:
            logger.warning("⚠️ AWS credentials not found. Sentiment analysis disabled.")
            self.is_available = False
        except Exception as e:
            logger.error(f"❌ Failed to initialize Amazon Comprehend: {e}")
            self.is_available = False
    
    def _test_connection(self):
        """Test Amazon Comprehend connection with a simple request"""
        try:
            # Test with a simple sentiment analysis
            response = self.comprehend.detect_sentiment(
                Text="This is a test message.",
                LanguageCode='en'
            )
            logger.info("🧪 Amazon Comprehend connection test successful")
        except Exception as e:
            logger.error(f"❌ Amazon Comprehend connection test failed: {e}")
            raise
    
    def analyze_sentiment(self, text: str, language_code: str = 'en') -> Optional[Dict[str, Any]]:
        """
        Analyze sentiment of the given text using Amazon Comprehend
        
        Args:
            text (str): Text to analyze
            language_code (str): Language code (default: 'en')
            
        Returns:
            Dict containing sentiment analysis results or None if failed
        """
        if not self.is_available or not text.strip():
            return None
        
        try:
            # Truncate text if too long (Comprehend has a 5000 byte limit)
            if len(text.encode('utf-8')) > 5000:
                text = text[:4900] + "..."
            
            response = self.comprehend.detect_sentiment(
                Text=text,
                LanguageCode=language_code
            )
            
            # Extract and format results
            sentiment_result = {
                'sentiment': response['Sentiment'],
                'confidence_scores': response['SentimentScore'],
                'dominant_sentiment': response['Sentiment'],
                'positive_score': response['SentimentScore']['Positive'],
                'negative_score': response['SentimentScore']['Negative'],
                'neutral_score': response['SentimentScore']['Neutral'],
                'mixed_score': response['SentimentScore']['Mixed']
            }
            
            logger.info(f"📊 Sentiment analyzed: {sentiment_result['sentiment']} (confidence: {max(sentiment_result['confidence_scores'].values()):.2f})")
            return sentiment_result
            
        except ClientError as e:
            logger.error(f"❌ AWS Comprehend API error: {e}")
            return None
        except Exception as e:
            logger.error(f"❌ Sentiment analysis error: {e}")
            return None
    
    def detect_key_phrases(self, text: str, language_code: str = 'en') -> Optional[list]:
        """
        Extract key phrases from text using Amazon Comprehend
        
        Args:
            text (str): Text to analyze
            language_code (str): Language code (default: 'en')
            
        Returns:
            List of key phrases or None if failed
        """
        if not self.is_available or not text.strip():
            return None
        
        try:
            # Truncate text if too long
            if len(text.encode('utf-8')) > 5000:
                text = text[:4900] + "..."
            
            response = self.comprehend.detect_key_phrases(
                Text=text,
                LanguageCode=language_code
            )
            
            key_phrases = [
                {
                    'text': phrase['Text'],
                    'score': phrase['Score']
                }
                for phrase in response['KeyPhrases']
                if phrase['Score'] > 0.5  # Only include high-confidence phrases
            ]
            
            logger.info(f"🔑 Key phrases detected: {len(key_phrases)} phrases")
            return key_phrases
            
        except Exception as e:
            logger.error(f"❌ Key phrase detection error: {e}")
            return None
    
    def get_sentiment_emoji(self, sentiment: str) -> str:
        """Get emoji representation of sentiment"""
        emoji_map = {
            'POSITIVE': '😊',
            'NEGATIVE': '😞',
            'NEUTRAL': '😐',
            'MIXED': '🤔'
        }
        return emoji_map.get(sentiment, '😐')
    
    def get_sentiment_description(self, sentiment: str, confidence: float) -> str:
        """Get human-readable sentiment description"""
        descriptions = {
            'POSITIVE': f"Customer seems happy and satisfied (confidence: {confidence:.1%})",
            'NEGATIVE': f"Customer appears frustrated or unhappy (confidence: {confidence:.1%})",
            'NEUTRAL': f"Customer has a neutral tone (confidence: {confidence:.1%})",
            'MIXED': f"Customer has mixed emotions (confidence: {confidence:.1%})"
        }
        return descriptions.get(sentiment, f"Sentiment unclear (confidence: {confidence:.1%})")
    
    def should_escalate(self, sentiment_result: Dict[str, Any]) -> bool:
        """
        Determine if the conversation should be escalated based on sentiment
        
        Args:
            sentiment_result: Result from analyze_sentiment()
            
        Returns:
            bool: True if should escalate to human agent
        """
        if not sentiment_result:
            return False
        
        sentiment = sentiment_result['sentiment']
        negative_score = sentiment_result['negative_score']
        
        # Escalate if very negative sentiment with high confidence
        if sentiment == 'NEGATIVE' and negative_score > 0.8:
            return True
        
        # Escalate if mixed sentiment with high negative component
        if sentiment == 'MIXED' and negative_score > 0.6:
            return True
        
        return False
    
    def get_response_tone_adjustment(self, sentiment_result: Dict[str, Any]) -> str:
        """
        Get recommended tone adjustment for bot response based on customer sentiment
        
        Args:
            sentiment_result: Result from analyze_sentiment()
            
        Returns:
            str: Tone adjustment recommendation
        """
        if not sentiment_result:
            return "neutral"
        
        sentiment = sentiment_result['sentiment']
        confidence = max(sentiment_result['confidence_scores'].values())
        
        if sentiment == 'NEGATIVE' and confidence > 0.7:
            return "empathetic"  # Use more empathetic, apologetic tone
        elif sentiment == 'POSITIVE' and confidence > 0.7:
            return "enthusiastic"  # Match their positive energy
        elif sentiment == 'MIXED':
            return "careful"  # Be more careful and clarifying
        else:
            return "neutral"  # Standard professional tone
    
    def analyze_customer_message(self, message: str) -> Dict[str, Any]:
        """
        Comprehensive analysis of customer message including sentiment and key phrases
        
        Args:
            message (str): Customer message to analyze
            
        Returns:
            Dict containing complete analysis results
        """
        analysis = {
            'message': message,
            'sentiment': None,
            'key_phrases': None,
            'should_escalate': False,
            'tone_adjustment': 'neutral',
            'analysis_available': self.is_available
        }
        
        if not self.is_available:
            logger.warning("⚠️ Sentiment analysis not available - using fallback")
            return analysis
        
        # Analyze sentiment
        sentiment_result = self.analyze_sentiment(message)
        if sentiment_result:
            analysis['sentiment'] = sentiment_result
            analysis['should_escalate'] = self.should_escalate(sentiment_result)
            analysis['tone_adjustment'] = self.get_response_tone_adjustment(sentiment_result)
        
        # Extract key phrases
        key_phrases = self.detect_key_phrases(message)
        if key_phrases:
            analysis['key_phrases'] = key_phrases
        
        return analysis

# Global instance
sentiment_analyzer = SentimentAnalyzer()

# Convenience functions for easy import
def analyze_message_sentiment(message: str) -> Dict[str, Any]:
    """Analyze sentiment of a customer message"""
    return sentiment_analyzer.analyze_customer_message(message)

def is_sentiment_available() -> bool:
    """Check if sentiment analysis is available"""
    return sentiment_analyzer.is_available

def get_sentiment_status() -> Dict[str, Any]:
    """Get sentiment analysis service status"""
    return {
        'available': sentiment_analyzer.is_available,
        'region': sentiment_analyzer.region,
        'service': 'Amazon Comprehend'
    }