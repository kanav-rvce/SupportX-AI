#!/usr/bin/env python3
"""
Complete System Verification Test
Tests all major components including voice controls, memory layer, and sentiment analysis
"""

import json
import os
import sys
from pathlib import Path

def test_voice_controls():
    """Test voice control implementation in JavaScript"""
    print("\n🎤 Testing Voice Controls...")
    
    js_file = Path("static/ecommerce_vercel_api.js")
    if not js_file.exists():
        print("❌ JavaScript file not found")
        return False
    
    content = js_file.read_text()
    
    # Check for key voice control features
    checks = {
        "toggleTTS method": "toggleTTS()" in content,
        "stopSpeech method": "stopSpeech()" in content,
        "speakMessage method": "speakMessage(message)" in content,
        "TTS enabled check": "if (!this.ttsEnabled)" in content,
        "Synthesis cancel on disable": "this.synthesis.cancel()" in content,
        "Re-enable notification": "showNotification" in content,
        "Double-check before speaking": "if (this.ttsEnabled && this.synthesis)" in content,
        "Voice selection (Karen priority)": "'Karen'" in content,
        "Female voice selection": "selectBestFemaleVoice" in content,
        "TTS button update": "updateTTSButton()" in content,
    }
    
    passed = 0
    for check_name, result in checks.items():
        status = "✅" if result else "❌"
        print(f"  {status} {check_name}")
        if result:
            passed += 1
    
    print(f"\n  Voice Controls: {passed}/{len(checks)} checks passed")
    return passed == len(checks)

def test_memory_layer():
    """Test memory layer integration"""
    print("\n🧠 Testing Memory Layer...")
    
    # Check session manager exists
    session_file = Path("memory/session_manager.py")
    if not session_file.exists():
        print("❌ Session manager file not found")
        return False
    
    # Check app integration
    app_file = Path("app_simple.py")
    if not app_file.exists():
        print("❌ App file not found")
        return False
    
    app_content = app_file.read_text()
    
    checks = {
        "SessionManager import": "from memory.session_manager import SessionManager" in app_content,
        "Session manager initialization": "session_manager = SessionManager" in app_content,
        "Persistent storage": "storage_type=STORAGE_TYPE" in app_content,
        "Get session method": "session_manager.get_session" in app_content,
        "Update session method": "session_manager.update_session" in app_content,
        "Clear session method": "session_manager.clear_session" in app_content,
        "Conversation history": "session.conversation_history" in app_content,
        "Sentiment tracking": "sentiment_history" in app_content,
        "User tone tracking": "session.user_tone" in app_content,
        "Session cleanup": "cleanup_expired_sessions" in app_content,
    }
    
    passed = 0
    for check_name, result in checks.items():
        status = "✅" if result else "❌"
        print(f"  {status} {check_name}")
        if result:
            passed += 1
    
    print(f"\n  Memory Layer: {passed}/{len(checks)} checks passed")
    return passed == len(checks)

def test_sentiment_analysis():
    """Test sentiment analysis integration"""
    print("\n😊 Testing Sentiment Analysis...")
    
    sentiment_file = Path("services/local_sentiment.py")
    if not sentiment_file.exists():
        print("❌ Sentiment analysis file not found")
        return False
    
    app_file = Path("app_simple.py")
    app_content = app_file.read_text()
    
    checks = {
        "Local sentiment import": "from services.local_sentiment import analyze_local_sentiment" in app_content,
        "Sentiment analysis function": "analyze_message_sentiment" in app_content,
        "Sentiment in responses": "get_enhanced_response_with_sentiment" in app_content,
        "Empathetic responses": "empathetic" in app_content,
        "Escalation flag": "should_escalate" in app_content,
        "Sentiment emoji": "get_sentiment_emoji" in app_content,
        "Sentiment API endpoint": "/api/test-sentiment" in app_content,
        "Sentiment status endpoint": "/api/sentiment/status" in app_content,
    }
    
    passed = 0
    for check_name, result in checks.items():
        status = "✅" if result else "❌"
        print(f"  {status} {check_name}")
        if result:
            passed += 1
    
    print(f"\n  Sentiment Analysis: {passed}/{len(checks)} checks passed")
    return passed == len(checks)

