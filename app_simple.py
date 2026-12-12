from flask import Flask, render_template, request, jsonify, redirect
from flask_socketio import SocketIO, emit, join_room
import json
import uuid
import time
import os
import re
from dotenv import load_dotenv

# Load environment variables
load_dotenv()

# Import agent system with Gemini LLM
try:
    from agents.router_agent import RouterAgent
    AGENT_SYSTEM_AVAILABLE = True
    print("✅ Agent system imported successfully")
except ImportError as e:
    print(f"⚠️ Agent system not available: {e}")
    AGENT_SYSTEM_AVAILABLE = False

# Import ticket/escalation service
try:
    from data.ticket_service import (
        should_escalate, create_ticket, assign_ticket, resolve_ticket,
        get_open_tickets, get_escalation_config, update_escalation_config,
        increment_failed_count, reset_failed_count, get_failed_count,
        get_retry_message, detect_pressure, asks_for_human, human_request_reply
    )
    TICKET_SERVICE_AVAILABLE = True
    print("✅ Ticket service imported successfully")
except Exception as e:
    print(f"⚠️ Ticket service not available: {e}")
    TICKET_SERVICE_AVAILABLE = False

# Import memory/session management
try:
    from memory.session_manager import SessionManager
    MEMORY_AVAILABLE = True
    print("✅ Memory layer imported successfully")
except ImportError as e:
    print(f"⚠️ Memory layer not available: {e}")
    MEMORY_AVAILABLE = False

# Import TTS engine
try:
    from tts_engine import initialize_tts, is_tts_available, speak_async, get_voice_info
    TTS_AVAILABLE = True
    print("✅ TTS engine imported successfully")
except ImportError as e:
    print(f"⚠️ TTS engine not available: {e}")
    TTS_AVAILABLE = False
    
    # Fallback functions
    def initialize_tts():
        return False
    def is_tts_available():
        return False
    def speak_async(text, callback=None):
        return None
    def get_voice_info():
        return {"status": "Not available"}

# Import sentiment analysis - prioritize local analysis
try:
    from services.local_sentiment import analyze_local_sentiment
    SENTIMENT_AVAILABLE = True
    SENTIMENT_SERVICE = "Local Rules-Based"
    print("✅ Local sentiment analysis loaded")
    
    # Use local sentiment analysis
    def analyze_message_sentiment(message):
        return analyze_local_sentiment(message)
    
    def is_sentiment_available():
        return True
    
    def get_sentiment_status():
        return {'available': True, 'service': 'Local Rules-Based Analysis', 'region': 'N/A'}
        
except ImportError as e:
    print(f"⚠️ Local sentiment analysis not available: {e}")
    try:
        from services.sentiment_analyzer import analyze_message_sentiment, is_sentiment_available, get_sentiment_status
        SENTIMENT_AVAILABLE = True
        SENTIMENT_SERVICE = "Amazon Comprehend"
        print("✅ Amazon Comprehend sentiment analysis loaded")
    except ImportError as e2:
        print(f"❌ No sentiment analysis available: {e2}")
        SENTIMENT_AVAILABLE = False
        SENTIMENT_SERVICE = "None"
        
        # Fallback functions
        def analyze_message_sentiment(message):
            return {'analysis_available': False}
        
        def is_sentiment_available():
            return False
        
        def get_sentiment_status():
            return {'available': False, 'service': 'Not configured'}

app = Flask(__name__)
app.config['SECRET_KEY'] = os.getenv('SECRET_KEY', 'dev-secret-key')
IS_SERVERLESS = bool(os.getenv('VERCEL'))
socketio = SocketIO(app, cors_allowed_origins="*", async_mode='threading')

# Initialize session manager with persistent storage
if MEMORY_AVAILABLE:
    # Use persistent JSON storage for better memory management
    STORAGE_TYPE = os.getenv('STORAGE_TYPE', 'json')
    STORAGE_PATH = os.getenv('STORAGE_PATH', 'data/sessions')
    session_manager = SessionManager(storage_type=STORAGE_TYPE, storage_path=STORAGE_PATH)
    print(f"✅ Session manager initialized: {STORAGE_TYPE} storage at {STORAGE_PATH}")
else:
    # Fallback to simple in-memory storage
    sessions = {}
    session_manager = None
    print("⚠️ Using fallback in-memory session storage")

# Load FAQ data
def load_faq_data():
    try:
        with open('datasets/ai_customer_support_data.json', 'r') as f:
            return json.load(f)
    except:
        return []

faq_data = load_faq_data()

# Import DB-backed data access (with JSON fallback built-in)
from data.order_data_access import get_order_by_id as db_get_order, \
                                    get_customer_by_id as db_get_customer

# Import DB connection for admin routes
from data.db import get_connection, is_db_available

# Initialize RouterAgent with Gemini LLM
if AGENT_SYSTEM_AVAILABLE:
    router_agent = RouterAgent()
    print("✅ RouterAgent initialized with Gemini LLM support")
else:
    router_agent = None
    print("⚠️ Using fallback rule-based responses")

# Track which sessions are currently handled by a human agent
# { session_id: { 'agent_name': str, 'last_activity': float } }
human_active_sessions = {}

# Initialize LLMService ONCE at startup (not per-request)
llm_service = None
try:
    from agents.llm_service import LLMService
    llm_service = LLMService()
    if llm_service.is_available:
        print("✅ Gemini LLM ready for general queries")
    else:
        print("⚠️ Gemini LLM not available - using rule-based fallback")
except Exception as e:
    print(f"⚠️ LLMService init failed: {e}")

def find_customer_by_id(customer_id):
    """Find customer by ID — PostgreSQL primary, JSON fallback."""
    return db_get_customer(customer_id)

def find_order_by_id(order_id):
    """Find order by ID — PostgreSQL primary, JSON fallback.
    Returns (order_dict, customer_dict) to keep existing call-sites working."""
    result = db_get_order(order_id)
    if result is None:
        return None, None
    # Reconstruct a minimal customer dict for backward compat
    customer = {
        'name':        result.get('customer_name'),
        'customer_id': result.get('customer_id'),
    }
    return result, customer

def extract_ids_from_message(message):
    """Extract customer IDs and order IDs from message with improved patterns"""
    import re
    
    # Look for customer ID patterns (CUST followed by numbers)
    customer_matches = re.findall(r'CUST\d+', message.upper())
    
    # Look for order ID patterns (ORD followed by numbers)
    order_matches = re.findall(r'ORD\d+', message.upper())
    
    # Also look for standalone numbers that might be order/customer IDs
    if not customer_matches and not order_matches:
        # Look for numbers that might be IDs
        numbers = re.findall(r'\b\d{4,6}\b', message)
        
        # Check if message context suggests these are order/customer IDs
        message_lower = message.lower()
        
        for number in numbers:
            # If context suggests customer ID
            if any(word in message_lower for word in ['customer', 'cust', 'user']):
                # Try to format as customer ID
                if len(number) <= 4:
                    customer_matches.append(f"CUST{number.zfill(4)}")
            
            # If context suggests order ID
            elif any(word in message_lower for word in ['order', 'ord', 'track', 'status']):
                # Try to format as order ID
                if len(number) >= 4:
                    order_matches.append(f"ORD{number}")
    
    return customer_matches, order_matches

def get_enhanced_response_with_sentiment(message, sentiment_analysis, session_history=None):
    """Get response adjusted for customer sentiment"""
    base_response = get_simple_response(message, session_history)
    
    if not sentiment_analysis.get('analysis_available'):
        return base_response
    
    sentiment_data = sentiment_analysis.get('sentiment')
    if not sentiment_data:
        return base_response
    
    sentiment = sentiment_data.get('sentiment')
    tone_adjustment = sentiment_analysis.get('tone_adjustment', 'neutral')
    should_escalate = sentiment_analysis.get('should_escalate', False)
    
    # Adjust response based on sentiment
    if (tone_adjustment == 'empathetic' or tone_adjustment == 'urgent_empathetic') and sentiment == 'NEGATIVE':
        # Add empathetic prefix for negative sentiment
        empathetic_prefix = "I understand this must be frustrating for you. "
        base_response = empathetic_prefix + base_response
    
    elif tone_adjustment == 'enthusiastic' and sentiment == 'POSITIVE':
        # Add enthusiastic elements for positive sentiment
        if "thank" in message.lower() or "great" in message.lower():
            base_response = "I'm so glad I could help! 😊 " + base_response
    
    elif tone_adjustment == 'careful' and sentiment == 'MIXED':
        # Add clarifying elements for mixed sentiment
        clarifying_suffix = "\n\nPlease let me know if you need any clarification or have additional concerns."
        base_response = base_response + clarifying_suffix
    
    return base_response

