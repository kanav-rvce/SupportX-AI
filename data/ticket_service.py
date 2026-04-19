"""
Ticket creation, assignment, and escalation logic.
"""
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
        'failed_response_limit': 5,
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

def should_escalate(session_id: str, message: str,
                    sentiment_data: Optional[Dict],
                    failed_count: int) -> tuple[bool, str]:
    """
    Returns (should_escalate: bool, reason: str)
    Logic:
      1. Explicit keyword request → escalate immediately
      2. Negative sentiment above threshold AND failed >= 3 → escalate
      3. Failed bot responses >= limit → escalate
    """
    cfg = get_escalation_config()
    msg_lower = message.lower()

    # 1. Explicit keyword — user is clearly asking for a human
    for kw in cfg['escalate_on_keywords']:
        if kw.lower() in msg_lower:
            return True, 'user_request'

    # 2. Persistent negative sentiment + some failed responses
    if cfg['escalate_on_negative'] and sentiment_data:
        sentiment = sentiment_data.get('sentiment', {})
        if isinstance(sentiment, dict):
            sent_label = sentiment.get('sentiment', '')
            confidence = max(sentiment.get('confidence_scores', {}).values(), default=0)
        else:
            sent_label = str(sentiment)
            confidence = 0
        if sent_label == 'NEGATIVE' and confidence >= cfg['sentiment_threshold'] and failed_count >= 3:
            return True, 'negative_sentiment'

    # 3. Too many failed/unhelpful bot responses
    if failed_count >= cfg['failed_response_limit']:
        return True, 'failed_responses'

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

def increment_failed_count(session_id: str) -> int:
    """Increment and return the failed bot response count for a session."""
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
                return row[0] if row else 1
        except Exception as e:
            print(f"⚠️ Failed count update error: {e}")
    return 1

def reset_failed_count(session_id: str):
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
                return row[0] if row else 0
        except Exception as e:
            print(f"⚠️ Get failed count error: {e}")
    return 0