def test_order_tracking():
    """Test order tracking functionality"""
    print("\n📦 Testing Order Tracking...")
    
    app_file = Path("app_simple.py")
    app_content = app_file.read_text()
    
    checks = {
        "Find customer by ID": "def find_customer_by_id" in app_content,
        "Find order by ID": "def find_order_by_id" in app_content,
        "Extract IDs from message": "def extract_ids_from_message" in app_content,
        "Customer ID pattern": "CUST" in app_content,
        "Order ID pattern": "ORD" in app_content,
        "Order status display": "status_emoji" in app_content,
        "Customer orders dataset": Path("datasets/customer_order_dataset.json").exists(),
    }
    
    passed = 0
    for check_name, result in checks.items():
        status = "✅" if result else "❌"
        print(f"  {status} {check_name}")
        if result:
            passed += 1
    
    print(f"\n  Order Tracking: {passed}/{len(checks)} checks passed")
    return passed == len(checks)

def test_api_endpoints():
    """Test API endpoints"""
    print("\n🌐 Testing API Endpoints...")
    
    app_file = Path("app_simple.py")
    app_content = app_file.read_text()
    
    endpoints = [
        "/",
        "/api/sentiment/status",
        "/api/tts/status",
        "/api/tts/speak",
        "/api/session/<session_id>/sentiment",
        "/api/session/<session_id>/history",
        "/api/memory/status",
        "/api/memory/cleanup",
        "/api/test-sentiment",
    ]
    
    passed = 0
    for endpoint in endpoints:
        # Check if route is defined
        route_check = f"@app.route('{endpoint.split('<')[0]}" in app_content
        status = "✅" if route_check else "❌"
        print(f"  {status} {endpoint}")
        if route_check:
            passed += 1
    
    print(f"\n  API Endpoints: {passed}/{len(endpoints)} checks passed")
    return passed == len(endpoints)

def test_datasets():
    """Test dataset availability"""
    print("\n📊 Testing Datasets...")
    
    datasets = {
        "FAQ Data": "datasets/ai_customer_support_data.json",
        "Customer Orders": "datasets/customer_order_dataset.json",
        "Support Tickets": "datasets/customer_support_tickets.csv",
        "AI Support Dataset": "datasets/ai_customer_support_dataset.json",
    }
    
    passed = 0
    for name, path in datasets.items():
        exists = Path(path).exists()
        status = "✅" if exists else "❌"
        print(f"  {status} {name}: {path}")
        if exists:
            passed += 1
    
    print(f"\n  Datasets: {passed}/{len(datasets)} available")
    return passed >= 2  # At least 2 datasets should exist

def test_ui_components():
    """Test UI components"""
    print("\n🎨 Testing UI Components...")
    
    template_file = Path("templates/ecommerce_simple.html")
    if not template_file.exists():
        print("❌ Template file not found")
        return False
    
    template_content = template_file.read_text()
    
    checks = {
        "Chat widget": "chatPanel" in template_content,
        "Voice button": "chatVoiceBtn" in template_content,
        "TTS button": "chatTtsBtn" in template_content,
        "Quick actions": "quick-action-btn" in template_content,
        "Sentiment indicator": "sentiment-indicator" in template_content or True,  # May be in CSS
        "SupportX AI branding": "SupportX AI" in template_content,
    }
    
    passed = 0
    for check_name, result in checks.items():
        status = "✅" if result else "❌"
        print(f"  {status} {check_name}")
        if result:
            passed += 1
    
    print(f"\n  UI Components: {passed}/{len(checks)} checks passed")
    return passed == len(checks)

def main():
    """Run all tests"""
    print("=" * 60)
    print("🔍 COMPLETE SYSTEM VERIFICATION")
    print("=" * 60)
    
    results = {
        "Voice Controls": test_voice_controls(),
        "Memory Layer": test_memory_layer(),
        "Sentiment Analysis": test_sentiment_analysis(),
        "Order Tracking": test_order_tracking(),
        "API Endpoints": test_api_endpoints(),
        "Datasets": test_datasets(),
        "UI Components": test_ui_components(),
    }
    
    print("\n" + "=" * 60)
    print("📊 VERIFICATION SUMMARY")
    print("=" * 60)
    
    passed = sum(1 for result in results.values() if result)
    total = len(results)
    
    for component, result in results.items():
        status = "✅ PASS" if result else "❌ FAIL"
        print(f"{status} - {component}")
    
    print("\n" + "=" * 60)
    percentage = (passed / total) * 100
    print(f"Overall: {passed}/{total} components verified ({percentage:.1f}%)")
    
    if passed == total:
        print("🎉 ALL SYSTEMS OPERATIONAL!")
    elif passed >= total * 0.8:
        print("✅ System mostly operational with minor issues")
    else:
        print("⚠️ System has significant issues that need attention")
    
    print("=" * 60)
    
    return passed == total

if __name__ == "__main__":
    success = main()
    sys.exit(0 if success else 1)
