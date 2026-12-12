import json
import os
import ssl
import urllib.error
import urllib.request
from typing import Any, Dict, List, Optional

# The Google SDK (google-generativeai -> protobuf/grpc) fails to import on newer Python
# versions with a TypeError, which used to take the whole app down. We talk to the
# providers over plain HTTPS instead, so there are no SDK dependencies at all.

try:  # python.org builds on macOS ship without root certs; certifi gives a proper CA bundle
    import certifi
    _SSL_CONTEXT = ssl.create_default_context(cafile=certifi.where())
except Exception:
    _SSL_CONTEXT = ssl.create_default_context()

GEMINI_URL = "https://generativelanguage.googleapis.com/v1beta/models/{model}:generateContent"
GROQ_URL = "https://api.groq.com/openai/v1/chat/completions"
XAI_URL = "https://api.x.ai/v1/chat/completions"

GENERAL_SYSTEM_PROMPT = """You are SupportX AI, a capable, friendly general-purpose assistant that lives inside a customer-support chat for an online store.

Answer the user's question directly and helpfully, the way ChatGPT or Gemini would: clear, accurate, and as detailed as the question deserves (a short answer for a simple question, a fuller explanation or steps for a complex one). Use short paragraphs or bullet points when it helps readability.

Rules:
- Do NOT introduce yourself, list what the store can do, or steer the conversation back to the store unless the user asks about the store.
- You cannot browse the web or see live data (weather, news, scores, prices). For those, say so in one short sentence and then give genuinely useful general information (typical conditions for the place and season, where to check live, etc.).
- You CAN look up orders: the system fetches them from the store database whenever the user gives an order ID (format ORD12345). If a "STORE DATA" block is provided below, treat it as the only source of truth about that order and use it. Never invent order details, statuses, refund timelines or policies. If no data is provided and the user asks about an order, ask for the order ID.
- If the user is frustrated or insisting on help with an order, be brief, empathetic and concrete (use the STORE DATA if present); do not lecture or repeat the same text.
- If you are unsure, say so rather than guessing."""