STORE_INTENT_RE = re.compile(
    r"\b(orders?|ord\d*|track(?:ing)?|returns?|returned|refunds?|refunded|cancel(?:l?ed|lation|s)?|"
    r"deliver(?:y|ed|ies)|shipping|shipment|parcel|package|products?|campus|rvce|store|gopro|"
    r"billing|bill|invoice|payments?|charged|discounts?|students?|cust\d*|customers?|tickets?|"
    r"tech(?:nical)? support)\b")
GREETING_RE = re.compile(
    r"^\s*(?:hello|hi+|hey+|hola|namaste|good (?:morning|afternoon|evening))\b[\s!.,]*(?:there|team|bot|supportx(?: ai)?)?[\s!.]*$",
    re.IGNORECASE)
GREETING_REPLY = ("Hello! I'm SupportX AI, your support assistant. Here's what I can do:\n\n"
                  "📦 Look up orders and customers (e.g. ORD54582, CUST0001)\n"
                  "↩️ Help with returns, refunds and billing\n"
                  "💡 Answer general questions like ChatGPT: explanations, writing, coding, ideas\n"
                  "🧑‍💼 Bring in a human agent if you need one\n\n"
                  "What would you like to do?")
CAPABILITY_RE = re.compile(
    r"\b(?:what (?:can|do|all can) you (?:do|help)|what are your (?:capabilities|features)|"
    r"your capabilities|how can you help|what (?:can|do) you (?:do|offer))\b", re.IGNORECASE)
CAPABILITY_REPLY = ("👋 **Here's what I can help you with:**\n\n"
                    "📦 **Order tracking**: share an order ID (e.g. ORD54582)\n"
                    "👤 **Customer lookup**: share a customer ID (e.g. CUST0001)\n"
                    "↩️ **Returns & refunds**: status and how to start one\n"
                    "💰 **Billing**: payment issues, double charges, invoices\n"
                    "🚚 **Delivery**: campus delivery status\n"
                    "📚 **Products & student discounts**\n"
                    "🔧 **Tech support**: GoPro, laptops, Smart TV, Microsoft Office\n\n"
                    "💬 I can also answer general questions, like explaining a concept, writing code or giving advice.\n\n"
                    "What would you like help with?")
TECH_RE = re.compile(r"\b(laptops?|dell|xps|tv|television|camera|microsoft|office|excel|ms word|microsoft word|powerpoint|software|"
                     r"device|charger|battery|wifi|router)\b", re.IGNORECASE)
GENERAL_ASK_RE = re.compile(r"(explain|write|draft|compose|define|what(?:'s| is| are) (?:a|an|the)\b|how (?:does|do) .* work|tell me about|summari[sz]e|translate|give me (?:a|an|some))", re.IGNORECASE)
NO_LLM_REPLY = ("I can answer general questions once an AI key is configured: add `GEMINI_API_KEY` to your `.env` "
                "file and restart the app.\n\n"
                "In the meantime I can help with your store orders, refunds, customer details, returns and tech support. "
                "Try *'Track ORD54582'* or *'Details of CUST0001'*.")
ID_LIKE_RE = re.compile(r"\b(?:ord|cust)\s*\d+\b|\b\d{4,6}\b", re.IGNORECASE)


def fmt_amount(value):
    """₹19,262 for whole amounts, ₹19,262.50 otherwise."""
    value = float(value or 0)
    return f"₹{value:,.0f}" if value == int(value) else f"₹{value:,.2f}"


def build_store_context(message, session_history=None):
    """DB facts about any order mentioned in this message or the last few turns, so follow-ups like
    "I still haven't got it" are answered from real data instead of guesses."""
    texts = [message] + [m.get(k, '') for m in (session_history or [])[-4:] if isinstance(m, dict) for k in ('user',)]
    seen, lines = [], []
    for t in texts:
        for oid in re.findall(r'ORD\d+', (t or '').upper()):
            if oid in seen or len(seen) >= 3:
                continue
            seen.append(oid)
            order, customer = find_order_by_id(oid)
            if order:
                lines.append(f"{oid}: status={order.get('status')}, product={order.get('product')}, "
                             f"amount={fmt_amount(order.get('amount'))}, payment={order.get('payment_mode')}, "
                             f"platform={order.get('platform')}, customer={order.get('customer_name')}")
    return "\n".join(lines)


def ask_llm(message, session_history=None):
    """Ask the LLM like a general-purpose assistant. Returns None if it fails (caller falls back to rules)."""
    try:
        # None when every provider failed, so the rule-based chain still gets a chance
        response = llm_service.answer_general(message, {
            'conversation_history': session_history or [],
            'store_context': build_store_context(message, session_history),
        })
        if response:
            print(f"🤖 LLM ({llm_service.provider}) handled: '{message[:60]}'")
            return response
    except Exception as e:
        print(f"⚠️ LLM failed: {e}")
    return None


