#!/usr/bin/env python3
"""
Vercel deployment test for RVCE Campus Store
Tests API endpoints and functionality
"""

import json
import sys
from pathlib import Path

def test_vercel_files():
    """Test that all Vercel files exist"""
    print("🔍 Checking Vercel deployment files...")
    
    required_files = [
        'vercel.json',
        'app_vercel.py',
        'requirements.txt',
        'static/ecommerce_vercel.js',
        'templates/ecommerce_vercel.html'
    ]
    
    missing_files = []
    for file in required_files:
        if not Path(file).exists():
            missing_files.append(file)
        else:
            print(f"  ✅ {file}")
    
    if missing_files:
        print(f"  ❌ Missing files: {', '.join(missing_files)}")
        return False
    
    print("  🎉 All Vercel files present!")
    return True

def test_vercel_config():
    """Test Vercel configuration"""
    print("\n📋 Testing Vercel configuration...")
    
    try:
        with open('vercel.json', 'r') as f:
            config = json.load(f)
        
        # Check required fields
        if 'builds' not in config:
            print("  ❌ Missing 'builds' in vercel.json")
            return False
        
        if 'routes' not in config:
            print("  ❌ Missing 'routes' in vercel.json")
            return False
        
        # Check build configuration
        builds = config['builds']
        if not any(build.get('src') == 'app_vercel.py' for build in builds):
            print("  ❌ app_vercel.py not found in builds")
            return False
        
        print("  ✅ Vercel configuration valid")
        return True
        
    except Exception as e:
        print(f"  ❌ Error reading vercel.json: {e}")
        return False

def test_app_import():
    """Test that the Vercel app can be imported"""
    print("\n🚀 Testing Vercel app import...")
    
    try:
        sys.path.insert(0, '.')
        from app_vercel import app
        
        print("  ✅ Vercel app imports successfully")
        
        # Test app configuration
        if app.config.get('SECRET_KEY'):
            print("  ✅ Secret key configured")
        else:
            print("  ⚠️  Secret key not set (will use default)")
        
        return True
        
    except Exception as e:
        print(f"  ❌ Failed to import Vercel app: {e}")
        return False

def test_api_routes():
    """Test API routes"""
    print("\n🌐 Testing API routes...")
    
    try:
        from app_vercel import app
        
        with app.test_client() as client:
            # Test health endpoint
            response = client.get('/health')
            if response.status_code == 200:
                data = response.get_json()
                if data.get('status') == 'healthy':
                    print("  ✅ Health endpoint working")
                else:
                    print("  ❌ Health endpoint returned wrong status")
                    return False
            else:
                print("  ❌ Health endpoint failed")
                return False
            
            # Test chat API
            response = client.post('/api/chat', 
                json={'message': 'Hello', 'session_id': 'test'})
            if response.status_code == 200:
                data = response.get_json()
                if 'message' in data:
                    print("  ✅ Chat API working")
                else:
                    print("  ❌ Chat API returned invalid response")
                    return False
            else:
                print("  ❌ Chat API failed")
                return False
            
            # Test main route
            response = client.get('/')
            if response.status_code == 200:
                print("  ✅ Main route working")
            else:
                print("  ❌ Main route failed")
                return False
        
        return True
        
    except Exception as e:
        print(f"  ❌ API route test failed: {e}")
        return False

def test_sentiment_analysis():
    """Test sentiment analysis"""
    print("\n🧠 Testing sentiment analysis...")
    
    try:
        from services.local_sentiment import analyze_local_sentiment
        
        # Test positive sentiment
        result = analyze_local_sentiment("Thank you so much!")
        if result.get('sentiment', {}).get('sentiment') == 'POSITIVE':
            print("  ✅ Positive sentiment detection working")
        else:
            print("  ❌ Positive sentiment detection failed")
            return False
        
        # Test negative sentiment
        result = analyze_local_sentiment("This is terrible!")
        if result.get('sentiment', {}).get('sentiment') == 'NEGATIVE':
            print("  ✅ Negative sentiment detection working")
        else:
            print("  ❌ Negative sentiment detection failed")
            return False
        
        print("  🎉 Sentiment analysis ready for Vercel!")
        return True
        
    except Exception as e:
        print(f"  ❌ Sentiment analysis test failed: {e}")
        return False

def main():
    """Run all Vercel tests"""
    print("🧪 RVCE Campus Store - Vercel Deployment Test")
    print("=" * 50)
    
    tests = [
        ("Vercel Files", test_vercel_files),
        ("Vercel Config", test_vercel_config),
        ("App Import", test_app_import),
        ("API Routes", test_api_routes),
        ("Sentiment Analysis", test_sentiment_analysis)
    ]
    
    passed = 0
    total = len(tests)
    
    for test_name, test_func in tests:
        try:
            if test_func():
                passed += 1
            else:
                print(f"\n❌ {test_name} test failed!")
        except Exception as e:
            print(f"\n💥 {test_name} test crashed: {e}")
    
    print("\n" + "=" * 50)
    print(f"📊 Test Results: {passed}/{total} tests passed")
    
    if passed == total:
        print("🎉 ALL TESTS PASSED! Your app is ready for Vercel deployment!")
        print("\n🚀 Next steps:")
        print("1. Run: ./deploy_vercel.sh")
        print("2. Login to Vercel (free account)")
        print("3. Your app will be live globally in ~2 minutes!")
        print("\n🌟 Vercel advantages:")
        print("  ⚡ Lightning-fast global CDN")
        print("  🔒 Automatic HTTPS")
        print("  📱 Mobile-optimized")
        print("  🚀 Serverless auto-scaling")
        print("  💰 Free tier available")
        return True
    else:
        print("❌ Some tests failed. Please fix the issues before deploying.")
        return False

if __name__ == "__main__":
    success = main()
    sys.exit(0 if success else 1)