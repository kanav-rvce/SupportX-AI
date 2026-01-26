#!/usr/bin/env python3
"""
Test script to demonstrate integrated sentiment analysis
"""

from services.local_sentiment import analyze_local_sentiment

def test_sentiment_examples():
    """Test sentiment analysis with various examples"""
    
    test_messages = [
        # Positive examples
        "Thank you so much! The delivery was amazing and I'm really happy!",
        "Great service! I love shopping at RVCE campus store.",
        "The product quality is excellent and delivery was fast.",
        
        # Negative examples  
        "This is terrible! My order is 3 days late and I'm extremely frustrated!",
        "I want a full refund immediately! This service is awful!",
        "Completely disappointed with the delayed delivery and poor quality.",
        
        # Neutral examples
        "Hi, I need to check the status of my order ORD54582.",
        "Can you help me track my delivery?",
        "What are the available payment options?",
        
        # Mixed examples
        "The product quality is good but I'm concerned about the delivery delay.",
        "I like the website but the checkout process was confusing.",
        "Happy with the product but disappointed with customer service."
    ]
    
    print("🧠 SENTIMENT ANALYSIS INTEGRATION TEST")
    print("=" * 50)
    
    for i, message in enumerate(test_messages, 1):
        print(f"\n{i}. Testing: \"{message}\"")
        
        # Analyze sentiment
        result = analyze_local_sentiment(message)
        
        if result['sentiment']:
            sentiment_data = result['sentiment']
            sentiment = sentiment_data['sentiment']
            confidence = max(sentiment_data['confidence_scores'].values())
            
            # Get emoji
            emojis = {'POSITIVE': '😊', 'NEGATIVE': '😞', 'NEUTRAL': '😐', 'MIXED': '🤔'}
            emoji = emojis.get(sentiment, '😐')
            
            print(f"   📊 Sentiment: {sentiment} {emoji}")
            print(f"   🎯 Confidence: {confidence:.1%}")
            print(f"   🔧 Tone Adjustment: {result['tone_adjustment']}")
            
            if result['should_escalate']:
                print(f"   🚨 ESCALATION RECOMMENDED - High priority!")
            
            # Show confidence breakdown
            scores = sentiment_data['confidence_scores']
            print(f"   📈 Breakdown: Pos:{scores['Positive']:.1%} Neg:{scores['Negative']:.1%} Neu:{scores['Neutral']:.1%} Mix:{scores['Mixed']:.1%}")
        
        print("-" * 40)

if __name__ == "__main__":
    test_sentiment_examples()