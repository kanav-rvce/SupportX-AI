#!/usr/bin/env python3
"""
Test the chat sentiment analysis integration
"""

import sys
import os
sys.path.append(os.path.dirname(os.path.abspath(__file__)))

from services.local_sentiment import analyze_local_sentiment

def test_message_processing():
    """Test how messages are processed with sentiment"""
    
    # Import the response functions
    from app_simple import get_simple_response, get_enhanced_response_with_sentiment
    
    test_message = "This is terrible! My order is 3 days late!"
    
    print("🧪 TESTING CHAT SENTIMENT INTEGRATION")
    print("=" * 50)
    print(f"📝 Test Message: '{test_message}'")
    print()
    
    # Step 1: Analyze sentiment
    print("Step 1: Analyzing sentiment...")
    sentiment_analysis = analyze_local_sentiment(test_message)
    
    if sentiment_analysis['sentiment']:
        sentiment_data = sentiment_analysis['sentiment']
        print(f"   📊 Sentiment: {sentiment_data['sentiment']}")
        print(f"   🎯 Confidence: {max(sentiment_data['confidence_scores'].values()):.1%}")
        print(f"   🚨 Should Escalate: {sentiment_analysis['should_escalate']}")
        print(f"   🔧 Tone Adjustment: {sentiment_analysis['tone_adjustment']}")
    
    print()
    
    # Step 2: Get basic response
    print("Step 2: Getting basic response...")
    basic_response = get_simple_response(test_message)
    print(f"   💬 Basic Response: {basic_response[:100]}...")
    
    print()
    
    # Step 3: Get sentiment-enhanced response
    print("Step 3: Getting sentiment-enhanced response...")
    enhanced_response = get_enhanced_response_with_sentiment(test_message, sentiment_analysis)
    print(f"   🎯 Enhanced Response: {enhanced_response[:150]}...")
    
    print()
    print("✅ Test completed successfully!")

if __name__ == "__main__":
    test_message_processing()