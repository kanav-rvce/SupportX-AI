"""
Session manager — PostgreSQL primary, JSON-file fallback.
Public API (get_session / update_session / clear_session) unchanged.
"""
import json
import time
from pathlib import Path
from typing import Dict, Any, Optional


class Session:
    def __init__(self, session_id: str):
        self.session_id          = session_id
        self.user_name           = None
        self.persistent_entities = {}
        self.conversation_history = []
        self.communication_style = "friendly"
        self.user_tone           = "neutral"
        self.unresolved_issues   = []
        self.created_at          = time.time()
        self.last_activity       = time.time()

    # ── serialisation ─────────────────────────────────────────────────────────
    def to_dict(self) -> Dict[str, Any]:
        return {
            'session_id':           self.session_id,
            'user_name':            self.user_name,
            'persistent_entities':  self.persistent_entities,
            'conversation_history': self.conversation_history,
            'communication_style':  self.communication_style,
            'user_tone':            self.user_tone,
            'unresolved_issues':    self.unresolved_issues,
            'created_at':           self.created_at,
            'last_activity':        self.last_activity,
        }

    @classmethod
    def from_dict(cls, data: Dict[str, Any]) -> 'Session':
        s = cls(data['session_id'])
        s.user_name            = data.get('user_name')
        s.persistent_entities  = data.get('persistent_entities', {})
        s.conversation_history = data.get('conversation_history', [])
        s.communication_style  = data.get('communication_style', 'friendly')
        s.user_tone            = data.get('user_tone', 'neutral')
        s.unresolved_issues    = data.get('unresolved_issues', [])
        s.created_at           = data.get('created_at', time.time())
        s.last_activity        = data.get('last_activity', time.time())
        return s

    # ── helpers used by RouterAgent ───────────────────────────────────────────
    def is_resolved(self) -> bool:
        if not self.conversation_history:
            return False
        return len(self.unresolved_issues) == 0 and len(self.conversation_history) > 2

    def has_unresolved_issues(self) -> bool:
        return len(self.unresolved_issues) > 0


