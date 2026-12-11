"""
PostgreSQL connection and schema management for SupportX AI
Falls back to JSON if PostgreSQL is unavailable.
Supports both local config and Railway's DATABASE_URL.
"""
import os
import time
import json
from pathlib import Path

try:
    import psycopg2
    import psycopg2.extras
    PSYCOPG2_AVAILABLE = True
except ImportError:
    PSYCOPG2_AVAILABLE = False

# Railway provides DATABASE_URL automatically — use it if present
DATABASE_URL = os.getenv('DATABASE_URL')
# Render gives postgres:// but psycopg2 needs postgresql://
if DATABASE_URL and DATABASE_URL.startswith('postgres://'):
    DATABASE_URL = DATABASE_URL.replace('postgres://', 'postgresql://', 1)

# Local dev fallback config
DB_CONFIG = {
    'host':     os.getenv('DB_HOST', 'localhost'),
    'port':     int(os.getenv('DB_PORT', 5432)),
    'dbname':   os.getenv('DB_NAME', 'supportx_ai'),
    'user':     os.getenv('DB_USER', os.getenv('USER', 'postgres')),
    'password': os.getenv('DB_PASSWORD', ''),
}

_connection = None
_last_failure = 0.0
_RETRY_AFTER = 30  # seconds to wait before retrying a database that was unreachable

def get_connection():
    global _connection, _last_failure
    if not PSYCOPG2_AVAILABLE:
        return None
    if _connection is None and _last_failure and time.time() - _last_failure < _RETRY_AFTER:
        return None
    try:
        if _connection is None or _connection.closed:
            if DATABASE_URL:
                _connection = psycopg2.connect(DATABASE_URL, connect_timeout=3)
            else:
                cfg = {k: v for k, v in DB_CONFIG.items() if v != ''}
                _connection = psycopg2.connect(connect_timeout=3, **cfg)
            _connection.autocommit = True
            _last_failure = 0.0
        return _connection
    except Exception as e:
        if not _last_failure:
            print(f"⚠️  DB connection failed (using JSON datasets instead): {str(e).strip().splitlines()[0]}")
        _last_failure = time.time()
        return None

def is_db_available() -> bool:
    return get_connection() is not None

def create_schema():
    """Create all tables if they don't exist."""
    conn = get_connection()
    if not conn:
        return False
    with conn.cursor() as cur:
        cur.execute("""
            CREATE TABLE IF NOT EXISTS customers (
                customer_id  TEXT PRIMARY KEY,
                name         TEXT NOT NULL,
                created_at   TIMESTAMPTZ DEFAULT NOW()
            );

            CREATE TABLE IF NOT EXISTS orders (
                order_id     TEXT PRIMARY KEY,
                customer_id  TEXT REFERENCES customers(customer_id),
                product      TEXT,
                platform     TEXT,
                status       TEXT,
                payment_mode TEXT,
                amount       NUMERIC(10,2) DEFAULT 0,
                created_at   TIMESTAMPTZ DEFAULT NOW()
            );

            CREATE INDEX IF NOT EXISTS idx_orders_customer ON orders(customer_id);
            CREATE INDEX IF NOT EXISTS idx_orders_status   ON orders(status);

            CREATE TABLE IF NOT EXISTS sessions (
                session_id           TEXT PRIMARY KEY,
                user_name            TEXT,
                persistent_entities  JSONB  DEFAULT '{}',
                conversation_history JSONB  DEFAULT '[]',
                communication_style  TEXT   DEFAULT 'friendly',
                user_tone            TEXT   DEFAULT 'neutral',
                unresolved_issues    JSONB  DEFAULT '[]',
                sentiment_history    JSONB  DEFAULT '[]',
                failed_bot_responses INTEGER DEFAULT 0,
                is_escalated         BOOLEAN DEFAULT FALSE,
                created_at           TIMESTAMPTZ DEFAULT NOW(),
                last_activity        TIMESTAMPTZ DEFAULT NOW()
            );

            CREATE TABLE IF NOT EXISTS agents (
                agent_id   TEXT PRIMARY KEY,
                name       TEXT NOT NULL,
                password   TEXT NOT NULL,
                is_online  BOOLEAN DEFAULT FALSE,
                last_seen  TIMESTAMPTZ DEFAULT NOW()
            );

            CREATE TABLE IF NOT EXISTS tickets (
                ticket_id      TEXT PRIMARY KEY,
                session_id     TEXT REFERENCES sessions(session_id) ON DELETE CASCADE,
                status         TEXT DEFAULT 'open',
                assigned_to    TEXT REFERENCES agents(agent_id),
                trigger_reason TEXT,
                created_at     TIMESTAMPTZ DEFAULT NOW(),
                resolved_at    TIMESTAMPTZ
            );

            CREATE INDEX IF NOT EXISTS idx_tickets_status     ON tickets(status);
            CREATE INDEX IF NOT EXISTS idx_tickets_session    ON tickets(session_id);
            CREATE INDEX IF NOT EXISTS idx_sessions_escalated ON sessions(is_escalated);

            CREATE TABLE IF NOT EXISTS escalation_config (
                id                    SERIAL PRIMARY KEY,
                failed_response_limit INTEGER DEFAULT 5,
                sentiment_threshold   FLOAT   DEFAULT 0.85,
                escalate_on_negative  BOOLEAN DEFAULT TRUE,
                escalate_on_keywords  TEXT[]  DEFAULT ARRAY['speak to human','real person','human agent','talk to someone','connect me to agent']
            );

            INSERT INTO escalation_config (id)
            VALUES (1)
            ON CONFLICT (id) DO NOTHING;

            INSERT INTO agents (agent_id, name, password, is_online)
            VALUES
                ('AGT001', 'Kanav',  'kanav123',  FALSE),
                ('AGT002', 'Varad',  'varad123',  FALSE)
            ON CONFLICT (agent_id) DO NOTHING;
        """)
    print("✅ PostgreSQL schema ready")
    return True
