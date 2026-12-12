"""
Ticket creation, assignment, and escalation logic.
"""
import difflib
import re
import uuid
import time
from typing import Optional, Dict, Any
from data.db import get_connection, is_db_available


# ── Escalation config ─────────────────────────────────────────────────────────

def get_escalation_config() -> Dict[str, Any]:
    if is_db_available():
        try:
            conn = get_connection()
            with conn.cursor() as cur:
                cur.execute("""
                    SELECT failed_response_limit, sentiment_threshold,
                           escalate_on_negative, escalate_on_keywords
                    FROM escalation_config WHERE id = 1
                """)
                row = cur.fetchone()
                if row:
                    return {
                        'failed_response_limit': row[0],
                        'sentiment_threshold':   row[1],
                        'escalate_on_negative':  row[2],
                        'escalate_on_keywords':  row[3] or [],
                    }
        except Exception as e:
            print(f"⚠️ Config fetch failed: {e}")
    return {
        'failed_response_limit': 3,
        'sentiment_threshold':   0.85,
        'escalate_on_negative':  True,
        'escalate_on_keywords':  ['speak to human', 'real person', 'human agent',
                                  'talk to someone', 'connect me to agent'],
    }

def update_escalation_config(limit: int, threshold: float,
                              on_negative: bool, keywords: list):
    if not is_db_available():
        return False
    try:
        conn = get_connection()
        with conn.cursor() as cur:
            cur.execute("""
                UPDATE escalation_config
                SET failed_response_limit = %s,
                    sentiment_threshold   = %s,
                    escalate_on_negative  = %s,
                    escalate_on_keywords  = %s
                WHERE id = 1
            """, (limit, threshold, on_negative, keywords))
        return True
    except Exception as e:
        print(f"⚠️ Config update failed: {e}")
        return False


# ── Escalation check ──────────────────────────────────────────────────────────

# Signals that the customer is pressing for help rather than just asking something.
_PRESSURE_RE = re.compile(
    r"\b(still|again|already|urgent(?:ly)?|asap|immediately|right now|hurry|nobody|no one|"
    r"not (?:helping|working|resolved|solved|arrived|received)|waiting|waited|how long|"
    r"keep (?:asking|telling|saying)|(?:i|we) (?:need|want|require) (?:help|this|it|my|a)|"
    r"please help|help me|fix (?:this|it)|resolve (?:this|it)|why (?:is|are|has|have|hasn't|haven't|isn't|aren't)|"
    r"this is (?:the )?(?:\w+ )?time)\b", re.IGNORECASE)
_STORE_CONTEXT_RE = re.compile(
    r"\b(orders?|ord\d+|refunds?|refunded|returns?|cancel\w*|deliver\w*|shipping|parcel|package|payment|"
    r"charged|billing|invoice|product|ticket)\b", re.IGNORECASE)


def detect_pressure(message: str, previous_user_messages: list, sentiment_data: Optional[Dict]) -> bool:
    """
    True when this message is the customer *pressing* for help on an order / store issue:
    insistence wording, repeating the same request, or strong negative sentiment, all within a
    store-help context. A plain question (even a rude one about something unrelated) is not pressure.
    """
    msg = message.lower().strip()
    recent = [m.lower().strip() for m in (previous_user_messages or [])[-3:] if m]

    in_context = bool(_STORE_CONTEXT_RE.search(msg)) or any(_STORE_CONTEXT_RE.search(m) for m in recent)
    if not in_context:
        return False

    if _PRESSURE_RE.search(msg):
        return True
    # repeating (almost) the same message as last turn
    if recent and difflib.SequenceMatcher(None, msg, recent[-1]).ratio() >= 0.85:
        return True
    # strong negative sentiment while chasing an issue
    if sentiment_data and get_escalation_config()['escalate_on_negative']:
        s = sentiment_data.get('sentiment', {})
        if isinstance(s, dict) and s.get('sentiment') == 'NEGATIVE':
            conf = max(s.get('confidence_scores', {}).values(), default=0)
            if conf >= get_escalation_config()['sentiment_threshold']:
                return True
    return False


