"""
Production-ready Flask application for RVCE Campus Store
Optimized for global deployment with proper configuration
"""

from flask import Flask, render_template, request, jsonify
from flask_socketio import SocketIO, emit
import json
import time
import os
from dotenv import load_dotenv
import logging
from logging.handlers import RotatingFileHandler

# Load environment variables
load_dotenv()

# Configure logging for production
if not os.path.exists('logs'):
    os.makedirs('logs')

logging.basicConfig(
    level=logging.INFO,
    format='%(asctime)s %(levelname)s: %(message)s [in %(pathname)s:%(lineno)d]',
    handlers=[
        RotatingFileHandler('logs/app.log', maxBytes=10240000, backupCount=10),
        logging.StreamHandler()
    ]
)

# Import sentiment analysis - prioritize local analysis
try:
    from services.local_sentiment import analyze_local_sentiment
    SENTIMENT_AVAILABLE = True
    SENTIMENT_SERVICE = "Local Rules-Based"
    logging.info("✅ Local sentiment analysis loaded")
    
    def analyze_message_sentiment(message):
        return analyze_local_sentiment(message)
    
    def is_sentiment_available():
        return True
    
    def get_sentiment_status():
        return {'available': True, 'service': 'Local Rules-Based Analysis', 'region': 'N/A'}
        
except ImportError as e:
    logging.warning(f"⚠️ Local sentiment analysis not available: {e}")
    SENTIMENT_AVAILABLE = False
    SENTIMENT_SERVICE = "None"
    
    def analyze_message_sentiment(message):
        return {'analysis_available': False}
    
    def is_sentiment_available():
        return False
    
    def get_sentiment_status():
        return {'available': False, 'service': 'Not configured'}

# Flask app configuration
app = Flask(__name__)
app.config['SECRET_KEY'] = os.environ.get('SECRET_KEY', 'production-secret-key-change-this')
app.config['DEBUG'] = os.environ.get('FLASK_DEBUG', 'False').lower() == 'true'

# Production-ready SocketIO configuration
socketio = SocketIO(
    app, 
    cors_allowed_origins=os.environ.get('CORS_ORIGINS', "*"),
    logger=True,
    engineio_logger=True
)

# Simple in-memory session storage (consider Redis for production scaling)
sessions = {}

def load_faq_data():
    """Load FAQ data with error handling"""
    try:
        with open('datasets/ai_customer_support_data.json', 'r') as f:
            data = json.load(f)
            logging.info(f"✅ Loaded {len(data)} FAQ entries")
            return data
    except Exception as e:
        logging.error(f"❌ Failed to load FAQ data: {e}")
        return []

def load_customer_orders():
    """Load customer orders with error handling"""
    try:
        with open('datasets/customer_order_dataset.json', 'r') as f:
            data = json.load(f)
            logging.info(f"✅ Loaded {len(data)} customer records")
            return data
    except Exception as e:
        logging.error(f"❌ Failed to load customer orders: {e}")
        return []

# Load data on startup
faq_data = load_faq_data()
customer_orders = load_customer_orders()

def find_customer_by_id(customer_id):
    """Find customer by ID with flexible matching"""
    customer_id = customer_id.upper().strip()
    
    # Try exact match first
    for customer in customer_orders:
        if customer.get('customer_id', '').upper() == customer_id:
            return customer
    
    # Try partial match
    for customer in customer_orders:
        cust_id = customer.get('customer_id', '').upper()
        if customer_id in cust_id or cust_id in customer_id:
            return customer
    
    return None

def find_order_by_id(order_id):
    """Find order by ID across all customers"""
    order_id = order_id.upper().strip()
    
    for customer in customer_orders:
        for order in customer.get('orders', []):
            if order.get('order_id', '').upper() == order_id:
                return order, customer
    
    return None, None

