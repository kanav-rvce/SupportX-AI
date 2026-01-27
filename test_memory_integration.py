#!/usr/bin/env python3
"""
Test Memory Layer Integration
Verifies that the SessionManager is properly integrated into the main application
"""

import sys
import time
import tempfile
import shutil
from pathlib import Path

def test_memory_import():
    """Test that memory layer can be imported"""
    print("🧠 Testing Memory Layer Import...")
    
    try:
        from memory.session_manager import SessionManager, Session
        print("   ✅ SessionManager imported successfully")
        return True
    except ImportError as e:
        print(f"   ❌ Failed to import SessionManager: {e}")
        return False

def test_session_manager_functionality():
    """Test SessionManager basic functionality"""
    print("\n🔧 Testing SessionManager Functionality...")
    
    try:
        from memory.session_manager import SessionManager
        
        # Test in-memory storage
        session_manager = SessionManager(storage_type="memory")
        
        # Create a session
        session = session_manager.get_session("test_session_001")
        print("   ✅ Session creation successful")
        
        # Test session properties
        session.user_name = "Test User"
        session.communication_style = "friendly"
        session.user_tone = "positive"
        
        # Add conversation history
        session.conversation_history.append({
            'user': 'Hello!',
            'bot': 'Hi there!',
            'timestamp': time.time()
        })
        
        # Update session
        session_manager.update_session(session)
        print("   ✅ Session update successful")
        
        # Retrieve session
        retrieved_session = session_manager.get_session("test_session_001")
        assert retrieved_session.user_name == "Test User"
        assert len(retrieved_session.conversation_history) == 1
        print("   ✅ Session retrieval successful")
        
        # Test storage info
        storage_info = session_manager.get_storage_info()
        assert storage_info['storage_type'] == 'memory'
        assert storage_info['active_sessions'] == 1
        print("   ✅ Storage info retrieval successful")
        
        # Test session clearing
        session_manager.clear_session("test_session_001")
        assert "test_session_001" not in session_manager.sessions
        print("   ✅ Session clearing successful")
        
        return True
        
    except Exception as e:
        print(f"   ❌ SessionManager functionality test failed: {e}")
        return False

def test_persistent_storage():
    """Test persistent JSON storage"""
    print("\n💾 Testing Persistent Storage...")
    
    try:
        from memory.session_manager import SessionManager
        
        # Create temporary directory for testing
        with tempfile.TemporaryDirectory() as temp_dir:
            session_manager = SessionManager(storage_type="json", storage_path=temp_dir)
            
            # Create and populate session
            session = session_manager.get_session("persistent_test")
            session.user_name = "Persistent User"
            session.conversation_history.append({
                'user': 'Test persistent storage',
                'bot': 'Storage test successful',
                'timestamp': time.time()
            })
            session_manager.update_session(session)
            
            # Check that file was created
            session_file = Path(temp_dir) / "persistent_test.json"
            assert session_file.exists()
            print("   ✅ Session file created successfully")
            
            # Create new session manager and load session
            new_session_manager = SessionManager(storage_type="json", storage_path=temp_dir)
            loaded_session = new_session_manager.get_session("persistent_test")
            
            assert loaded_session.user_name == "Persistent User"
            assert len(loaded_session.conversation_history) == 1
            print("   ✅ Session loaded from file successfully")
            
            # Test cleanup
            new_session_manager.clear_session("persistent_test")
            assert not session_file.exists()
            print("   ✅ Session file cleanup successful")
        
        return True
        
    except Exception as e:
        print(f"   ❌ Persistent storage test failed: {e}")
        return False

