#!/usr/bin/env python3
"""
Demo: Show Memory Layer Working
Creates a sample conversation and shows how it's saved
"""

import json
from memory.session_manager import SessionManager
import time

def demo_memory():
    print("🎭 MEMORY LAYER DEMO")
    print("=" * 40)
    
    # Create session manager
    session_manager = SessionManager(storage_type="json", storage_path="data/sessions")
    print("📁 Session manager created")
    
    # Create a demo conversation
    session = session_manager.get_session("demo_user_123")
    session.user_name = "John Doe"
    session.communication_style = "friendly"
    session.user_tone = "positive"
    
    # Add conversation history
    conversation = [
        {'user': 'Hello!', 'bot': 'Hi there! I\'m SupportX AI.', 'timestamp': time.time()},
        {'user': 'Track ORD54582', 'bot': 'Order Details for ORD54582: Groceries - In Transit', 'timestamp': time.time()},
        {'user': 'Thank you!', 'bot': 'You\'re welcome! Happy to help!', 'timestamp': time.time(), 'sentiment': 'POSITIVE'}
    ]
    
    session.conversation_history = conversation
    
    # Add sentiment history
    session.sentiment_history = [
        {'sentiment': 'NEUTRAL', 'confidence': 0.8, 'timestamp': time.time()},
        {'sentiment': 'NEUTRAL', 'confidence': 0.7, 'timestamp': time.time()},
        {'sentiment': 'POSITIVE', 'confidence': 0.9, 'timestamp': time.time()}
    ]
    
    # Save session
    session_manager.update_session(session)
    print("💾 Demo conversation saved")
    
    # Show what was saved
    print("\n📊 Session Information:")
    print(f"   User: {session.user_name}")
    print(f"   Style: {session.communication_style}")
    print(f"   Tone: {session.user_tone}")
    print(f"   Messages: {len(session.conversation_history)}")
    print(f"   Sentiment History: {len(session.sentiment_history)}")
    
    # Show the actual file
    import os
    session_file = f"data/sessions/demo_user_123.json"
    if os.path.exists(session_file):
        print(f"\n📄 Session saved to: {session_file}")
        with open(session_file, 'r') as f:
            data = json.load(f)
        print("📝 File contents preview:")
        print(f"   Session ID: {data['session_id']}")
        print(f"   User Name: {data['user_name']}")
        print(f"   Messages: {len(data['conversation_history'])}")
        print(f"   Created: {time.ctime(data['created_at'])}")
    
    # Test loading session
    print("\n🔄 Testing session reload...")
    new_session_manager = SessionManager(storage_type="json", storage_path="data/sessions")
    loaded_session = new_session_manager.get_session("demo_user_123")
    
    if loaded_session.user_name == "John Doe":
        print("✅ Session loaded successfully from file!")
        print(f"   Loaded {len(loaded_session.conversation_history)} messages")
        print(f"   User tone: {loaded_session.user_tone}")
    else:
        print("❌ Session loading failed")
    
    # Cleanup
    session_manager.clear_session("demo_user_123")
    print("\n🧹 Demo cleanup completed")
    
    print("\n🎉 MEMORY DEMO COMPLETE!")
    print("This is exactly what happens when users chat with your app!")

if __name__ == "__main__":
    demo_memory()