def get_simple_response(message, session_history=None):
    """Enhanced rule-based responses for the store with order/customer lookup"""
    message_lower = message.lower()
    message_upper = message.upper()
    
    # ── Route: store/database questions use the rules + DB; everything else goes to the LLM ──
    # Word-boundary matching: the old substring check treated "ord" inside "word"/"according"
    # (and "cust" inside "customize") as store questions, so general questions got canned replies.
    if GREETING_RE.match(message):
        return GREETING_REPLY
    if CAPABILITY_RE.search(message):
        return CAPABILITY_REPLY
    is_store_query = bool(STORE_INTENT_RE.search(message_lower)) or bool(ID_LIKE_RE.search(message))
    # Conceptual / writing requests ("explain ...", "write ...", "what is ...") go to the LLM unless they carry an order or customer ID.
    if is_store_query and not ID_LIKE_RE.search(message) and not TECH_RE.search(message_lower) and 'gopro' not in message_lower and GENERAL_ASK_RE.match(message_lower.strip()):
        is_store_query = False

    llm_ready = bool(llm_service and llm_service.is_available)
    if not is_store_query and llm_ready:
        response = ask_llm(message, session_history)
        if response:
            return response
    elif not is_store_query and not TECH_RE.search(message):
        return NO_LLM_REPLY  # no LLM key: say so instead of falling into loose keyword rules
    # ─────────────────────────────────────────────────────────────────────────

    # Extract customer and order IDs from the message
    customer_ids, order_ids = extract_ids_from_message(message)
    
    # Handle specific customer lookup
    if customer_ids:
        customer_id = customer_ids[0]
        customer = find_customer_by_id(customer_id)
        
        if customer:
            name   = customer.get('customer_name') or customer.get('name', 'Customer')
            orders = customer.get('orders', [])
            
            response  = f"📋 **Customer Details for {customer_id}:**\n\n"
            response += f"👤 **Name:** {name}\n"
            response += f"📦 **Total Orders:** {len(orders)}\n\n"
            
            if orders:
                response += "**Recent Orders:**\n"
                for i, order in enumerate(orders[-3:], 1):
                    s = order.get('status', '')
                    status_emoji = "🚚" if s == 'In Transit' else "✅" if s == 'Delivered' else "↩️" if s == 'Returned' else "📦"
                    response += f"{i}. {status_emoji} **{order.get('order_id')}** - {order.get('product')} (₹{order.get('amount', 0):,})\n"
                    response += f"   Status: {s} | Platform: {order.get('platform')} | Payment: {order.get('payment_mode')}\n\n"
            
            response += "Need help with any specific order? Just ask!"
            return response
        else:
            return (f"❌ Sorry, I couldn't find customer **{customer_id}** in our records.\n\n"
                    "💡 Customer IDs are in the format **CUST0001** to **CUST0200**.\n"
                    "Example: *'Details of CUST0001'*")
    
    # Handle specific order lookup
    if order_ids:
        order_id = order_ids[0]
        order, customer = find_order_by_id(order_id)
        
        if order and customer:
            status = order.get('status')
            status_emoji = {'In Transit': '🚚', 'Delivered': '✅', 'Returned': '↩️', 'Refunded': '💸',
                            'Cancelled': '🚫', 'Returnable': '📦', 'Awaiting Response': '⏳'}.get(status, '📦')

            response = f"📦 **Order Details for {order_id}:**\n\n"
            response += f"{status_emoji} **Status:** {status}\n"
            response += f"🛍️ **Product:** {order.get('product')}\n"
            response += f"💰 **Amount:** {fmt_amount(order.get('amount'))}\n"
            response += f"💳 **Payment:** {order.get('payment_mode')}\n"
            response += f"🏪 **Platform:** {order.get('platform')}\n"
            response += f"👤 **Customer:** {customer.get('name')} ({customer.get('customer_id')})\n\n"

            response += {
                'In Transit': "🚚 Your order is on the way! You'll receive updates as it progresses.",
                'Delivered': "✅ Great! Your order has been delivered successfully.",
                'Returned': "↩️ This order has been returned. If you need a refund update, let me know!",
                'Refunded': f"💸 The refund of {fmt_amount(order.get('amount'))} for this order has been processed "
                            f"to your original payment method. Banks usually take 3-5 business days to show it.",
                'Cancelled': "🚫 This order was cancelled. If you were charged, the amount is refunded within 3-5 business days.",
                'Returnable': "📦 This order is delivered and still eligible for return. Tell me if you'd like to start one.",
                'Awaiting Response': "⏳ We're waiting on a response regarding this order. Please reply here with the details.",
            }.get(status, "")
            
            return response
        else:
            # Suggest valid order IDs
            return f"❌ Sorry, I couldn't find order {order_id} in our store records.\n\n💡 **Please check the order ID and try again.**\n\n📋 **Valid order ID examples:**\n• ORD54582 (Groceries - In Transit)\n• ORD63640 (Shoes - Delivered)\n• ORD90495 (Burger - Returned)\n• ORD96616 (Headphones - Refunded)\n• ORD82776 (Burger - Returned)\n\n🔍 **Tip:** Order IDs are usually in your email confirmation. Make sure to include 'ORD' before the numbers!"
    
    # ── SMART MENU RESPONSES ──────────────────────────────────────────────────
    # Detect "what can you help with" type questions for each category

    # Tech support menu
    if any(phrase in message_lower for phrase in [
        'tech support', 'technical support', 'what tech', 'tech help',
        'what technical', 'technical help', 'what support', 'support options',
        'options', 'menu', 'list'
    ]):
        return (
            "🔧 **Tech Support Available:**\n\n"
            "I can help you with the following devices and software:\n\n"
            "📷 **GoPro / Camera** - Setup, pairing, troubleshooting\n"
            "💻 **Laptop / Dell XPS** - Power issues, charging, battery\n"
            "📺 **Smart TV / LG TV** - Network, firmware, HDMI setup\n"
            "🏢 **Microsoft Office** - Account, subscription, Word/Excel\n"
            "🔧 **General Device Issues** - Any hardware/software problem\n\n"
            "Just ask about the specific device or software you need help with!\n"
            "💡 Example: *'GoPro not connecting'* or *'Laptop won't turn on'*"
        )

    # Device help menu
    if any(phrase in message_lower for phrase in [
        'device help', 'device support', 'what devices', 'which devices',
        'device list', 'devices you support', 'device options'
    ]):
        return (
            "📱 **Devices I Can Help With:**\n\n"
            "• 📷 **GoPro** - Setup, app pairing, reset\n"
            "• 💻 **Laptop / Dell XPS** - Power, charging, battery issues\n"
            "• 📺 **Smart TV / LG** - Network, HDMI, firmware\n"
            "• 🖥️ **Desktop / PC** - General hardware issues\n"
            "• 📱 **Smartphone** - Basic troubleshooting\n\n"
            "Tell me which device you need help with!"
        )

    # Product info menu
    if any(phrase in message_lower for phrase in [
        'product info', 'what products', 'products available', 'what do you sell',
        'what items', 'product list', 'what can i buy', 'available products',
        'product categories', 'what all products'
    ]):
        return (
            "🛍️ **Products Available at the store:**\n\n"
            "💻 **Electronics** - Laptops, smartphones, calculators, accessories\n"
            "📚 **Books & Stationery** - Textbooks, notebooks, pens, lab manuals\n"
            "👕 **Fashion** - T-shirts, hoodies, clothing\n"
            "🎒 **Campus Essentials** - Lab coats, ID holders, uniforms, supplies\n"
            "🍔 **Food & Snacks** - Canteen items, beverages, snacks\n"
            "🏋️ **Sports & Fitness** - Equipment, apparel, accessories\n\n"
            "Ask me about any specific product or category!"
        )

    # What all can you help with (general) - only for our-specific capability questions
    if any(phrase in message_lower for phrase in [
        'what can you help', 'what all can you', 'what do you help',
        'help me with what', 'what are your capabilities', 'what services',
        'what can you do for me', 'what features'
    ]) and any(word in message_lower for word in ['help', 'do', 'can', 'services', 'capabilities', 'features']):
        # Don't catch general "what is" questions
        if not any(phrase in message_lower for phrase in ['what is', 'what are', 'explain', 'tell me about', 'how does']):
            return (
                "👋 **Here's everything I can help you with:**\n\n"
                "� **Order Tracking** - Track any order with its ID (e.g. ORD12345)\n"
                "� **Customer Lookup** - Find customer details by ID (e.g. CUST0001)\n"
                "↩️ **Returns & Refunds** - Process returns, check refund status\n"
                "💰 **Billing** - Payment issues, double charges, invoices\n"
                "🚚 **Delivery** - Campus delivery status and options\n"
                "📚 **Products** - Books, electronics, campus essentials\n"
                "🎓 **Student Discounts** - Offers and deals for students\n"
                "🔧 **Tech Support** - GoPro, laptops, Smart TV, Microsoft Office\n\n"
                "What would you like help with?"
            )

    # ── END SMART MENU RESPONSES ──────────────────────────────────────────────

    # Order tracking (general) - improved patterns
    if any(word in message_lower for word in ['order', 'track', 'status']) and not order_ids and not any(word in message_lower for word in ['return', 'refund', 'cancel']):
        # Check for common variations
        if any(phrase in message_lower for phrase in ['order status', 'track order', 'order number', 'where is my order', 'check my order']):
            return "📦 **Order Tracking Help:**\n\nI can help you track your store order! Please provide your order ID in one of these formats:\n\n💡 **Examples:**\n• 'Track ORD54582'\n• 'Status of ORD63640'\n• 'Order ORD90495 status'\n• 'Where is my order ORD82776?'\n\n🔍 **Find your order ID:** Check your email confirmation - it starts with 'ORD' followed by numbers.\n\n📋 **Try a sample:** Type 'Track ORD54582' to see how it works!"
        else:
            return "📦 **Order Tracking:**\n\nI can help you track your store order! Please provide your order ID (like ORD12345) and I'll look it up for you.\n\n💡 **Examples:**\n• 'Track order ORD54582'\n• 'Status of ORD63640'\n\n🔍 **Tip:** Your order ID is in your email confirmation!"
    
    # Customer details (general)
    if any(word in message_lower for word in ['customer', 'details', 'info']) and not customer_ids:
        return "I can help you find customer details! Please provide the customer ID (like CUST0001) and I'll look it up for you.\n\nExample: 'Details of CUST0001' or 'Customer info CUST0002'"
    
    # Product-specific help responses (SPECIFIC PATTERNS FIRST)
    # TV/Smart TV issues (check first to avoid conflicts)
    if any(word in message_lower for word in ['tv', 'smart tv', 'lg', 'peripheral', 'compatibility', 'television', 'tv setup']):
        return "📺 **Smart TV Setup Help:**\n\n1️⃣ **Network check** - Ensure all devices are on the same WiFi network\n2️⃣ **Update firmware** - Update your TV's firmware to latest version\n3️⃣ **Restart devices** - Restart both TV and connected devices\n4️⃣ **Try different ports** - Use different HDMI ports if using wired connections\n5️⃣ **Check interference** - Look for interference from other wireless devices\n\n🔧 Still having issues? Our tech support team can help!"
    
    # GoPro/Camera setup issues
    if any(word in message_lower for word in ['gopro', 'camera', 'hero', 'how does gopro work', 'gopro works']) or ('setup' in message_lower and any(word in message_lower for word in ['gopro', 'camera'])):
        return "🎥 **GoPro Setup Help:**\n\n1️⃣ **Charge the device** - Ensure your GoPro is fully charged\n2️⃣ **Download GoPro app** - Get the latest GoPro app on your phone\n3️⃣ **Enable connectivity** - Turn on Bluetooth and WiFi on your phone\n4️⃣ **Follow pairing** - Use the in-app pairing instructions\n5️⃣ **Troubleshooting** - If issues persist, reset the camera by holding the mode button for 10 seconds\n\n📱 Need more help? Check the GoPro support section in our app!"
    
    # Dell/Laptop power issues (SPECIFIC - before general electronics)
    if any(word in message_lower for word in ['dell', 'xps', 'laptop not working', 'won\'t turn on', 'power', 'charging']) or ('laptop' in message_lower and any(word in message_lower for word in ['not working', 'broken', 'problem', 'issue', 'power'])):
        return "💻 **Dell XPS/Laptop Power Issues:**\n\n1️⃣ **Try different outlet** - Test with a different power outlet\n2️⃣ **Battery reset** - Remove battery, hold power button for 15 seconds, reconnect\n3️⃣ **Check power adapter** - Ensure the power adapter LED is lit\n4️⃣ **AC only test** - Try powering on without battery (AC adapter only)\n5️⃣ **Original charger** - Make sure you're using the original Dell adapter\n\n⚡ Need a replacement charger? Check our electronics section!"
    
    # Microsoft Office/Software issues
    if re.search(r"\b(microsoft|ms office|office 365|excel|powerpoint|ms word|word document)\b", message_lower):
        return "🏢 **Microsoft Office Help:**\n\n1️⃣ **Sign out and in** - Try signing out and back into your account\n2️⃣ **Clear cache** - Clear your browser cache and cookies\n3️⃣ **Account recovery** - Use Microsoft Account recovery tool\n4️⃣ **Check subscription** - Verify subscription status in Microsoft account dashboard\n5️⃣ **Contact Microsoft** - For billing issues, contact Microsoft support directly\n\n📚 Need Office for students? Check our software section for student discounts!"
    
    # GENERAL PATTERNS (after specific ones)
    # Billing issues
    if any(word in message_lower for word in ['billing', 'payment', 'charge', 'money']):
        return "I can help with billing questions for your store purchases! Please let me know what specific billing issue you're experiencing, and I'll do my best to assist you."
    
    # Delivery issues
    if any(word in message_lower for word in ['delivery', 'shipping', 'arrived', 'late', 'campus']):
        return "I can help with campus delivery concerns! We offer delivery to your address or campus pickup points. Please provide your order ID and I'll check the delivery status for you."
    
    # Books and textbooks
    if any(word in message_lower for word in ['book', 'textbook', 'notes', 'study']):
        return "Looking for textbooks or study materials? Our store has a wide selection of engineering textbooks, reference books, and study guides. What subject or book are you looking for?"
    
    # Electronics (GENERAL - after specific laptop issues)
    if any(word in message_lower for word in ['phone', 'electronics', 'gadget']) and 'laptop' not in message_lower:
        return "We have great deals on electronics for students! From laptops and smartphones to calculators and accessories. Are you looking for something specific?"
    
    # Student discounts
    if any(word in message_lower for word in ['discount', 'student', 'offer', 'deal']):
        return "Yes! We offer special student discounts for students. Show your student ID to get up to 50% off on electronics, books, and campus essentials. What are you interested in purchasing?"
    
    # Campus essentials
    if any(word in message_lower for word in ['lab coat', 'id card', 'uniform', 'supplies']):
        return "We stock all campus essentials including lab coats, ID card holders, uniforms, and laboratory supplies. What specific items do you need?"
    
    # General returns and refunds (after specific return requests)
    if any(word in message_lower for word in ['return', 'refund', 'cancel']) and 'my order' not in message_lower:
        return "I understand you'd like to return or cancel an item from your store purchase. I can help you with that! Please provide your order ID so I can assist you with the return process."
    
    # Returns and refunds (SPECIFIC - before general order tracking)
    if any(phrase in message_lower for phrase in ['return my order', 'refund my order', 'cancel my order', 'want to return', 'need refund']):
        return "↩️ **Return Process:**\n\nI understand you'd like to return or cancel an item from your store purchase. I can help you with that!\n\n**To process your return:**\n1️⃣ **Provide your order ID** (like ORD12345)\n2️⃣ **Tell me the reason** for the return\n3️⃣ **I'll check eligibility** and process your request\n\n📋 **Return Policy:** 30 days for most items, 7 days for electronics\n💰 **Refunds:** Processed within 3-5 business days\n\nWhat's your order ID?"
    
    # General technical issues
    if any(word in message_lower for word in ['device not working', 'hardware failure', 'software crash', 'system error', 'technical problem']):
        return "🔧 **General Technical Support:**\n\n1️⃣ **Restart device** - Turn the device off and on again\n2️⃣ **Check updates** - Look for and install software updates\n3️⃣ **Secure connections** - Ensure all cables and connections are secure\n4️⃣ **Safe mode** - Try using the device in safe mode if available\n5️⃣ **Contact support** - Reach out to technical support if issue continues\n\n🛠️ Need replacement parts? Browse our electronics and accessories section!"
    
    # General greetings
    if any(word in message_lower for word in ['hello', 'hi', 'hey', 'good morning', 'good afternoon']):
        return "Hello! I'm SupportX AI, your customer-support assistant! I can help you with:\n\n📦 Order tracking (provide order ID like ORD12345)\n👤 Customer details (provide customer ID like CUST0001)\n↩️ Returns and refunds\n💰 Billing questions\n📚 Textbooks and study materials\n💻 Electronics and gadgets\n🎓 Student discounts\n🔧 Technical support (GoPro, laptops, software)\n\nWhat can I assist you with today?"
    
    # Handle standalone numbers that might be order/customer IDs
    if message.strip().isdigit() and len(message.strip()) >= 4:
        number = message.strip()
        return f"🔍 **Number Detected: {number}**\n\nI see you entered a number. This could be:\n\n📦 **Order ID?** Try: 'Track ORD{number}'\n👤 **Customer ID?** Try: 'Details of CUST{number.zfill(4)}'\n\n💡 **Examples:**\n• If it's an order: 'Track ORD{number}'\n• If it's a customer: 'Details of CUST{number.zfill(4)}'\n\n🤖 **Or just tell me:** 'This is my order number' or 'This is my customer ID'"
    if faq_data:
        # Skip FAQ matching for general knowledge questions - let Gemini handle those
        is_general_knowledge = any(phrase in message_lower for phrase in [
            'what is', 'what are', 'explain', 'tell me about', 'how does', 'how do',
            'define', 'meaning of', 'difference between', 'why is', 'why are'
        ]) and not any(w in message_lower for w in ['order', 'track', 'return', 'refund', 'delivery', 'product', 'campus', 'rvce', 'gopro', 'laptop', 'billing'])
        
        if not is_general_knowledge:
            # First try exact phrase matching
            for faq in faq_data:
                faq_question = faq.get('question', '').lower()
                if message_lower in faq_question or faq_question in message_lower:
                    return faq.get('answer', '')
            
            # Then try keyword matching
            message_words = set(message_lower.split())
            best_match = None
            best_score = 0
            
            for faq in faq_data:
                faq_question = faq.get('question', '').lower()
                faq_words = set(faq_question.split())
                
                # Calculate match score
                common_words = len(message_words.intersection(faq_words))
                if common_words > best_score and common_words >= 2:  # At least 2 words match
                    best_score = common_words
                    best_match = faq
            
            if best_match:
                return best_match.get('answer', '')
    
    # Help and how-to questions — only for our-specific topics, let Gemini handle general knowledge
    if any(word in message_lower for word in ['how', 'help', 'guide', 'tutorial', 'instructions', 'steps']):
        print(f"🔍 TRACE: hit help/how handler for '{message}'")
        if any(word in message_lower for word in ['gopro', 'camera']):
            return "🎥 **GoPro Setup Help:**\n\n1️⃣ **Charge the device** - Ensure your GoPro is fully charged\n2️⃣ **Download GoPro app** - Get the latest GoPro app on your phone\n3️⃣ **Enable connectivity** - Turn on Bluetooth and WiFi on your phone\n4️⃣ **Follow pairing** - Use the in-app pairing instructions\n5️⃣ **Troubleshooting** - If issues persist, reset the camera by holding the mode button for 10 seconds\n\n📱 Need more help? Check the GoPro support section in our app!"
        elif any(word in message_lower for word in ['order', 'track', 'purchase']):
            return "📦 **How to Track Orders:**\n\n1️⃣ **Find your order ID** - Check your email confirmation (format: ORD12345)\n2️⃣ **Use chat command** - Type 'Track ORD12345' (replace with your order ID)\n3️⃣ **Check status** - I'll show you real-time order status\n4️⃣ **Get updates** - You'll see delivery progress and estimated time\n\n💡 **Example:** Try saying 'Track ORD54582' to see how it works!"
        elif any(word in message_lower for word in ['return', 'refund']):
            return "↩️ **How to Return Items:**\n\n1️⃣ **Get your order ID** - Find it in your email confirmation\n2️⃣ **Contact us** - Tell me your order ID and reason for return\n3️⃣ **Return approval** - I'll process your return request\n4️⃣ **Package item** - Use original packaging if possible\n5️⃣ **Drop off** - Bring to campus store or schedule pickup\n\n📋 **Return Policy:** 30 days for most items, 7 days for electronics"
        # For general "how" questions not related to our topics, fall through to Gemini below
        elif not any(word in message_lower for word in ['order', 'track', 'return', 'refund', 'delivery', 'product', 'book', 'discount', 'campus', 'rvce']):
            pass  # fall through to Gemini
        else:
            return "🤔 I'd be happy to help! I can provide step-by-step guidance for:\n\n🎥 **Tech Setup** - GoPro, laptops, software\n📦 **Order Management** - Tracking, returns, refunds\n🛍️ **Shopping** - Product info, discounts, availability\n📚 **Campus Services** - Textbooks, supplies, delivery\n\nWhat specific topic would you like help with?"
    
    # ── Human agent request — catch BEFORE Gemini/default ───────────────────
    human_keywords = [
        'talk to human', 'speak to human', 'human agent', 'real person',
        'speak to agent', 'talk to agent', 'connect me to agent',
        'want a human', 'need a human', 'i want human', 'get me a human',
        'speak to someone', 'talk to someone', 'live agent', 'live support',
        'human support', 'human help', 'real agent', 'actual person'
    ]
    if any(kw in message_lower for kw in human_keywords):
        return (
            "👤 **Connecting you to a support agent...**\n\n"
            "I'm raising a support ticket right now. A human agent will be with you shortly.\n"
            "Please hold on — they'll respond here in this chat."
        )

    # ── LLM for anything the rules above did not handle ──────────────────────
    if llm_service and llm_service.is_available:
        response = ask_llm(message, session_history)
        if response:
            return response

    # Default response with smart suggestions
    return "I'm SupportX AI, here to help with your shopping needs! 🎯\n\n**I can help you with:**\n📦 **Order tracking** - Say 'Track ORD12345'\n👤 **Customer details** - Say 'Details of CUST0001'\n🎥 **Tech support** - Ask 'How does GoPro work?'\n💻 **Device help** - Say 'Laptop not working'\n📚 **Product info** - Ask about textbooks, electronics\n🎓 **Student discounts** - Ask about available offers\n↩️ **Returns & refunds** - Get help with returns\n💰 **Billing questions** - Resolve payment issues\n\n💡 **Quick tip:** Be specific about what you need help with, and I'll provide detailed step-by-step guidance!\n\n**What would you like assistance with today?**"