def asks_for_human(message: str) -> bool:
    msg_lower = message.lower()
    return any(kw.lower() in msg_lower for kw in get_escalation_config()['escalate_on_keywords'])


HUMAN_REQUEST_REPLIES = [
    "I'd be glad to help you right here. Could you tell me what's going on, such as an order ID or the issue you're facing? If I can't sort it out, I'll bring in a human agent.",
    "Happy to help first. What's the issue? Share an order ID or a few details and I'll look into it right away.",
    "I'm still here and want to get this resolved for you. Give me the details (order ID, what went wrong) and I'll do my best. If you still want a person after that, just say so once more and I'll connect you.",
]


def human_request_reply(pressure_count: int) -> str:
    return HUMAN_REQUEST_REPLIES[min(max(pressure_count - 1, 0), len(HUMAN_REQUEST_REPLIES) - 1)]


def should_escalate(session_id: str, message: str,
                    sentiment_data: Optional[Dict],
                    pressure_count: int) -> tuple[bool, str]:
    """
    Returns (should_escalate: bool, reason: str)
    Escalate only when:
      1. the customer explicitly asks for a human (configurable keywords), or
      2. they keep pressing for help on the same issue: `pressure_count` consecutive pressure
         messages (see detect_pressure) reaches the configured limit.
    An unanswered general question, a single complaint or a one-off negative message does NOT escalate.
    """
    cfg = get_escalation_config()
    msg_lower = message.lower()

    # An explicit request for a human does not hand off immediately: the bot gets a few more
    # turns to help first. It escalates once the request has been repeated up to the limit.
    if pressure_count >= cfg['failed_response_limit']:
        return True, 'persistent_pressure'

    return False, ''


# ── Bot retry messages (before escalating) ───────────────────────────────────

BOT_RETRY_MESSAGES = [
    "I'm really sorry you're having trouble — let me try to help you better. Could you give me a bit more detail?",
    "I understand this is frustrating. I'm still here and want to sort this out for you. What specifically can I help with?",
    "I hear you — let me make sure I get this right. Can you tell me more about what's going wrong?",
    "I'm doing my best to help! If you can share a bit more, I'm confident we can figure this out together.",
    "I really want to resolve this for you. One more try — what exactly would you like me to help with?",
]

def get_retry_message(failed_count: int) -> str:
    idx = min(failed_count - 1, len(BOT_RETRY_MESSAGES) - 1)
    return BOT_RETRY_MESSAGES[max(0, idx)]


# ── Ticket management ─────────────────────────────────────────────────────────

def create_ticket(session_id: str, trigger_reason: str) -> Optional[str]:
    """Create a new ticket and return ticket_id."""
    ticket_id = f"TKT{uuid.uuid4().hex[:8].upper()}"
    if is_db_available():
        try:
            conn = get_connection()
            with conn.cursor() as cur:
                # Mark session as escalated
                cur.execute("""
                    UPDATE sessions SET is_escalated = TRUE WHERE session_id = %s
                """, (session_id,))
                # Create ticket
                cur.execute("""
                    INSERT INTO tickets (ticket_id, session_id, status, trigger_reason)
                    VALUES (%s, %s, 'open', %s)
                    ON CONFLICT (ticket_id) DO NOTHING
                """, (ticket_id, session_id, trigger_reason))
            print(f"🎫 Ticket created: {ticket_id} for session {session_id}")
            return ticket_id
        except Exception as e:
            print(f"⚠️ Ticket creation failed: {e}")
    return ticket_id  # return anyway for in-memory use