class LLMService:
    """Provider-agnostic chat client (Gemini, Groq, xAI) over plain HTTPS with automatic failover."""

    def __init__(self):
        self.providers: List[Dict[str, str]] = []
        gemini_key = (os.getenv('GEMINI_API_KEY') or '').strip()
        grok_key = (os.getenv('GROK_API_KEY') or '').strip()
        groq_key = (os.getenv('GROQ_API_KEY') or '').strip()

        if gemini_key.startswith('AIza'):
            self.providers.append({'name': 'gemini', 'key': gemini_key,
                                   'model': os.getenv('GEMINI_MODEL', 'gemini-2.5-flash')})
        # A key starting with "gsk_" is a *Groq* key (even if stored as GROK_API_KEY);
        # xAI/Grok keys start with "xai-". Sending one to the other service gives a 400.
        for key in (groq_key, grok_key):
            if key.startswith('gsk_') and not any(p['key'] == key for p in self.providers):
                self.providers.append({'name': 'groq', 'key': key,
                                       'model': os.getenv('GROQ_MODEL', 'openai/gpt-oss-120b')})
        if grok_key.startswith('xai-'):
            self.providers.append({'name': 'xai', 'key': grok_key, 'model': 'grok-3-mini'})

        self.is_available = bool(self.providers)
        self.provider = self.providers[0]['name'] if self.providers else None
        self.last_error: Optional[str] = None

        if self.is_available:
            print(f"🔍 LLM Status: ✅ providers in order: {', '.join(p['name'] for p in self.providers)}")
        else:
            print("⚠️ No LLM key configured - using rule-based fallback")

    # ── transport ────────────────────────────────────────────────────────────
    @staticmethod
    def _post(url: str, headers: Dict[str, str], payload: Dict[str, Any], timeout: int = 25) -> Dict[str, Any]:
        req = urllib.request.Request(url, data=json.dumps(payload).encode('utf-8'),
                                     headers={'Content-Type': 'application/json', 'User-Agent': 'supportx-ai/1.0', **headers}, method='POST')
        with urllib.request.urlopen(req, timeout=timeout, context=_SSL_CONTEXT) as resp:
            return json.loads(resp.read().decode('utf-8'))

    def _call_provider(self, p: Dict[str, str], system: str, turns: List[Dict[str, str]],
                       max_tokens: int, temperature: float) -> str:
        if p['name'] == 'gemini':
            payload = {
                'system_instruction': {'parts': [{'text': system}]},
                'contents': [{'role': 'user' if t['role'] == 'user' else 'model',
                              'parts': [{'text': t['content']}]} for t in turns],
                'generationConfig': {
                    'maxOutputTokens': max_tokens,
                    'temperature': temperature,
                    # 2.5 "thinking" tokens would otherwise eat the output budget and truncate answers
                    'thinkingConfig': {'thinkingBudget': 0},
                },
            }
            data = self._post(GEMINI_URL.format(model=p['model']), {'x-goog-api-key': p['key']}, payload)
            parts = data['candidates'][0]['content']['parts']
            return ''.join(part.get('text', '') for part in parts).strip()

        payload = {
            'model': p['model'],
            'messages': [{'role': 'system', 'content': system}] + turns,
            'max_tokens': max_tokens,
            'temperature': temperature,
        }
        url = GROQ_URL if p['name'] == 'groq' else XAI_URL
        data = self._post(url, {'Authorization': f"Bearer {p['key']}"}, payload)
        return data['choices'][0]['message']['content'].strip()

    def _chat(self, system: str, turns: List[Dict[str, str]], max_tokens: int = 1024,
              temperature: float = 0.6) -> Optional[str]:
        """Try each configured provider in order; return the first non-empty answer, else None."""
        for p in self.providers:
            try:
                text = self._call_provider(p, system, turns, max_tokens, temperature)
                if text:
                    self.provider = p['name']
                    return text
            except urllib.error.HTTPError as e:
                self.last_error = f"{p['name']}: HTTP {e.code}"
                print(f"⚠️ LLM {p['name']} failed: HTTP {e.code}")
            except Exception as e:
                self.last_error = f"{p['name']}: {e}"
                print(f"⚠️ LLM {p['name']} failed: {e}")
        return None

    # ── conversation analysis ────────────────────────────────────────────────
    def analyze_conversation_context(self, message: str, conversation_state: Dict[str, Any]) -> Dict[str, Any]:
        """Use LLM to analyze conversation context and extract information"""
        if not self.is_available:
            return self._fallback_analysis(message, conversation_state)
        prompt = self._build_analysis_prompt(message, conversation_state)
        text = self._chat("You analyse customer-service messages and reply with JSON only.",
                          [{'role': 'user', 'content': prompt}], max_tokens=400, temperature=0.2)
        if text:
            return self._parse_analysis_response(text)
        return self._fallback_analysis(message, conversation_state)

    def _build_analysis_prompt(self, message: str, conversation_state: Dict[str, Any]) -> str:
        """Build prompt for conversation context analysis"""
        
        current_state = conversation_state.get('current_state', 'greeting')
        situation_context = conversation_state.get('situation_context', {})
        missing_info = conversation_state.get('missing_info', [])
        
        prompt = f"""You are analyzing a customer service conversation to understand the situation and extract key information.

CURRENT CONVERSATION STATE: {current_state}
EXISTING CONTEXT: {situation_context}
MISSING INFORMATION: {missing_info}

CUSTOMER MESSAGE: "{message}"

Please analyze this message and respond with ONLY a JSON object containing:

{{
    "detected_situation": "wrong_item|delivery_issue|refund_request|order_inquiry|product_question|general_chat",
    "extracted_info": {{
        "order_number": "if mentioned",
        "expected_item": "what they ordered",
        "received_item": "what they got instead", 
        "expected_date": "when they expected delivery",
        "product_name": "product they're asking about",
        "resolution_preference": "refund|replacement|exchange"
    }},
    "is_contextual_response": true/false,
    "emotional_tone": "frustrated|disappointed|neutral|happy",
    "topic_switch": true/false
}}

Only include fields in extracted_info that are clearly mentioned. Use null for missing values.

Examples:
"I ordered apples but got bananas" → {{"detected_situation": "wrong_item", "extracted_info": {{"expected_item": "apples", "received_item": "bananas"}}, "emotional_tone": "disappointed"}}

"Order 123" → {{"is_contextual_response": true, "extracted_info": {{"order_number": "123"}}}}

"I want a refund" → {{"detected_situation": "refund_request", "extracted_info": {{"resolution_preference": "refund"}}}}"""

        return prompt
    
    def _parse_analysis_response(self, response_text: str) -> Dict[str, Any]:
        """Parse LLM analysis response"""
        try:
            import json
            # Try to extract JSON from response
            start_idx = response_text.find('{')
            end_idx = response_text.rfind('}') + 1
            
            if start_idx >= 0 and end_idx > start_idx:
                json_str = response_text[start_idx:end_idx]
                analysis = json.loads(json_str)
                
                # Clean up the analysis
                extracted_info = analysis.get('extracted_info', {})
                # Remove null values
                extracted_info = {k: v for k, v in extracted_info.items() if v is not None and v != "null"}
                analysis['extracted_info'] = extracted_info
                
                return analysis
            else:
                return self._fallback_analysis_result()
                
        except Exception as e:
            print(f"Error parsing LLM analysis: {e}")
            return self._fallback_analysis_result()
    
    def _fallback_analysis(self, message: str, conversation_state: Dict[str, Any]) -> Dict[str, Any]:
        """Fallback analysis when LLM is not available"""
        message_lower = message.lower()
        
        # Basic situation detection
        detected_situation = "general_chat"
        extracted_info = {}
        
        # Wrong item detection
        if any(phrase in message_lower for phrase in [
            "wrong item", "got the wrong", "received wrong", "not what i ordered",
            "ordered", "but got", "instead of"
        ]):
            detected_situation = "wrong_item"
            
        # Delivery issue detection
        elif any(phrase in message_lower for phrase in [
            "delivery", "not arrived", "where is", "late", "delayed"
        ]):
            detected_situation = "delivery_issue"
            
        # Refund detection
        elif any(phrase in message_lower for phrase in [
            "refund", "money back", "cancel", "return"
        ]):
            detected_situation = "refund_request"
            
        # Order number extraction
        words = message.split()
        for word in words:
            if word.isdigit() and len(word) >= 3:
                extracted_info['order_number'] = word
                break
        
        return {
            'detected_situation': detected_situation,
            'extracted_info': extracted_info,
            'is_contextual_response': len(message.strip()) < 10,
            'emotional_tone': 'neutral',
            'topic_switch': False
        }
    
    def _fallback_analysis_result(self) -> Dict[str, Any]:
        """Default analysis result"""
        return {
            'detected_situation': 'general_chat',
            'extracted_info': {},
            'is_contextual_response': False,
            'emotional_tone': 'neutral',
            'topic_switch': False
        }
    
    def generate_response(self, message: str, context: Dict[str, Any]) -> str:
        """Generate a response using the LLM service - alias for generate_human_like_response"""
        return self.generate_human_like_response(message, context)

    @staticmethod
    def _history_to_turns(history: List[Dict[str, Any]], limit: int = 8) -> List[Dict[str, str]]:
        """Convert stored conversation history ({'user':..,'bot':..} or sender/message dicts) to chat turns."""
        turns: List[Dict[str, str]] = []
        for msg in (history or [])[-limit:]:
            if not isinstance(msg, dict):
                continue
            u = msg.get('user') if 'user' in msg else (msg.get('message') if msg.get('sender') == 'user' else None)
            b = msg.get('bot') if 'bot' in msg else (msg.get('message') if msg.get('sender') == 'bot' else None)
            if u:
                turns.append({'role': 'user', 'content': str(u)})
            if b:
                turns.append({'role': 'assistant', 'content': str(b)})
        return turns

    def answer_general(self, message: str, context: Dict[str, Any]) -> Optional[str]:
        """Answer like a general-purpose assistant using recent history. Returns None if every provider fails."""
        if not self.is_available:
            return None
        turns = self._history_to_turns(context.get('conversation_history', []))
        # Merge consecutive same-role turns (strict alternation) and end on the new user message
        merged: List[Dict[str, str]] = []
        for t in turns + [{'role': 'user', 'content': message}]:
            if merged and merged[-1]['role'] == t['role']:
                merged[-1]['content'] += "\n" + t['content']
            else:
                merged.append(dict(t))
        if merged[0]['role'] != 'user':
            merged = merged[1:]
        system = GENERAL_SYSTEM_PROMPT
        if context.get('store_context'):
            system += "\n\nSTORE DATA (from the database, authoritative):\n" + context['store_context']
        return self._chat(system, merged, max_tokens=1024, temperature=0.6)

    def generate_human_like_response(self, message: str, context: Dict[str, Any]) -> str:
        """Like answer_general, but falls back to a canned reply instead of returning None."""
        return self.answer_general(message, context) or self._fallback_response(message, context)

    def _get_tone_guidance(self, message: str, communication_style: str) -> str:
        """Determine appropriate tone based on message content and user style"""
        message_lower = message.lower()
        
        # Detect emotional context
        if any(word in message_lower for word in ["frustrated", "angry", "upset", "disappointed", "terrible", "awful", "hate"]):
            return "empathetic and apologetic, acknowledge their frustration"
        elif any(word in message_lower for word in ["urgent", "asap", "immediately", "emergency", "critical"]):
            return "responsive and action-oriented, show urgency"
        elif any(word in message_lower for word in ["thank", "appreciate", "great", "awesome", "perfect"]):
            return "warm and positive, match their enthusiasm"
        elif any(word in message_lower for word in ["confused", "don't understand", "help", "lost"]):
            return "patient and explanatory, offer clear guidance"
        else:
            return f"{communication_style} and helpful"
    
    def _fallback_response(self, message: str, context: Dict[str, Any]) -> str:
        """Provide human-like fallback responses when Gemini is not available"""
        
        message_lower = message.lower()
        user_name = context.get('user_name', '')
        name_prefix = f"{user_name}, " if user_name else ""
        
        # Technical issues with empathy
        if any(word in message_lower for word in ["internet", "wifi", "connection", "not working", "broken"]):
            return f"{name_prefix}I understand how frustrating connectivity issues can be! Let's try a few quick fixes: restart your router, check all cables are secure, and try connecting a different device. If the problem persists, your internet service provider can run diagnostics. What specific device or service isn't working?"
        
        # Password/login issues with patience
        elif any(word in message_lower for word in ["password", "login", "sign in", "access", "locked out"]):
            return f"{name_prefix}I can definitely help you get back into your account! Try these steps: use the 'Forgot Password' link on the login page, check if Caps Lock is on, or clear your browser cache. If you're still having trouble, I can guide you through account recovery. What's the specific issue you're seeing?"
        
        # General how-to with encouragement
        elif any(word in message_lower for word in ["how to", "how do i", "how can i"]):
            return f"{name_prefix}I'd love to help you figure that out! Could you be more specific about what you're trying to accomplish? I can provide step-by-step guidance once I understand exactly what you need to do."
        
        # Problems with empathy
        elif any(word in message_lower for word in ["problem", "issue", "trouble", "error", "bug", "frustrated"]):
            return f"{name_prefix}I'm really sorry you're experiencing this issue. I want to help you resolve it as quickly as possible. Can you describe exactly what's happening? The more details you can share, the better I can assist you in finding a solution."
        
        # Compliments with warmth
        elif any(word in message_lower for word in ["great", "awesome", "amazing", "perfect", "excellent"]):
            return f"{name_prefix}Thank you so much for the kind words! It really makes my day to hear that. Is there anything else I can help you with today?"
        
        # General questions with enthusiasm
        elif any(word in message_lower for word in ["what is", "tell me about", "explain"]):
            return f"{name_prefix}That's a great question! Unfortunately I'm running in offline mode right now. Try asking me again in a moment and I'll give you a proper answer."
        
        # Default with personality
        else:
            return f"{name_prefix}I'm here to help with whatever you need! I can assist with orders, products, support questions, or just about anything else. What's on your mind today?"