@app.route('/')
def landing_page():
    return render_template('landing.html')

@app.route('/demo')
def demo_redirect():
    return redirect('/')

@app.route('/basic')
def basic_chat():
    return render_template('index.html')

@app.route('/ecommerce')
def ecommerce():
    return redirect('/')

@app.route('/debug')
def debug():
    return render_template('chat_debug.html')

@app.route('/api/sentiment/status')
def sentiment_status():
    """API endpoint to check sentiment analysis status"""
    return jsonify(get_sentiment_status())

@app.route('/api/tts/status')
def tts_status():
    """API endpoint to check TTS status"""
    return jsonify({
        'available': is_tts_available(),
        'voice_info': get_voice_info() if is_tts_available() else None,
        'service': 'pyttsx3' if TTS_AVAILABLE else 'Not available'
    })

@app.route('/api/tts/speak', methods=['POST'])
def tts_speak():
    """API endpoint to generate speech"""
    try:
        data = request.get_json()
        text = data.get('text', '').strip()
        
        if not text:
            return jsonify({'error': 'Text is required'}), 400
        
        if not is_tts_available():
            return jsonify({'error': 'TTS not available'}), 503
        
        # Generate speech asynchronously
        def speech_callback(result):
            print(f"🎤 Speech completed: {result}")
        
        thread = speak_async(text, speech_callback)
        
        if thread:
            return jsonify({
                'status': 'success',
                'message': 'Speech generation started',
                'text': text[:50] + '...' if len(text) > 50 else text
            })
        else:
            return jsonify({'error': 'Speech generation failed'}), 500
        
    except Exception as e:
        print(f"❌ TTS API error: {e}")
        return jsonify({'error': 'TTS processing failed'}), 500