def assign_ticket(ticket_id: str) -> Optional[Dict]:
    """Find an available agent and assign the ticket. Returns agent dict or None."""
    if not is_db_available():
        return None
    try:
        conn = get_connection()
        with conn.cursor() as cur:
            # Find an online agent with fewest open tickets
            cur.execute("""
                SELECT a.agent_id, a.name
                FROM   agents a
                LEFT JOIN tickets t ON t.assigned_to = a.agent_id AND t.status = 'assigned'
                WHERE  a.is_online = TRUE
                GROUP  BY a.agent_id, a.name
                ORDER  BY COUNT(t.ticket_id) ASC
                LIMIT  1
            """)
            row = cur.fetchone()
            if row:
                agent_id, agent_name = row
                cur.execute("""
                    UPDATE tickets
                    SET status = 'assigned', assigned_to = %s
                    WHERE ticket_id = %s
                """, (agent_id, ticket_id))
                print(f"👤 Ticket {ticket_id} assigned to {agent_name}")
                return {'agent_id': agent_id, 'name': agent_name}
            else:
                print(f"⚠️ No agents online for ticket {ticket_id}")
                return None
    except Exception as e:
        print(f"⚠️ Ticket assignment failed: {e}")
        return None


def resolve_ticket(ticket_id: str):
    if not is_db_available():
        return
    try:
        conn = get_connection()
        with conn.cursor() as cur:
            cur.execute("""
                UPDATE tickets
                SET status = 'resolved', resolved_at = NOW()
                WHERE ticket_id = %s
            """, (ticket_id,))
    except Exception as e:
        print(f"⚠️ Ticket resolve failed: {e}")


def get_open_tickets():
    if not is_db_available():
        return []
    try:
        conn = get_connection()
        with conn.cursor() as cur:
            cur.execute("""
                SELECT t.ticket_id, t.session_id, t.status,
                       t.trigger_reason, t.created_at,
                       a.name as agent_name,
                       s.conversation_history
                FROM   tickets t
                LEFT JOIN agents   a ON a.agent_id = t.assigned_to
                LEFT JOIN sessions s ON s.session_id = t.session_id
                ORDER  BY t.created_at DESC
            """)
            cols = ['ticket_id','session_id','status','trigger_reason',
                    'created_at','agent_name','conversation_history']
            return [dict(zip(cols, r)) for r in cur.fetchall()]
    except Exception as e:
        print(f"⚠️ Get tickets failed: {e}")
        return []


# ── Session failed-response counter ──────────────────────────────────────────

_MEM_COUNTS: Dict[str, int] = {}  # used when PostgreSQL is unavailable


def increment_failed_count(session_id: str) -> int:
    """Increment and return the consecutive-pressure counter for a session (column: failed_bot_responses)."""
    if is_db_available():
        try:
            conn = get_connection()
            with conn.cursor() as cur:
                cur.execute("""
                    UPDATE sessions
                    SET failed_bot_responses = failed_bot_responses + 1
                    WHERE session_id = %s
                    RETURNING failed_bot_responses
                """, (session_id,))
                row = cur.fetchone()
                if row:
                    return row[0]
        except Exception as e:
            print(f"⚠️ Failed count update error: {e}")
    _MEM_COUNTS[session_id] = _MEM_COUNTS.get(session_id, 0) + 1
    return _MEM_COUNTS[session_id]

def reset_failed_count(session_id: str):
    _MEM_COUNTS.pop(session_id, None)
    if is_db_available():
        try:
            conn = get_connection()
            with conn.cursor() as cur:
                cur.execute("""
                    UPDATE sessions SET failed_bot_responses = 0
                    WHERE session_id = %s
                """, (session_id,))
        except Exception as e:
            print(f"⚠️ Reset failed count error: {e}")

def get_failed_count(session_id: str) -> int:
    if is_db_available():
        try:
            conn = get_connection()
            with conn.cursor() as cur:
                cur.execute("""
                    SELECT failed_bot_responses FROM sessions WHERE session_id = %s
                """, (session_id,))
                row = cur.fetchone()
                if row:
                    return row[0]
        except Exception as e:
            print(f"⚠️ Get failed count error: {e}")
    return _MEM_COUNTS.get(session_id, 0)
