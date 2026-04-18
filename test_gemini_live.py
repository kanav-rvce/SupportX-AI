#!/usr/bin/env python3
"""
Quick test to verify Gemini LLM is working
"""

from agents.router_agent import RouterAgent
from memory.session_manager import SessionManager, Session

def test_gemini():
    print("🧪 Testing Gemini LLM Integration...")
    print("=" * 60)
    
    # Initialize
    router = RouterAgent()
    session_manager = SessionManager()
    session = session_manager.get_session("test_session")
    
    # Test cases
    test_messages = [
        "What is artificial intelligence?",
        "Explain machine learning in simple terms",
        "Track order ORD12345",
        "Show me laptops"
    ]
    
    for i, message in enumerate(test_messages, 1):
        print(f"\n📝 Test {i}: {message}")
        print("-" * 60)
        
        context = {
            'session_id': 'test_session',
            'session': session
        }
        
        response = router.process(message, session)
        print(f"🤖 Response: {response[:200]}...")
        print()
    
    print("=" * 60)
    print("✅ Gemini LLM test complete!")

if __name__ == "__main__":
    test_gemini()