@app.route('/api/session/<session_id>/sentiment')
def session_sentiment(session_id):
    """API endpoint to get sentiment history for a session"""
    if MEMORY_AVAILABLE and session_manager:
        # Use advanced session management
        session = session_manager.get_session(session_id)
        sentiment_history = getattr(session, 'sentiment_history', [])
        total_messages = len(session.conversation_history)
        
        return jsonify({
            'session_id': session_id,
            'sentiment_history': sentiment_history,
            'total_messages': total_messages,
            'sentiment_available': SENTIMENT_AVAILABLE,
            'storage_type': 'SessionManager',
            'user_tone': getattr(session, 'user_tone', 'neutral'),
            'communication_style': getattr(session, 'communication_style', 'friendly')
        })
    else:
        # Fallback to simple storage
        if session_id in sessions:
            sentiment_history = sessions[session_id].get('sentiment_history', [])
            return jsonify({
                'session_id': session_id,
                'sentiment_history': sentiment_history,
                'total_messages': len(sessions[session_id].get('messages', [])),
                'sentiment_available': SENTIMENT_AVAILABLE,
                'storage_type': 'Simple'
            })
        else:
            return jsonify({'error': 'Session not found'}), 404

@app.route('/api/session/<session_id>/history')
def session_history(session_id):
    """API endpoint to get conversation history for a session"""
    if MEMORY_AVAILABLE and session_manager:
        # Use advanced session management
        session = session_manager.get_session(session_id)
        
        return jsonify({
            'session_id': session_id,
            'conversation_history': session.conversation_history,
            'user_name': session.user_name,
            'communication_style': session.communication_style,
            'user_tone': session.user_tone,
            'unresolved_issues': session.unresolved_issues,
            'created_at': session.created_at,
            'last_activity': session.last_activity,
            'storage_type': 'SessionManager'
        })
    else:
        # Fallback to simple storage
        if session_id in sessions:
            return jsonify({
                'session_id': session_id,
                'messages': sessions[session_id].get('messages', []),
                'sentiment_history': sessions[session_id].get('sentiment_history', []),
                'storage_type': 'Simple'
            })
        else:
            return jsonify({'error': 'Session not found'}), 404

@app.route('/api/memory/status')
def memory_status():
    """API endpoint to check memory system status"""
    if MEMORY_AVAILABLE and session_manager:
        storage_info = session_manager.get_storage_info()
        return jsonify({
            'memory_available': True,
            'storage_info': storage_info,
            'active_sessions': len(session_manager._cache),
            'cleanup_available': True
        })
    else:
        return jsonify({
            'memory_available': False,
            'storage_info': {'storage_type': 'simple', 'active_sessions': len(sessions)},
            'active_sessions': len(sessions),
            'cleanup_available': False
        })

@app.route('/api/memory/cleanup', methods=['POST'])
def memory_cleanup():
    """API endpoint to cleanup expired sessions"""
    if MEMORY_AVAILABLE and session_manager:
        data = request.get_json() or {}
        max_age_hours = data.get('max_age_hours', 24)
        
        cleaned_count = session_manager.cleanup_expired_sessions(max_age_hours)
        
        return jsonify({
            'success': True,
            'cleaned_sessions': cleaned_count,
            'remaining_sessions': len(session_manager._cache),
            'max_age_hours': max_age_hours
        })
    else:
        return jsonify({
            'success': False,
            'error': 'Advanced memory management not available',
            'suggestion': 'Using simple in-memory storage'
        }), 503

@app.route('/sentiment')
def sentiment_dashboard():
    """Sentiment analysis dashboard"""
    return render_template('sentiment_dashboard.html')

@app.route('/api/test-sentiment', methods=['POST'])
def test_sentiment():
    """API endpoint to test sentiment analysis"""
    try:
        data = request.get_json()
        message = data.get('message', '').strip()
        
        if not message:
            return jsonify({'error': 'Message is required'}), 400
        
        if not SENTIMENT_AVAILABLE:
            return jsonify({'error': 'Sentiment analysis not available'}), 503
        
        # Analyze sentiment
        analysis = analyze_message_sentiment(message)
        
        return jsonify(analysis)
        
    except Exception as e:
        print(f"❌ Test sentiment error: {e}")
        return jsonify({'error': 'Sentiment analysis failed'}), 500

@socketio.on('connect')
def handle_connect():
    print(f"Client connected: {request.sid}")
    emit('connection_confirmed', {'status': 'connected', 'session_id': request.sid})

@socketio.on('disconnect')
def handle_disconnect():
    print(f"Client disconnected: {request.sid}")