def extract_ids_from_message(message):
    """Extract customer IDs and order IDs from message"""
    import re
    
    customer_matches = re.findall(r'CUST\d+', message.upper())
    order_matches = re.findall(r'ORD\d+', message.upper())
    
    if not customer_matches and not order_matches:
        numbers = re.findall(r'\b\d{4,6}\b', message)
        message_lower = message.lower()
        
        for number in numbers:
            if any(word in message_lower for word in ['customer', 'cust', 'user']):
                if len(number) <= 4:
                    customer_matches.append(f"CUST{number.zfill(4)}")
            elif any(word in message_lower for word in ['order', 'ord', 'track', 'status']):
                if len(number) >= 4:
                    order_matches.append(f"ORD{number}")
    
    return customer_matches, order_matches

def get_enhanced_response_with_sentiment(message, sentiment_analysis):
    """Get response adjusted for customer sentiment"""
    base_response = get_simple_response(message)
    
    if not sentiment_analysis.get('analysis_available'):
        return base_response
    
    sentiment_data = sentiment_analysis.get('sentiment')
    if not sentiment_data:
        return base_response
    
    sentiment = sentiment_data.get('sentiment')
    tone_adjustment = sentiment_analysis.get('tone_adjustment', 'neutral')
    should_escalate = sentiment_analysis.get('should_escalate', False)
    
    if (tone_adjustment == 'empathetic' or tone_adjustment == 'urgent_empathetic') and sentiment == 'NEGATIVE':
        empathetic_prefix = "I understand this must be frustrating for you. "
        if should_escalate or tone_adjustment == 'urgent_empathetic':
            escalation_note = "\n\n🚨 **Priority Support**: I'm flagging this for immediate attention from our support team."
            base_response = empathetic_prefix + base_response + escalation_note
        else:
            base_response = empathetic_prefix + base_response
    
    elif tone_adjustment == 'enthusiastic' and sentiment == 'POSITIVE':
        if "thank" in message.lower() or "great" in message.lower():
            base_response = "I'm so glad I could help! 😊 " + base_response
    
    elif tone_adjustment == 'careful' and sentiment == 'MIXED':
        clarifying_suffix = "\n\nPlease let me know if you need any clarification or have additional concerns."
        base_response = base_response + clarifying_suffix
    
    return base_response