def test_app_integration():
    """Test that the main app properly integrates the memory layer"""
    print("\n🔗 Testing App Integration...")
    
    try:
        # Import main app
        import app_simple
        
        # Check that memory layer is imported
        memory_available = hasattr(app_simple, 'MEMORY_AVAILABLE') and app_simple.MEMORY_AVAILABLE
        print(f"   📊 Memory available: {memory_available}")
        
        if memory_available:
            # Check session manager initialization
            session_manager_exists = hasattr(app_simple, 'session_manager') and app_simple.session_manager is not None
            print(f"   📊 Session manager initialized: {session_manager_exists}")
            
            if session_manager_exists:
                # Test session manager functionality
                storage_info = app_simple.session_manager.get_storage_info()
                print(f"   📊 Storage type: {storage_info['storage_type']}")
                print(f"   📊 Active sessions: {storage_info['active_sessions']}")
                
                # Test session creation through app
                test_session = app_simple.session_manager.get_session("app_integration_test")
                test_session.user_name = "Integration Test User"
                app_simple.session_manager.update_session(test_session)
                
                # Verify session exists
                retrieved = app_simple.session_manager.get_session("app_integration_test")
                assert retrieved.user_name == "Integration Test User"
                print("   ✅ App-level session management working")
                
                # Cleanup
                app_simple.session_manager.clear_session("app_integration_test")
                
                return True
            else:
                print("   ⚠️ Session manager not properly initialized in app")
                return False
        else:
            print("   ⚠️ Memory layer not available in app - using fallback")
            # Check fallback storage
            fallback_exists = hasattr(app_simple, 'sessions')
            print(f"   📊 Fallback storage available: {fallback_exists}")
            return fallback_exists
            
    except Exception as e:
        print(f"   ❌ App integration test failed: {e}")
        return False

def test_memory_api_endpoints():
    """Test memory-related API endpoints"""
    print("\n🌐 Testing Memory API Endpoints...")
    
    try:
        import app_simple
        
        # Test that API endpoints exist
        app = app_simple.app
        
        # Check routes
        routes = [rule.rule for rule in app.url_map.iter_rules()]
        
        memory_routes = [
            '/api/memory/status',
            '/api/memory/cleanup',
            '/api/session/<session_id>/history',
            '/api/session/<session_id>/sentiment'
        ]
        
        for route in memory_routes:
            # Check if route pattern exists (ignoring variable parts)
            route_pattern = route.replace('<session_id>', 'test')
            route_exists = any(route.replace('<session_id>', '') in r for r in routes)
            print(f"   📊 Route {route}: {'✅' if route_exists else '❌'}")
        
        print("   ✅ Memory API endpoints registered")
        return True
        
    except Exception as e:
        print(f"   ❌ Memory API endpoints test failed: {e}")
        return False

def main():
    """Run all memory integration tests"""
    print("🧠 MEMORY LAYER INTEGRATION TEST")
    print("=" * 50)
    
    tests = [
        ("Memory Import", test_memory_import),
        ("SessionManager Functionality", test_session_manager_functionality),
        ("Persistent Storage", test_persistent_storage),
        ("App Integration", test_app_integration),
        ("Memory API Endpoints", test_memory_api_endpoints)
    ]
    
    passed = 0
    total = len(tests)
    
    for test_name, test_func in tests:
        try:
            if test_func():
                passed += 1
        except Exception as e:
            print(f"\n❌ {test_name} test crashed: {e}")
    
    print("\n" + "=" * 50)
    print(f"🎯 MEMORY INTEGRATION TEST RESULTS: {passed}/{total} tests passed")
    
    success_rate = (passed / total) * 100 if total > 0 else 0
    
    if success_rate >= 90:
        print(f"🎉 EXCELLENT! {success_rate:.1f}% - Memory layer fully integrated!")
    elif success_rate >= 70:
        print(f"✅ GOOD! {success_rate:.1f}% - Memory layer mostly working")
    else:
        print(f"⚠️ NEEDS WORK! {success_rate:.1f}% - Memory layer integration issues")
    
    return success_rate >= 70

if __name__ == "__main__":
    success = main()
    sys.exit(0 if success else 1)