def process_user_message(data, sid):
    """Shared chat pipeline for Socket.IO and the HTTP /api/chat endpoint. Returns the reply dict (or None)."""
    try:
        message = data.get('message', '').strip()
        session_id = data.get('session_id') or sid
        
        print(f"📝 Received message: '{message}' from session: {session_id}")
        
        if not message:
            return {"message": "I didn't receive any message. Could you please try again?"}
        
        # Analyze sentiment if available
        sentiment_analysis = None
        if SENTIMENT_AVAILABLE:
            try:
                sentiment_analysis = analyze_message_sentiment(message)
                if sentiment_analysis.get('sentiment'):
                    sentiment_info = sentiment_analysis['sentiment']
                    emoji = get_sentiment_emoji(sentiment_info['sentiment'])
                    print(f"📊 Sentiment: {sentiment_info['sentiment']} {emoji} (confidence: {max(sentiment_info['confidence_scores'].values()):.2f})")
            except Exception as e:
                print(f"⚠️ Sentiment analysis error: {e}")
                sentiment_analysis = {'analysis_available': False}

        # ── Block bot if human agent is active on this session ───────────────
        HUMAN_TIMEOUT_SECONDS = 300  # 5 minutes inactivity → hand back to bot
        if session_id in human_active_sessions:
            agent_info = human_active_sessions[session_id]
            elapsed = time.time() - agent_info.get('last_activity', 0)
            if elapsed < HUMAN_TIMEOUT_SECONDS:
                # Human is active — store user message but don't respond with bot
                if MEMORY_AVAILABLE and session_manager:
                    sess = session_manager.get_session(session_id)
                    sess.conversation_history.append({'user': message, 'timestamp': time.time()})
                    session_manager.update_session(sess)
                # Forward message to admin dashboard so agent sees it
                socketio.emit('user_reply', {
                    'session_id': session_id,
                    'message': message
                }, namespace='/')
                print(f"👤 Human active on {session_id} — bot suppressed, forwarded to agent")
                return
            else:
                # Agent timed out — hand back to bot
                agent_name = agent_info.get('agent_name', 'Support Agent')
                del human_active_sessions[session_id]
                socketio.emit('bot_message', {
                    'message': f"The support session with **{agent_name}** has ended due to inactivity. SupportX AI is back to help you!",
                    'is_agent': False
                }, room=session_id)
                print(f"⏰ Agent timed out on {session_id} — handing back to bot")

        # ── Session history for Gemini context ───────────────────────────────
        session_history = []
        if MEMORY_AVAILABLE and session_manager:
            sess = session_manager.get_session(session_id)
            session_history = sess.conversation_history[-6:]

        # ── Escalation check ──────────────────────────────────────────────────
        escalated = False
        if TICKET_SERVICE_AVAILABLE:
            # Escalate only on an explicit request for a human, or when the customer keeps
            # pressing for help (consecutive insistent/repeated messages about their issue).
            previous_user_msgs = [m.get('user') for m in session_history if isinstance(m, dict) and m.get('user')]
            human_asked = asks_for_human(message)
            if human_asked or detect_pressure(message, previous_user_msgs, sentiment_analysis):
                pressure_count = increment_failed_count(session_id)
            else:
                reset_failed_count(session_id)
                pressure_count = 0
            print(f"🎯 Pressure count for {session_id}: {pressure_count}")
            do_escalate, reason = should_escalate(
                session_id, message, sentiment_analysis, pressure_count
            )
            if do_escalate:
                escalated = True
                ticket_id = create_ticket(session_id, reason)
                agent     = assign_ticket(ticket_id)
                # Notify admin dashboard
                socketio.emit('new_ticket', {
                    'ticket_id':  ticket_id,
                    'session_id': session_id,
                    'trigger_reason': reason
                }, namespace='/')
                if agent:
                    response = (
                        "I've connected you with a **Support Agent** who will be with you shortly. "
                        "Please hold on — they've been notified and will respond here in this chat."
                    )
                else:
                    response = (
                        "I've raised a support ticket for you. Unfortunately, no agents are available "
                        "right now, but our team will get back to you as soon as possible. "
                        "We apologise for the wait!"
                    )
                reset_failed_count(session_id)

        # ── Generate bot response (if not escalated) ──────────────────────────
        if not escalated and TICKET_SERVICE_AVAILABLE and human_asked:
            # Asked for a human, but not enough times yet: let the bot try first.
            response = human_request_reply(1 + sum(1 for m in previous_user_msgs if asks_for_human(m)))
        elif not escalated:
            if sentiment_analysis and sentiment_analysis.get('analysis_available'):
                response = get_enhanced_response_with_sentiment(message, sentiment_analysis, session_history)
            else:
                response = get_simple_response(message, session_history)

        print(f"📝 Response generated ({'escalated' if escalated else 'bot'})")
        
        # Store in session using proper session manager
        if MEMORY_AVAILABLE and session_manager:
            # Use advanced session management
            session = session_manager.get_session(session_id)
            
            # Store message with sentiment data
            message_data = {
                'user': message,
                'bot': response,
                'timestamp': time.time()
            }
            
            if sentiment_analysis and sentiment_analysis.get('sentiment'):
                message_data['sentiment'] = sentiment_analysis['sentiment']['sentiment']
                message_data['sentiment_confidence'] = max(sentiment_analysis['sentiment']['confidence_scores'].values())
                
                # Update user tone based on sentiment
                session.user_tone = sentiment_analysis['sentiment']['sentiment'].lower()
            
            # Add to conversation history
            session.conversation_history.append(message_data)
            
            # Track sentiment history
            if sentiment_analysis and sentiment_analysis.get('sentiment'):
                if not hasattr(session, 'sentiment_history'):
                    session.sentiment_history = []
                session.sentiment_history.append({
                    'sentiment': sentiment_analysis['sentiment']['sentiment'],
                    'confidence': max(sentiment_analysis['sentiment']['confidence_scores'].values()),
                    'timestamp': time.time()
                })
            
            # Update session
            session_manager.update_session(session)
            
        else:
            # Fallback to simple in-memory storage
            if session_id not in sessions:
                sessions[session_id] = {'messages': [], 'sentiment_history': []}
            
            # Store message with sentiment data
            message_data = {
                'user': message,
                'bot': response,
                'timestamp': time.time()
            }
            
            if sentiment_analysis and sentiment_analysis.get('sentiment'):
                message_data['sentiment'] = sentiment_analysis['sentiment']['sentiment']
                message_data['sentiment_confidence'] = max(sentiment_analysis['sentiment']['confidence_scores'].values())
            
            sessions[session_id]['messages'].append(message_data)
            
            # Track sentiment history
            if sentiment_analysis and sentiment_analysis.get('sentiment'):
                sessions[session_id].setdefault('sentiment_history', []).append({
                    'sentiment': sentiment_analysis['sentiment']['sentiment'],
                    'confidence': max(sentiment_analysis['sentiment']['confidence_scores'].values()),
                    'timestamp': time.time()
                })
        
        # Prepare response data
        response_data = {
            'message': response,
            'conversation_state': 'active',
            'is_human_flow': True
        }
        
        # Add sentiment info to response if available (for debugging/admin)
        if sentiment_analysis and sentiment_analysis.get('sentiment'):
            response_data['sentiment_detected'] = {
                'sentiment': sentiment_analysis['sentiment']['sentiment'],
                'confidence': max(sentiment_analysis['sentiment']['confidence_scores'].values()),
                'should_escalate': sentiment_analysis.get('should_escalate', False)
            }
        
        # Send response
        return response_data
        
    except Exception as e:
        print(f"❌ Error processing message: {e}")
        import traceback
        traceback.print_exc()
        return {"message": "I'm sorry, I encountered an issue. Could you please try again?"}

@socketio.on('user_message')
def handle_user_message(data):
    reply = process_user_message(data, data.get('session_id') or request.sid)
    if reply is not None:
        emit('bot_message', reply)

@app.route('/api/chat', methods=['POST'])
def api_chat():
    """HTTP chat endpoint (used where WebSockets are unavailable, e.g. Vercel)."""
    data = request.get_json(silent=True) or {}
    sid = data.get('session_id') or ('http-' + uuid.uuid4().hex[:12])
    reply = process_user_message(data, sid) or {"message": ""}
    reply['session_id'] = sid
    return jsonify(reply)

def get_sentiment_emoji(sentiment: str) -> str:
    """Get emoji representation of sentiment"""
    emoji_map = {
        'POSITIVE': '😊',
        'NEGATIVE': '😞',
        'NEUTRAL': '😐',
        'MIXED': '🤔'
    }
    return emoji_map.get(sentiment, '😐')