class SessionManager:
    def __init__(self, storage_type: str = "json", storage_path: str = "data/sessions"):
        self.storage_type = storage_type
        self.storage_path = storage_path
        self._cache: Dict[str, Session] = {}

        # Try to use PostgreSQL
        self._use_db = False
        try:
            from data.db import is_db_available, create_schema
            if is_db_available():
                create_schema()
                self._use_db = True
                print("✅ SessionManager: using PostgreSQL")
            else:
                raise RuntimeError("DB not available")
        except Exception:
            # Fall back to JSON files
            if storage_type != "memory":
                Path(storage_path).mkdir(parents=True, exist_ok=True)
            print("📂 SessionManager: using JSON file storage")

    # ── public API ────────────────────────────────────────────────────────────
    def get_session(self, session_id: str) -> Session:
        if session_id not in self._cache:
            loaded = self._load(session_id)
            self._cache[session_id] = loaded or Session(session_id)
        self._cache[session_id].last_activity = time.time()
        return self._cache[session_id]

    def update_session(self, session: Session):
        session.last_activity = time.time()
        self._cache[session.session_id] = session
        self._save(session)

    def clear_session(self, session_id: str):
        self._cache.pop(session_id, None)
        self._delete(session_id)

    def cleanup_expired_sessions(self, max_age_hours: int = 24) -> int:
        cutoff = time.time() - max_age_hours * 3600
        expired = [sid for sid, s in self._cache.items() if s.last_activity < cutoff]
        for sid in expired:
            self.clear_session(sid)
        return len(expired)

    def get_storage_info(self) -> Dict[str, Any]:
        return {
            'storage_type':    'postgresql' if self._use_db else self.storage_type,
            'storage_path':    self.storage_path,
            'active_sessions': len(self._cache),
        }

    # ── internal: PostgreSQL ──────────────────────────────────────────────────
    def _load(self, session_id: str) -> Optional[Session]:
        if self._use_db:
            return self._db_load(session_id)
        return self._file_load(session_id)

    def _save(self, session: Session):
        if self._use_db:
            self._db_save(session)
        else:
            self._file_save(session)

    def _delete(self, session_id: str):
        if self._use_db:
            self._db_delete(session_id)
        else:
            self._file_delete(session_id)

    def _db_load(self, session_id: str) -> Optional[Session]:
        try:
            from data.db import get_connection
            conn = get_connection()
            with conn.cursor() as cur:
                cur.execute("""
                    SELECT session_id, user_name, persistent_entities,
                           conversation_history, communication_style,
                           user_tone, unresolved_issues,
                           EXTRACT(EPOCH FROM created_at),
                           EXTRACT(EPOCH FROM last_activity)
                    FROM sessions WHERE session_id = %s
                """, (session_id,))
                row = cur.fetchone()
                if row:
                    data = {
                        'session_id':           row[0],
                        'user_name':            row[1],
                        'persistent_entities':  row[2] or {},
                        'conversation_history': row[3] or [],
                        'communication_style':  row[4],
                        'user_tone':            row[5],
                        'unresolved_issues':    row[6] or [],
                        'created_at':           float(row[7]),
                        'last_activity':        float(row[8]),
                    }
                    return Session.from_dict(data)
        except Exception as e:
            print(f"⚠️  DB session load failed: {e}")
        return None

    def _db_save(self, session: Session):
        try:
            from data.db import get_connection
            import psycopg2.extras
            conn = get_connection()
            with conn.cursor() as cur:
                cur.execute("""
                    INSERT INTO sessions
                        (session_id, user_name, persistent_entities,
                         conversation_history, communication_style,
                         user_tone, unresolved_issues, last_activity)
                    VALUES (%s,%s,%s,%s,%s,%s,%s, NOW())
                    ON CONFLICT (session_id) DO UPDATE SET
                        user_name            = EXCLUDED.user_name,
                        persistent_entities  = EXCLUDED.persistent_entities,
                        conversation_history = EXCLUDED.conversation_history,
                        communication_style  = EXCLUDED.communication_style,
                        user_tone            = EXCLUDED.user_tone,
                        unresolved_issues    = EXCLUDED.unresolved_issues,
                        last_activity        = NOW()
                """, (
                    session.session_id,
                    session.user_name,
                    json.dumps(session.persistent_entities),
                    json.dumps(session.conversation_history),
                    session.communication_style,
                    session.user_tone,
                    json.dumps(session.unresolved_issues),
                ))
        except Exception as e:
            print(f"⚠️  DB session save failed: {e}")

    def _db_delete(self, session_id: str):
        try:
            from data.db import get_connection
            conn = get_connection()
            with conn.cursor() as cur:
                cur.execute("DELETE FROM sessions WHERE session_id = %s", (session_id,))
        except Exception as e:
            print(f"⚠️  DB session delete failed: {e}")

    # ── internal: JSON file fallback ──────────────────────────────────────────
    def _file_load(self, session_id: str) -> Optional[Session]:
        try:
            p = Path(self.storage_path) / f"{session_id}.json"
            if p.exists():
                with open(p) as f:
                    return Session.from_dict(json.load(f))
        except Exception as e:
            print(f"⚠️  File session load failed: {e}")
        return None

    def _file_save(self, session: Session):
        try:
            p = Path(self.storage_path) / f"{session.session_id}.json"
            with open(p, 'w') as f:
                json.dump(session.to_dict(), f, indent=2)
        except Exception as e:
            print(f"⚠️  File session save failed: {e}")

    def _file_delete(self, session_id: str):
        try:
            p = Path(self.storage_path) / f"{session_id}.json"
            if p.exists():
                p.unlink()
        except Exception as e:
            print(f"⚠️  File session delete failed: {e}")
