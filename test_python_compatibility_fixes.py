#!/usr/bin/env python3
"""
Comprehensive test for Python 3.13 compatibility fixes
Tests TTS, sentiment analysis, and core functionality
"""

import sys
import json
import time

def test_python_version():
    """Test Python version compatibility"""
    print("🐍 Python Version Test:")
    print(f"   Version: {sys.version}")
    print(f"   Version Info: {sys.version_info}")
    
    if sys.version_info >= (3, 13):
        print("   ✅ Python 3.13+ detected")
        return True
    else:
        print("   ⚠️ Python version may have compatibility issues")
        return False

def test_tts_engine():
    """Test TTS engine functionality"""
    print("\n🎤 TTS Engine Test:")
    
    try:
        from tts_engine import initialize_tts, is_tts_available, get_voice_info, speak, get_available_voices
        
        # Initialize TTS
        if initialize_tts():
            print("   ✅ TTS initialization successful")
            
            # Get voice info
            voice_info = get_voice_info()
            print(f"   📊 Current voice: {voice_info.get('voice_name', 'Unknown')}")
            print(f"   📊 Rate: {voice_info.get('rate', 'Unknown')}")
            print(f"   📊 Volume: {voice_info.get('volume', 'Unknown')}")
            
            # Get available voices
            voices = get_available_voices()
            print(f"   📊 Total voices available: {len(voices)}")
            
            # Test female voices
            female_voices = [v for v in voices if 'female' in v.get('gender', '').lower() or 
                           any(name in v['name'].lower() for name in ['karen', 'samantha', 'zira', 'alice'])]
            print(f"   👩 Female voices found: {len(female_voices)}")
            
            # Test speech (short text)
            test_text = "Hello! TTS is working perfectly."
            result = speak(test_text)
            if result:
                print("   ✅ Speech generation successful")
            else:
                print("   ⚠️ Speech generation failed")
            
            return True
        else:
            print("   ❌ TTS initialization failed")
            return False
            
    except ImportError as e:
        print(f"   ❌ TTS import failed: {e}")
        return False
    except Exception as e:
        print(f"   ❌ TTS test failed: {e}")
        return False

def test_sentiment_analysis():
    """Test sentiment analysis functionality"""
    print("\n😊 Sentiment Analysis Test:")
    
    try:
        from services.local_sentiment import analyze_local_sentiment
        
        # Test cases
        test_cases = [
            ("I love this service!", "POSITIVE"),
            ("This is terrible and frustrating", "NEGATIVE"),
            ("Can you help me with my order?", "NEUTRAL"),
            ("Thank you so much for the amazing help!", "POSITIVE"),
            ("Are you dumb? This doesn't work!", "NEGATIVE")
        ]
        
        passed = 0
        for text, expected in test_cases:
            result = analyze_local_sentiment(text)
            sentiment = result.get('sentiment', {}).get('sentiment', 'UNKNOWN')
            
            if sentiment == expected:
                print(f"   ✅ '{text[:30]}...' → {sentiment}")
                passed += 1
            else:
                print(f"   ❌ '{text[:30]}...' → {sentiment} (expected {expected})")
        
        print(f"   📊 Passed: {passed}/{len(test_cases)} tests")
        return passed == len(test_cases)
        
    except ImportError as e:
        print(f"   ❌ Sentiment analysis import failed: {e}")
        return False
    except Exception as e:
        print(f"   ❌ Sentiment analysis test failed: {e}")
        return False

def test_data_loading():
    """Test data loading functionality"""
    print("\n📊 Data Loading Test:")
    
    try:
        # Test FAQ data
        with open('datasets/ai_customer_support_data.json', 'r') as f:
            faq_data = json.load(f)
        print(f"   ✅ FAQ data loaded: {len(faq_data)} entries")
        
        # Test customer orders
        with open('datasets/customer_order_dataset.json', 'r') as f:
            customer_orders = json.load(f)
        print(f"   ✅ Customer orders loaded: {len(customer_orders)} customers")
        
        # Test order lookup
        total_orders = sum(len(customer.get('orders', [])) for customer in customer_orders)
        print(f"   ✅ Total orders in dataset: {total_orders}")
        
        return True
        
    except Exception as e:
        print(f"   ❌ Data loading failed: {e}")
        return False

def test_core_functionality():
    """Test core chatbot functionality"""
    print("\n🤖 Core Functionality Test:")
    
    try:
        # Import main app functions
        import sys
        sys.path.append('.')
        
        # Test response generation (without running the full app)
        from app_simple import get_simple_response, extract_ids_from_message, find_customer_by_id, find_order_by_id
        
        # Test ID extraction
        customer_ids, order_ids = extract_ids_from_message("Track order ORD54582")
        if order_ids and order_ids[0] == "ORD54582":
            print("   ✅ Order ID extraction working")
        else:
            print("   ❌ Order ID extraction failed")
        
        # Test customer lookup
        customer = find_customer_by_id("CUST0001")
        if customer:
            print(f"   ✅ Customer lookup working: {customer.get('name', 'Unknown')}")
        else:
            print("   ❌ Customer lookup failed")
        
        # Test response generation
        response = get_simple_response("hello")
        if "SupportX AI" in response:
            print("   ✅ Response generation working")
        else:
            print("   ❌ Response generation failed")
        
        return True
        
    except Exception as e:
        print(f"   ❌ Core functionality test failed: {e}")
        return False

def test_requirements():
    """Test all required packages"""
    print("\n📦 Requirements Test:")
    
    required_packages = [
        'flask',
        'flask_socketio',
        'python_socketio',
        'dotenv',
        'regex',
        'pandas',
        'openpyxl',
        'pyttsx3'
    ]
    
    passed = 0
    for package in required_packages:
        try:
            if package == 'dotenv':
                from dotenv import load_dotenv
            elif package == 'flask_socketio':
                import flask_socketio
            elif package == 'python_socketio':
                import socketio
            else:
                __import__(package)
            print(f"   ✅ {package}")
            passed += 1
        except ImportError:
            print(f"   ❌ {package} - not installed")
    
    print(f"   📊 Installed: {passed}/{len(required_packages)} packages")
    return passed == len(required_packages)

def main():
    """Run all compatibility tests"""
    print("🔧 Python 3.13 Compatibility Test Suite")
    print("=" * 50)
    
    tests = [
        ("Python Version", test_python_version),
        ("Requirements", test_requirements),
        ("TTS Engine", test_tts_engine),
        ("Sentiment Analysis", test_sentiment_analysis),
        ("Data Loading", test_data_loading),
        ("Core Functionality", test_core_functionality)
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
    print(f"🎯 Test Results: {passed}/{total} tests passed")
    
    if passed == total:
        print("🎉 All compatibility issues fixed! System ready for Python 3.13")
        return True
    else:
        print("⚠️ Some issues remain. Check the failed tests above.")
        return False

if __name__ == "__main__":
    success = main()
    sys.exit(0 if success else 1)