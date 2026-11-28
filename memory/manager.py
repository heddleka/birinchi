"""High-level memory API: preferences, conversation, facts and shortcuts."""

from __future__ import annotations

import json
from datetime import datetime, timedelta, timezone
from pathlib import Path
from typing import Any

from .database import Database

SENSITIVE_KEY_PARTS = ("password", "secret", "token", "api_key", "apikey", "private")


class MemoryManager:
    """Persistent memory with explicit inspect/forget operations."""

    def __init__(self, db_path: str | Path | Database) -> None:
        self.db = db_path if isinstance(db_path, Database) else Database(db_path)

    # ----------------------------------------------------------- preferences
    def set_preference(self, key: str, value: Any) -> None:
        if any(part in key.lower() for part in SENSITIVE_KEY_PARTS):
            raise ValueError("Refusing to store credentials in preferences")
        self.db.execute(
            "INSERT INTO preferences(key, value, updated_at) VALUES(?,?,?) "
            "ON CONFLICT(key) DO UPDATE SET value=excluded.value, updated_at=excluded.updated_at",
            (key, json.dumps(value, ensure_ascii=False), datetime.now(timezone.utc).isoformat()),
        )

    def get_preference(self, key: str, default: Any = None) -> Any:
        row = self.db.query_one("SELECT value FROM preferences WHERE key = ?", (key,))
        if not row:
            return default
        try:
            return json.loads(row["value"])
        except json.JSONDecodeError:
            return row["value"]

    def delete_preference(self, key: str) -> bool:
        before = self.db.query_one("SELECT 1 FROM preferences WHERE key=?", (key,))
        self.db.execute("DELETE FROM preferences WHERE key=?", (key,))
        return bool(before)

    def preferences(self) -> dict[str, Any]:
        return {row["key"]: self.get_preference(row["key"])
                for row in self.db.query("SELECT key FROM preferences ORDER BY key")}

    # ---------------------------------------------------------- conversation
    def append_message(self, role: str, content: str, language: str = "",
                       metadata: dict[str, Any] | None = None) -> int:
        if role not in {"user", "assistant", "system", "tool"}:
            raise ValueError(f"Invalid role: {role}")
        return self.db.execute(
            "INSERT INTO conversations(role, content, language, metadata) VALUES(?,?,?,?)",
            (role, content, language, json.dumps(metadata or {}, ensure_ascii=False)),
        )

    def recent_messages(self, limit: int = 12) -> list[dict[str, str]]:
        rows = self.db.query(
            "SELECT role, content FROM conversations ORDER BY id DESC LIMIT ?", (limit,)
        )
        return [{"role": row["role"], "content": row["content"]} for row in reversed(rows)]

    def conversation_history(self, limit: int = 100) -> list[dict[str, Any]]:
        return self.db.query(
            "SELECT id, role, content, language, created_at FROM conversations "
            "ORDER BY id DESC LIMIT ?", (limit,)
        )

    def clear_conversation(self) -> int:
        with self.db._write_lock, self.db.connection() as conn:
            cursor = conn.execute("DELETE FROM conversations")
            return int(cursor.rowcount)

    def prune(self, retention_days: int, max_rows: int) -> int:
        cutoff = (datetime.now(timezone.utc) - timedelta(days=retention_days)).isoformat()
        with self.db._write_lock, self.db.connection() as conn:
            conn.execute("DELETE FROM conversations WHERE created_at < ?", (cutoff,))
            cursor = conn.execute(
                "DELETE FROM conversations WHERE id IN "
                "(SELECT id FROM conversations ORDER BY id DESC LIMIT -1 OFFSET ?)", (max_rows,)
            )
            return int(cursor.rowcount)

    # --------------------------------------------------------------- memories
    def remember(self, content: str, category: str = "fact",
                 tags: list[str] | None = None) -> int:
        content = str(content).strip()
        if not content:
            raise ValueError("Memory content cannot be empty")
        return self.db.execute(
            "INSERT INTO memories(category, content, tags) VALUES(?,?,?)",
            (category, content, ",".join(tags or [])),
        )

    def memories(self, category: str = "", search: str = "",
                 limit: int = 100) -> list[dict[str, Any]]:
        clauses: list[str] = []
        params: list[Any] = []
        if category:
            clauses.append("category = ?")
            params.append(category)
        if search:
            clauses.append("(content LIKE ? OR tags LIKE ?)")
            params.extend([f"%{search}%", f"%{search}%"])
        where = " WHERE " + " AND ".join(clauses) if clauses else ""
        params.append(limit)
        return self.db.query(
            f"SELECT id, category, content, tags, created_at FROM memories{where} "
            "ORDER BY id DESC LIMIT ?", tuple(params)
        )

    def forget(self, memory_id: int | None = None, search: str | None = None) -> int:
        if memory_id is not None:
            with self.db._write_lock, self.db.connection() as conn:
                cursor = conn.execute("DELETE FROM memories WHERE id=?", (memory_id,))
                return int(cursor.rowcount)
        if search:
            with self.db._write_lock, self.db.connection() as conn:
                cursor = conn.execute(
                    "DELETE FROM memories WHERE content LIKE ? OR tags LIKE ?",
                    (f"%{search}%", f"%{search}%"),
                )
                return int(cursor.rowcount)
        return 0

    def forget_category(self, category: str, search: str = "") -> int:
        """Delete only memories in a category, optionally matching text."""
        with self.db._write_lock, self.db.connection() as conn:
            if search:
                cursor = conn.execute(
                    "DELETE FROM memories WHERE category=? AND content LIKE ?",
                    (category, f"%{search}%"),
                )
            else:
                cursor = conn.execute("DELETE FROM memories WHERE category=?", (category,))
            return int(cursor.rowcount)

    # -------------------------------------------------------------- shortcuts
    def add_shortcut(self, phrase: str, action: str) -> int:
        return self.db.execute(
            "INSERT INTO shortcuts(phrase, action) VALUES(?,?) "
            "ON CONFLICT(phrase) DO UPDATE SET action=excluded.action",
            (phrase.strip().lower(), action.strip()),
        )

    def shortcuts(self) -> list[dict[str, Any]]:
        return self.db.query("SELECT id, phrase, action FROM shortcuts ORDER BY phrase")

    def delete_shortcut(self, phrase: str) -> bool:
        with self.db._write_lock, self.db.connection() as conn:
            cursor = conn.execute("DELETE FROM shortcuts WHERE phrase=?", (phrase.strip().lower(),))
            return cursor.rowcount > 0

    # ---------------------------------------------------------- stats & audit
    def record_command(self, intent: str) -> None:
        self.db.execute(
            "INSERT INTO command_stats(intent, calls, last_used) VALUES(?,1,datetime('now')) "
            "ON CONFLICT(intent) DO UPDATE SET calls=calls+1, last_used=datetime('now')",
            (intent,),
        )

    def frequent_commands(self, limit: int = 10) -> list[dict[str, Any]]:
        return self.db.query(
            "SELECT intent, calls, last_used FROM command_stats ORDER BY calls DESC LIMIT ?", (limit,)
        )

    def audit(self, action: str, result: str = "", risk: str = "low",
              details: str = "") -> None:
        from core.security import SecurityPolicy
        self.db.execute(
            "INSERT INTO audit_log(action, risk, result, details) VALUES(?,?,?,?)",
            (action, risk, str(result)[:200], SecurityPolicy.redact(details)[:4000]),
        )

    def audit_log(self, limit: int = 50) -> list[dict[str, Any]]:
        return self.db.query(
            "SELECT id, action, risk, result, details, created_at FROM audit_log "
            "ORDER BY id DESC LIMIT ?", (limit,)
        )

    def inspect(self) -> dict[str, Any]:
        return {
            "preferences": self.preferences(),
            "memories": self.memories(limit=1000),
            "shortcuts": self.shortcuts(),
            "frequent_commands": self.frequent_commands(),
            "conversation_rows": len(self.conversation_history(limit=10**6)),
        }