def get_simple_response(message):
    """Enhanced rule-based responses for RVCE Campus Store"""
    message_lower = message.lower()
    
    # Extract customer and order IDs
    customer_ids, order_ids = extract_ids_from_message(message)
    
    # Handle specific customer lookup
    if customer_ids:
        customer_id = customer_ids[0]
        customer = find_customer_by_id(customer_id)
        
        if customer:
            name = customer.get('name', 'Customer')
            orders = customer.get('orders', [])
            
            response = f"📋 **Customer Details for {customer_id}:**\n\n"
            response += f"👤 **Name:** {name}\n"
            response += f"📦 **Total Orders:** {len(orders)}\n\n"
            
            if orders:
                response += "**Recent Orders:**\n"
                for i, order in enumerate(orders[-3:], 1):
                    status_emoji = "🚚" if order.get('status') == 'In Transit' else "✅" if order.get('status') == 'Delivered' else "↩️" if order.get('status') == 'Returned' else "📦"
                    response += f"{i}. {status_emoji} **{order.get('order_id')}** - {order.get('product')} (₹{order.get('amount', 0):,})\n"
                    response += f"   Status: {order.get('status')} | Platform: {order.get('platform')} | Payment: {order.get('payment_mode')}\n\n"
            
            response += "Need help with any specific order? Just ask!"
            return response
        else:
            return f"❌ Sorry, I couldn't find customer {customer_id} in our RVCE campus store records.\n\n💡 **Please check the customer ID and try again.**\n\n📋 **Valid customer ID examples:**\n• CUST0001 (Isha - 2 orders)\n• CUST0002 (Riya - 3 orders)\n• CUST0003 (Arjun - 4 orders)\n• CUST0007 (Aditya - 2 orders)\n\n🔍 **Tip:** Customer IDs are in format CUST0001 to CUST0050. Make sure to include 'CUST' before the numbers!"
    
    # Handle specific order lookup
    if order_ids:
        order_id = order_ids[0]
        order, customer = find_order_by_id(order_id)
        
        if order and customer:
            status_emoji = "🚚" if order.get('status') == 'In Transit' else "✅" if order.get('status') == 'Delivered' else "↩️" if order.get('status') == 'Returned' else "📦"
            
            response = f"📦 **Order Details for {order_id}:**\n\n"
            response += f"{status_emoji} **Status:** {order.get('status')}\n"
            response += f"🛍️ **Product:** {order.get('product')}\n"
            response += f"💰 **Amount:** ₹{order.get('amount', 0):,}\n"
            response += f"💳 **Payment:** {order.get('payment_mode')}\n"
            response += f"🏪 **Platform:** {order.get('platform')}\n"
            response += f"👤 **Customer:** {customer.get('name')} ({customer.get('customer_id')})\n\n"
            
            if order.get('status') == 'In Transit':
                response += "🚚 Your order is on the way! You'll receive updates as it progresses."
            elif order.get('status') == 'Delivered':
                response += "✅ Great! Your order has been delivered successfully."
            elif order.get('status') == 'Returned':
                response += "↩️ This order has been returned. If you need a refund update, let me know!"
            
            return response
        else:
            return f"❌ Sorry, I couldn't find order {order_id} in our RVCE campus store records.\n\n💡 **Please check the order ID and try again.**\n\n📋 **Valid order ID examples:**\n• ORD54582 (Groceries - In Transit)\n• ORD63640 (Shoes - Delivered)\n• ORD90495 (Burger - Delivered)\n• ORD82776 (Burger - Returned)\n\n🔍 **Tip:** Order IDs are usually in your email confirmation. Make sure to include 'ORD' before the numbers!"
    
    # Product-specific help responses
    if any(word in message_lower for word in ['tv', 'smart tv', 'lg', 'peripheral', 'compatibility', 'television', 'tv setup']):
        return "📺 **Smart TV Setup Help:**\n\n1️⃣ **Network check** - Ensure all devices are on the same WiFi network\n2️⃣ **Update firmware** - Update your TV's firmware to latest version\n3️⃣ **Restart devices** - Restart both TV and connected devices\n4️⃣ **Try different ports** - Use different HDMI ports if using wired connections\n5️⃣ **Check interference** - Look for interference from other wireless devices\n\n🔧 Still having issues? Our tech support team can help!"
    
    if any(word in message_lower for word in ['gopro', 'camera', 'hero', 'how does gopro work', 'gopro works']) or ('setup' in message_lower and any(word in message_lower for word in ['gopro', 'camera'])):
        return "🎥 **GoPro Setup Help:**\n\n1️⃣ **Charge the device** - Ensure your GoPro is fully charged\n2️⃣ **Download GoPro app** - Get the latest GoPro app on your phone\n3️⃣ **Enable connectivity** - Turn on Bluetooth and WiFi on your phone\n4️⃣ **Follow pairing** - Use the in-app pairing instructions\n5️⃣ **Troubleshooting** - If issues persist, reset the camera by holding the mode button for 10 seconds\n\n📱 Need more help? Check the GoPro support section in our app!"
    
    # General greetings
    if any(word in message_lower for word in ['hello', 'hi', 'hey', 'good morning', 'good afternoon']):
        return "Hello! I'm SupportX AI, your RVCE Campus Store assistant! I can help you with:\n\n📦 Order tracking (provide order ID like ORD12345)\n👤 Customer details (provide customer ID like CUST0001)\n↩️ Returns and refunds\n💰 Billing questions\n📚 Textbooks and study materials\n💻 Electronics and gadgets\n🎓 Student discounts\n🔧 Technical support (GoPro, laptops, software)\n\nWhat can I assist you with today?"
    
    # Default response
    return "I'm SupportX AI, here to help with your RVCE campus shopping needs! 🎯\n\n**I can help you with:**\n📦 **Order tracking** - Say 'Track ORD12345'\n👤 **Customer details** - Say 'Details of CUST0001'\n🎥 **Tech support** - Ask 'How does GoPro work?'\n💻 **Device help** - Say 'Laptop not working'\n📚 **Product info** - Ask about textbooks, electronics\n🎓 **Student discounts** - Ask about available offers\n↩️ **Returns & refunds** - Get help with returns\n💰 **Billing questions** - Resolve payment issues\n\n💡 **Quick tip:** Be specific about what you need help with, and I'll provide detailed step-by-step guidance!\n\n**What would you like assistance with today?**"

