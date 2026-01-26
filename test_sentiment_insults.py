#!/usr/bin/env python3
"""
Test sentiment analysis with insults and rude language
"""

from services.local_sentiment import analyze_local_sentiment

def test_insult_detection():
    """Test various insults and rude language"""
    
    test_cases = [
        # Direct insults
        "are you dumb",
        "you are stupid", 
        "this is ridiculous",
        "what a joke",
        "you are useless",
        "are you an idiot",
        
        # Profanity
        "this is bullshit",
        "piece of crap",
        "damn this sucks",
        
        # Mild complaints that should be negative
        "this is silly",
        "you don't understand",
        "waste of time",
        "fed up with this",
        
        # Should be positive
        "thank you so much",
        "this is great",
        "love it",
        
        # Should be neutral
        "what is my order status",
        "can you help me",
        "track my order"
    ]
    
    print("🧪 Testing Sentiment Analysis for Insults and Rude Language\n")
    print("=" * 60)
    
    for message in test_cases:
        result = analyze_local_sentiment(message)
        sentiment_data = result.get('sentiment', {})
        sentiment = sentiment_data.get('sentiment', 'UNKNOWN')
        confidence = max(sentiment_data.get('confidence_scores', {}).values()) if sentiment_data.get('confidence_scores') else 0
        should_escalate = result.get('should_escalate', False)
        
        # Color coding for terminal output
        if sentiment == 'NEGATIVE':
            color = '\033[91m'  # Red
        elif sentiment == 'POSITIVE':
            color = '\033[92m'  # Green
        elif sentiment == 'MIXED':
            color = '\033[93m'  # Yellow
        else:
            color = '\033[94m'  # Blue
        reset = '\033[0m'
        
        escalation_flag = " 🚨 ESCALATE" if should_escalate else ""
        
        print(f"Message: '{message}'")
        print(f"Result:  {color}{sentiment}{reset} (confidence: {confidence:.2f}){escalation_flag}")
        print("-" * 60)

if __name__ == "__main__":
    test_insult_detection()