@socketio.on('clear_session')
def handle_clear_session():
    session_id = request.sid
    
    if MEMORY_AVAILABLE and session_manager:
        # Use advanced session management
        session_manager.clear_session(session_id)
        print(f"✅ Session {session_id} cleared using SessionManager")
    else:
        # Fallback to simple storage
        if session_id in sessions:
            del sessions[session_id]
        print(f"✅ Session {session_id} cleared from simple storage")
    
    emit('session_cleared', {
        'message': 'Session cleared successfully',
        'session_id': session_id,
        'fresh_start': True,
        'storage_type': 'SessionManager' if MEMORY_AVAILABLE else 'Simple'
    })

    emit('session_cleared', {
        'message': 'Session cleared successfully',
        'session_id': session_id,
        'fresh_start': True,
        'storage_type': 'SessionManager' if MEMORY_AVAILABLE else 'Simple'
    })

# ── Agent Socket.IO events ────────────────────────────────────────────────────
@socketio.on('join_session')
def handle_join_session(data):
    session_id = data.get('session_id') or request.sid
    join_room(session_id)

@socketio.on('agent_online')
def handle_agent_online(data):
    agent_id = data.get('agent_id')
    if agent_id and is_db_available():
        conn = get_connection()
        with conn.cursor() as cur:
            cur.execute("UPDATE agents SET is_online=TRUE, last_seen=NOW() WHERE agent_id=%s", (agent_id,))
    print(f"👤 Agent online: {data.get('name')}")

@socketio.on('agent_offline')
def handle_agent_offline(data):
    agent_id = data.get('agent_id')
    if agent_id and is_db_available():
        conn = get_connection()
        with conn.cursor() as cur:
            cur.execute("UPDATE agents SET is_online=FALSE WHERE agent_id=%s", (agent_id,))
    print(f"👤 Agent offline: {agent_id}")

@socketio.on('agent_message')
def handle_agent_message(data):
    session_id = data.get('session_id')
    message    = data.get('message', '')
    if not session_id or not message:
        return
    # Refresh agent activity timestamp
    if session_id in human_active_sessions:
        human_active_sessions[session_id]['last_activity'] = time.time()
    # Store agent message in session history
    if MEMORY_AVAILABLE and session_manager:
        sess = session_manager.get_session(session_id)
        sess.conversation_history.append({'agent': message, 'timestamp': time.time()})
        session_manager.update_session(sess)
    # Forward to user's chat widget
    socketio.emit('bot_message', {
        'message': message,
        'is_agent': True,
        'sender_label': 'Support Agent'
    }, room=session_id)
    print(f"👤 Agent message sent to session {session_id}")

@socketio.on('agent_resolve')
def handle_agent_resolve(data):
    """Agent marks the session as resolved — hand back to bot."""
    session_id = data.get('session_id')
    ticket_id  = data.get('ticket_id')
    if not session_id:
        return
    agent_name = human_active_sessions.get(session_id, {}).get('agent_name', 'Support Agent')
    # Remove from human-active
    human_active_sessions.pop(session_id, None)
    # Resolve ticket
    if ticket_id and TICKET_SERVICE_AVAILABLE:
        resolve_ticket(ticket_id)
    # Notify user
    socketio.emit('bot_message', {
        'message': f"Your session with **{agent_name}** has been resolved. SupportX AI is back to help you with anything else!",
        'is_agent': False
    }, room=session_id)
    socketio.emit('session_update', {})
    print(f"✅ Session {session_id} resolved by {agent_name}, handed back to bot")

@socketio.on('agent_takeover')
def handle_agent_takeover(data):
    """Agent clicks 'Take Over' — notify the user they're now with a human."""
    session_id  = data.get('session_id')
    agent_name  = data.get('agent_name', 'Support Agent')
    ticket_id   = data.get('ticket_id')
    if not session_id:
        return
    # Mark this session as human-active (blocks bot responses)
    human_active_sessions[session_id] = {
        'agent_name':    agent_name,
        'last_activity': time.time()
    }
    # Mark ticket as assigned if ticket_id provided
    if ticket_id and TICKET_SERVICE_AVAILABLE:
        assign_ticket(ticket_id)
    # Notify the user in their chat widget
    socketio.emit('bot_message', {
        'message': "You're now connected to our **Support Agent**.",
        'is_agent': True,
        'sender_label': 'Support Agent'
    }, room=session_id)
    # Notify all admin dashboard clients
    socketio.emit('ticket_assigned', {
        'ticket_id':  ticket_id,
        'session_id': session_id,
        'agent_name': agent_name
    })
    print(f"👤 Agent {agent_name} took over session {session_id}")

# ── Admin API routes ──────────────────────────────────────────────────────────

# ── Admin authentication (server-side) ───────────────────────────────────────
import hmac, hashlib
ADMIN_USERNAME = os.getenv('ADMIN_USERNAME', 'admin')
ADMIN_PASSWORD = os.getenv('ADMIN_PASSWORD', 'admin123')

def _admin_token():
    key = app.config['SECRET_KEY'].encode()
    return hmac.new(key, f"{ADMIN_USERNAME}:{ADMIN_PASSWORD}".encode(), hashlib.sha256).hexdigest()

@app.route('/api/config')
def api_config():
    return jsonify({'realtime': not IS_SERVERLESS})

@app.route('/api/admin/login', methods=['POST'])
def admin_login_api():
    d = request.get_json(silent=True) or {}
    ok = hmac.compare_digest(str(d.get('username', '')), ADMIN_USERNAME) and \
         hmac.compare_digest(str(d.get('password', '')), ADMIN_PASSWORD)
    if not ok:
        return jsonify({'success': False}), 401
    return jsonify({'success': True, 'token': _admin_token()})

@app.before_request
def require_admin_token():
    if request.path.startswith('/api/admin/') and request.path != '/api/admin/login' \
            and request.method != 'OPTIONS':
        supplied = request.headers.get('X-Admin-Token', '')
        if not hmac.compare_digest(supplied, _admin_token()):
            return jsonify({'error': 'Unauthorized'}), 401

@app.route('/admin')
def admin_dashboard():
    return render_template('admin.html')

@app.route('/api/admin/stats')
def admin_stats():
    from data.db import get_connection, is_db_available
    stats = {
        'total_sessions': 0, 'bot_resolved': 0, 'escalated': 0,
        'open_tickets': 0, 'active_now': 0, 'avg_session_time': '—',
        'sentiment_trend': [],
        'sentiment_counts': {'positive': 0, 'negative': 0, 'neutral': 0}
    }
    if is_db_available():
        try:
            conn = get_connection()
            with conn.cursor() as cur:
                cur.execute("SELECT COUNT(*) FROM sessions")
                stats['total_sessions'] = cur.fetchone()[0]
                cur.execute("SELECT COUNT(*) FROM sessions WHERE is_escalated=TRUE")
                stats['escalated'] = cur.fetchone()[0]
                stats['bot_resolved'] = stats['total_sessions'] - stats['escalated']
                cur.execute("SELECT COUNT(*) FROM tickets WHERE status='open'")
                stats['open_tickets'] = cur.fetchone()[0]
                # Active in last 5 min
                cur.execute("SELECT COUNT(*) FROM sessions WHERE last_activity > NOW() - INTERVAL '5 minutes'")
                stats['active_now'] = cur.fetchone()[0]
                # Sentiment counts across all sessions
                cur.execute("SELECT sentiment_history FROM sessions WHERE sentiment_history IS NOT NULL")
                pos = neg = neu = 0
                for (hist,) in cur.fetchall():
                    for s in (hist or []):
                        sent = s.get('sentiment', 'NEUTRAL').upper()
                        if sent == 'POSITIVE':   pos += 1
                        elif sent == 'NEGATIVE': neg += 1
                        else:                    neu += 1
                stats['sentiment_counts'] = {'positive': pos, 'negative': neg, 'neutral': neu}
                # Sentiment trend (last 24h by hour)
                cur.execute("""
                    SELECT DATE_TRUNC('hour', last_activity) as hr,
                           sentiment_history
                    FROM sessions
                    WHERE last_activity > NOW() - INTERVAL '24 hours'
                    ORDER BY hr
                """)
                rows = cur.fetchall()
                trend_map = {}
                for row in rows:
                    hr = str(row[0])[:16] if row[0] else 'unknown'
                    history = row[1] or []
                    if hr not in trend_map:
                        trend_map[hr] = {'hour': hr, 'positive': 0, 'negative': 0, 'neutral': 0}
                    for s in history:
                        sent = s.get('sentiment', 'NEUTRAL').upper()
                        if sent == 'POSITIVE':   trend_map[hr]['positive'] += 1
                        elif sent == 'NEGATIVE': trend_map[hr]['negative'] += 1
                        else:                    trend_map[hr]['neutral']  += 1
                stats['sentiment_trend'] = list(trend_map.values())
        except Exception as e:
            print(f"⚠️ Stats error: {e}")
    return jsonify(stats)

