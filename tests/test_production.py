#!/usr/bin/env python3
"""
Production readiness test for RVCE Campus Store
Tests all critical components before deployment
"""

import os
import sys
import json
import requests
import time
from pathlib import Path

def test_files_exist():
    """Test that all required production files exist"""
    required_files = [
        'app_production.py',
        'requirements_production.txt',
        'gunicorn.conf.py',
        'Procfile',
        'runtime.txt',
        'Dockerfile',
        'docker-compose.yml',
        '.env.production',
        'deploy.sh'
    ]
    
    print("🔍 Checking required files...")
    missing_files = []
    
    for file in required_files:
        if not Path(file).exists():
            missing_files.append(file)
        else:
            print(f"  ✅ {file}")
    
    if missing_files:
        print(f"  ❌ Missing files: {', '.join(missing_files)}")
        return False
    
    print("  🎉 All required files present!")
    return True

def test_dependencies():
    """Test that production dependencies can be imported"""
    print("\n📦 Testing production dependencies...")
    
    try:
        import flask
        print(f"  ✅ Flask {flask.__version__}")
    except ImportError:
        print("  ❌ Flask not available")
        return False
    
    try:
        import flask_socketio
        print(f"  ✅ Flask-SocketIO available")
    except ImportError:
        print("  ❌ Flask-SocketIO not available")
        return False
    
    try:
        from services.local_sentiment import analyze_local_sentiment
        print("  ✅ Local sentiment analysis available")
    except ImportError:
        print("  ❌ Local sentiment analysis not available")
        return False
    
    print("  🎉 All dependencies available!")
    return True

def test_data_files():
    """Test that required data files exist"""
    print("\n📊 Checking data files...")
    
    data_files = [
        'datasets/ai_customer_support_data.json',
        'datasets/customer_order_dataset.json'
    ]
    
    for file in data_files:
        if Path(file).exists():
            try:
                with open(file, 'r') as f:
                    data = json.load(f)
                    print(f"  ✅ {file} ({len(data)} records)")
            except json.JSONDecodeError:
                print(f"  ❌ {file} (invalid JSON)")
                return False
        else:
            print(f"  ❌ {file} (missing)")
            return False
    
    print("  🎉 All data files valid!")
    return True

def test_production_app():
    """Test that production app can start"""
    print("\n🚀 Testing production app startup...")
    
    try:
        # Import the production app
        sys.path.insert(0, '.')
        from app_production import app, socketio
        
        print("  ✅ Production app imports successfully")
        
        # Test app configuration
        if app.config.get('SECRET_KEY'):
            print("  ✅ Secret key configured")
        else:
            print("  ⚠️  Secret key not set (will use default)")
        
        # Test routes exist
        with app.test_client() as client:
            response = client.get('/health')
            if response.status_code == 200:
                print("  ✅ Health check endpoint working")
            else:
                print("  ❌ Health check endpoint failed")
                return False
        
        print("  🎉 Production app ready!")
        return True
        
    except Exception as e:
        print(f"  ❌ Production app failed to start: {e}")
        return False

def test_sentiment_analysis():
    """Test sentiment analysis functionality"""
    print("\n🧠 Testing sentiment analysis...")
    
    try:
        from services.local_sentiment import analyze_local_sentiment
        
        # Test positive sentiment
        result = analyze_local_sentiment("Thank you so much! This is amazing!")
        if result.get('sentiment', {}).get('sentiment') == 'POSITIVE':
            print("  ✅ Positive sentiment detection working")
        else:
            print("  ❌ Positive sentiment detection failed")
            return False
        
        # Test negative sentiment
        result = analyze_local_sentiment("This is terrible! I'm very disappointed!")
        if result.get('sentiment', {}).get('sentiment') == 'NEGATIVE':
            print("  ✅ Negative sentiment detection working")
        else:
            print("  ❌ Negative sentiment detection failed")
            return False
        
        # Test escalation
        result = analyze_local_sentiment("You are stupid and useless!")
        if result.get('should_escalate'):
            print("  ✅ Escalation detection working")
        else:
            print("  ❌ Escalation detection failed")
            return False
        
        print("  🎉 Sentiment analysis fully functional!")
        return True
        
    except Exception as e:
        print(f"  ❌ Sentiment analysis test failed: {e}")
        return False

def test_deployment_readiness():
    """Test overall deployment readiness"""
    print("\n🌍 Testing deployment readiness...")
    
    # Check environment template
    if Path('.env.production').exists():
        print("  ✅ Environment template available")
    else:
        print("  ❌ Environment template missing")
        return False
    
    # Check deployment script
    if Path('deploy.sh').exists() and os.access('deploy.sh', os.X_OK):
        print("  ✅ Deployment script executable")
    else:
        print("  ❌ Deployment script not executable")
        return False
    
    # Check Docker setup
    if Path('Dockerfile').exists() and Path('docker-compose.yml').exists():
        print("  ✅ Docker configuration available")
    else:
        print("  ❌ Docker configuration incomplete")
        return False
    
    print("  🎉 Deployment ready!")
    return True

def main():
    """Run all production tests"""
    print("🧪 RVCE Campus Store - Production Readiness Test")
    print("=" * 50)
    
    tests = [
        ("Files", test_files_exist),
        ("Dependencies", test_dependencies),
        ("Data", test_data_files),
        ("App", test_production_app),
        ("Sentiment", test_sentiment_analysis),
        ("Deployment", test_deployment_readiness)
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
        print("🎉 ALL TESTS PASSED! Your app is ready for global deployment!")
        print("\n🚀 Next steps:")
        print("1. Run: ./deploy.sh")
        print("2. Choose your deployment platform")
        print("3. Follow the interactive setup")
        print("4. Your app will be live globally!")
        return True
    else:
        print("❌ Some tests failed. Please fix the issues before deploying.")
        return False

if __name__ == "__main__":
    success = main()
    sys.exit(0 if success else 1)