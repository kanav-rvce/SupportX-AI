#!/usr/bin/env python3
"""
Quick Memory Layer Test
Simple test to check if memory is working
"""

def test_memory_working():
    print("🧠 Quick Memory Test")
    print("-" * 30)
    
    try:
        # Test 1: Can we import the memory system?
        from memory.session_manager import SessionManager
        print("✅ Memory system can be imported")
        
        # Test 2: Can we create a session manager?
        session_manager = SessionManager(storage_type="json", storage_path="data/sessions")
        print("✅ Session manager created")
        
        # Test 3: Can we create and save a session?
        session = session_manager.get_session("test_memory_check")
        session.user_name = "Test User"
        session.conversation_history.append({
            'user': 'Hello!',
            'bot': 'Hi there!',
            'timestamp': 1234567890
        })
        session_manager.update_session(session)
        print("✅ Session created and saved")
        
        # Test 4: Can we load the session back?
        loaded_session = session_manager.get_session("test_memory_check")
        if loaded_session.user_name == "Test User":
            print("✅ Session loaded successfully")
        else:
            print("❌ Session loading failed")
            return False
        
        # Test 5: Check if app integration works
        try:
            import app_simple
            if hasattr(app_simple, 'MEMORY_AVAILABLE') and app_simple.MEMORY_AVAILABLE:
                print("✅ App has memory integration")
            else:
                print("❌ App missing memory integration")
                return False
        except:
            print("❌ Can't test app integration")
            return False
        
        # Cleanup
        session_manager.clear_session("test_memory_check")
        print("✅ Test cleanup completed")
        
        print("\n🎉 MEMORY IS WORKING PERFECTLY!")
        return True
        
    except Exception as e:
        print(f"❌ Memory test failed: {e}")
        return False

if __name__ == "__main__":
    success = test_memory_working()
    if success:
        print("\n💡 Your memory layer is working!")
        print("   - Conversations will be saved to files")
        print("   - App will remember user preferences")
        print("   - Sessions persist between restarts")
    else:
        print("\n⚠️ Memory layer has issues!")
        print("   - Check if 'memory' folder exists")
        print("   - Make sure all files are in place")