@app.route('/api/admin/sessions')
def admin_sessions():
    from data.db import get_connection, is_db_available
    if is_db_available():
        try:
            conn = get_connection()
            with conn.cursor() as cur:
                cur.execute("""
                    SELECT session_id, conversation_history, sentiment_history,
                           is_escalated, last_activity
                    FROM sessions ORDER BY last_activity DESC
                """)
                cols = ['session_id','conversation_history','sentiment_history','is_escalated','last_activity']
                rows = []
                for r in cur.fetchall():
                    d = dict(zip(cols, r))
                    if d['last_activity']:
                        d['last_activity'] = d['last_activity'].timestamp()
                    rows.append(d)
                return jsonify(rows)
        except Exception as e:
            print(f"⚠️ Sessions fetch error: {e}")
    return jsonify([])

@app.route('/api/admin/session/<session_id>')
def admin_session_detail(session_id):
    from data.db import get_connection, is_db_available
    if is_db_available():
        try:
            conn = get_connection()
            with conn.cursor() as cur:
                cur.execute("""
                    SELECT session_id, conversation_history, sentiment_history, is_escalated
                    FROM sessions WHERE session_id=%s
                """, (session_id,))
                row = cur.fetchone()
                if row:
                    return jsonify({
                        'session_id': row[0],
                        'conversation_history': row[1] or [],
                        'sentiment_history': row[2] or [],
                        'is_escalated': row[3]
                    })
        except Exception as e:
            print(f"⚠️ Session detail error: {e}")
    return jsonify({'session_id': session_id, 'conversation_history': [], 'is_escalated': False})

@app.route('/api/admin/session/<session_id>', methods=['DELETE'])
def admin_delete_session(session_id):
    from data.db import get_connection, is_db_available
    if is_db_available():
        try:
            conn = get_connection()
            with conn.cursor() as cur:
                cur.execute("DELETE FROM sessions WHERE session_id=%s", (session_id,))
        except Exception as e:
            print(f"⚠️ Delete session error: {e}")
    return jsonify({'success': True})

@app.route('/api/admin/sessions', methods=['DELETE'])
def admin_delete_all_sessions():
    from data.db import get_connection, is_db_available
    if is_db_available():
        try:
            conn = get_connection()
            with conn.cursor() as cur:
                cur.execute("DELETE FROM tickets")
                cur.execute("DELETE FROM sessions")
        except Exception as e:
            print(f"⚠️ Delete all sessions error: {e}")
    return jsonify({'success': True})

@app.route('/api/admin/tickets')
def admin_tickets():
    from data.ticket_service import get_open_tickets
    status_filter = request.args.get('status', 'all')
    tickets = get_open_tickets()
    if status_filter != 'all':
        tickets = [t for t in tickets if t['status'] == status_filter]
    for t in tickets:
        if t.get('created_at'):
            t['created_at'] = str(t['created_at'])
        t.pop('conversation_history', None)
    return jsonify(tickets)

@app.route('/api/admin/ticket/<ticket_id>/resolve', methods=['POST'])
def admin_resolve_ticket(ticket_id):
    from data.ticket_service import resolve_ticket
    resolve_ticket(ticket_id)
    return jsonify({'success': True})

@app.route('/api/admin/ticket/<ticket_id>/assign', methods=['POST'])
def admin_assign_ticket(ticket_id):
    from data.ticket_service import assign_ticket
    data     = request.get_json() or {}
    agent_id = data.get('agent_id')
    if agent_id and is_db_available():
        try:
            conn = get_connection()
            with conn.cursor() as cur:
                cur.execute("""
                    UPDATE tickets SET status='assigned', assigned_to=%s
                    WHERE ticket_id=%s
                """, (agent_id, ticket_id))
        except Exception as e:
            print(f"⚠️ Manual assign error: {e}")
    else:
        assign_ticket(ticket_id)
    return jsonify({'success': True})

@app.route('/api/admin/agents')
def admin_agents():
    from data.db import get_connection, is_db_available
    if is_db_available():
        try:
            conn = get_connection()
            with conn.cursor() as cur:
                cur.execute("""
                    SELECT a.agent_id, a.name, a.is_online,
                           COUNT(t.ticket_id) as open_tickets
                    FROM agents a
                    LEFT JOIN tickets t ON t.assigned_to=a.agent_id AND t.status='assigned'
                    GROUP BY a.agent_id, a.name, a.is_online
                    ORDER BY a.name
                """)
                cols = ['agent_id','name','is_online','open_tickets']
                return jsonify([dict(zip(cols, r)) for r in cur.fetchall()])
        except Exception as e:
            print(f"⚠️ Agents fetch error: {e}")
    return jsonify([])

DEMO_AGENTS = {'AGT001': 'Kanav', 'AGT002': 'Varad'}

@app.route('/api/admin/agent/login', methods=['POST'])
def admin_agent_login():
    from data.db import get_connection, is_db_available
    data = request.get_json()
    agent_id = data.get('agent_id')
    password = data.get('password')
    if is_db_available():
        try:
            conn = get_connection()
            with conn.cursor() as cur:
                cur.execute("SELECT name, password FROM agents WHERE agent_id=%s", (agent_id,))
                row = cur.fetchone()
                # `auto` is only honoured here because /api/admin/* already requires a valid admin login
                if row and (data.get('auto') is True or row[1] == password):
                    cur.execute("UPDATE agents SET is_online=TRUE, last_seen=NOW() WHERE agent_id=%s", (agent_id,))
                    return jsonify({'success': True, 'name': row[0]})
        except Exception as e:
            print(f"⚠️ Agent login error: {e}")
    elif data.get('auto') is True and agent_id in DEMO_AGENTS:
        # No database (e.g. the hosted demo): let the signed-in admin go online as a demo agent.
        return jsonify({'success': True, 'name': DEMO_AGENTS[agent_id], 'demo': True})
    return jsonify({'success': False})

@app.route('/api/admin/agent/logout', methods=['POST'])
def admin_agent_logout():
    from data.db import get_connection, is_db_available
    data = request.get_json()
    agent_id = data.get('agent_id')
    if is_db_available() and agent_id:
        try:
            conn = get_connection()
            with conn.cursor() as cur:
                cur.execute("UPDATE agents SET is_online=FALSE WHERE agent_id=%s", (agent_id,))
        except Exception as e:
            print(f"⚠️ Agent logout error: {e}")
    return jsonify({'success': True})

@app.route('/api/admin/escalation-config')
def get_escalation_config_route():
    from data.ticket_service import get_escalation_config
    return jsonify(get_escalation_config())

@app.route('/api/admin/escalation-config', methods=['POST'])
def set_escalation_config_route():
    from data.ticket_service import update_escalation_config
    d = request.get_json()
    update_escalation_config(
        d.get('failed_response_limit', 5),
        d.get('sentiment_threshold', 0.85),
        d.get('escalate_on_negative', True),
        d.get('escalate_on_keywords', [])
    )
    return jsonify({'success': True})

if __name__ == '__main__':
    print("🚀 Starting Simple AI Assistant...")
    print("🌐 Access at: http://localhost:5002")
    print("🔧 E-commerce interface at: http://localhost:5002/ecommerce")
    
    # Initialize memory system
    if MEMORY_AVAILABLE and session_manager:
        storage_info = session_manager.get_storage_info()
        print(f"🧠 Memory system ready: {storage_info['storage_type']} storage")
        print(f"📁 Storage path: {storage_info.get('storage_path', 'N/A')}")
        
        # Cleanup old sessions on startup
        cleaned = session_manager.cleanup_expired_sessions(24)  # 24 hours
        if cleaned > 0:
            print(f"🧹 Cleaned up {cleaned} expired sessions")
    else:
        print("⚠️ Using simple in-memory session storage")
    
    # Initialize TTS engine
    if TTS_AVAILABLE:
        print("🎤 Initializing TTS engine...")
        if initialize_tts():
            voice_info = get_voice_info()
            print(f"✅ TTS ready: {voice_info.get('voice_name', 'Default voice')}")
        else:
            print("⚠️ TTS initialization failed - running without voice")
    else:
        print("⚠️ TTS not available - running in text-only mode")
    
    socketio.run(app, debug=True, host='0.0.0.0', port=5002, allow_unsafe_werkzeug=True)