# Routes
@app.route('/')
def index():
    return render_template('ecommerce_simple.html')

@app.route('/health')
def health_check():
    """Health check endpoint for load balancers"""
    return jsonify({
        'status': 'healthy',
        'timestamp': time.time(),
        'version': '1.0.0',
        'sentiment_available': SENTIMENT_AVAILABLE
    })

@app.route('/api/sentiment/status')
def sentiment_status():
    """API endpoint to check sentiment analysis status"""
    return jsonify(get_sentiment_status())

@socketio.on('connect')
def handle_connect():
    logging.info(f"Client connected: {request.sid}")
    emit('connection_confirmed', {'status': 'connected', 'session_id': request.sid})

@socketio.on('disconnect')
def handle_disconnect():
    logging.info(f"Client disconnected: {request.sid}")

@socketio.on('user_message')
def handle_user_message(data):
    try:
        message = data.get('message', '').strip()
        session_id = data.get('session_id') or request.sid
        
        logging.info(f"📝 Message from {session_id}: '{message}'")
        
        if not message:
            emit('bot_message', {"message": "I didn't receive any message. Could you please try again?"})
            return
        
        # Analyze sentiment if available
        sentiment_analysis = None
        if SENTIMENT_AVAILABLE:
            try:
                sentiment_analysis = analyze_message_sentiment(message)
                if sentiment_analysis.get('sentiment'):
                    sentiment_info = sentiment_analysis['sentiment']
                    logging.info(f"📊 Sentiment: {sentiment_info['sentiment']} (confidence: {max(sentiment_info['confidence_scores'].values()):.2f})")
            except Exception as e:
                logging.error(f"⚠️ Sentiment analysis error: {e}")
                sentiment_analysis = {'analysis_available': False}
        
        # Get response
        if sentiment_analysis and sentiment_analysis.get('analysis_available'):
            response = get_enhanced_response_with_sentiment(message, sentiment_analysis)
        else:
            response = get_simple_response(message)
        
        # Store in session
        if session_id not in sessions:
            sessions[session_id] = {'messages': [], 'sentiment_history': []}
        
        message_data = {
            'user': message,
            'bot': response,
            'timestamp': time.time()
        }
        
        if sentiment_analysis and sentiment_analysis.get('sentiment'):
            message_data['sentiment'] = sentiment_analysis['sentiment']['sentiment']
            message_data['sentiment_confidence'] = max(sentiment_analysis['sentiment']['confidence_scores'].values())
        
        sessions[session_id]['messages'].append(message_data)
        
        # Prepare response
        response_data = {
            'message': response,
            'conversation_state': 'active',
            'is_human_flow': True
        }
        
        if sentiment_analysis and sentiment_analysis.get('sentiment'):
            response_data['sentiment_detected'] = {
                'sentiment': sentiment_analysis['sentiment']['sentiment'],
                'confidence': max(sentiment_analysis['sentiment']['confidence_scores'].values()),
                'should_escalate': sentiment_analysis.get('should_escalate', False)
            }
        
        emit('bot_message', response_data)
        
    except Exception as e:
        logging.error(f"❌ Error processing message: {e}")
        emit('bot_message', {
            "message": "I'm sorry, I encountered an issue. Could you please try again?"
        })

@socketio.on('clear_session')
def handle_clear_session():
    session_id = request.sid
    if session_id in sessions:
        del sessions[session_id]
    
    emit('session_cleared', {
        'message': 'Session cleared successfully',
        'session_id': session_id,
        'fresh_start': True
    })

if __name__ == '__main__':
    port = int(os.environ.get('PORT', 5002))
    host = os.environ.get('HOST', '0.0.0.0')
    
    logging.info(f"🚀 Starting RVCE Campus Store - Production Mode")
    logging.info(f"🌐 Access at: http://{host}:{port}")
    
    socketio.run(app, debug=app.config['DEBUG'], host=host, port=port)