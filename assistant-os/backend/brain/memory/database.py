"""
brain/memory/database.py
=========================
SQLite database layer for persistent memory.

WHY SQLITE:
  - Zero configuration — it's a single file
  - Built into Python (no extra install)
  - ACID compliant (safe writes, no corruption)
  - Fast for our use case (single user, moderate data)
  - Easy to inspect: open with DB Browser for SQLite
  - Easy to back up: just copy the .db file

DATABASE SCHEMA:

  chat_sessions:
    Stores conversation sessions with metadata.
    id, session_id, created_at, updated_at, title

  chat_messages:
    Stores individual messages in each session.
    id, session_id, role, content, timestamp

  memory_entries:
    Long-term memory: facts, preferences, notes.
    id, key, value, category, created_at, updated_at

  workflows:
    Saved automation workflows.
    id, name, description, steps_json, created_at, last_run

HOW ASYNC SQLITE WORKS:
  FastAPI is async. SQLite is synchronous.
  aiosqlite wraps sqlite3 to work with async/await.
  This prevents the database from blocking the event loop.
"""

import json
import sqlite3
from datetime import datetime
from pathlib import Path
from typing import Any, Dict, List, Optional

import aiosqlite

from config.settings import settings
from debug.logger import console_log


class Database:
    """
    Async SQLite database manager.

    USAGE:
        db = Database()
        await db.initialize()  # Creates tables if they don't exist

        # Then use the specific managers:
        await db.sessions.create("My Chat")
        await db.messages.add(session_id, "user", "Hello!")
        await db.memory.save("user_name", "Alice")
    """

    def __init__(self):
        self._db_path = settings.database_path
        self._initialized = False

    async def initialize(self) -> None:
        """Create database and all tables if they don't exist."""
        if self._initialized:
            return

        # Ensure directory exists
        self._db_path.parent.mkdir(parents=True, exist_ok=True)

        async with aiosqlite.connect(str(self._db_path)) as db:
            await self._create_tables(db)
            await db.commit()

        self._initialized = True
        console_log.info(f"Database initialized: {self._db_path}")

    async def _create_tables(self, db: aiosqlite.Connection) -> None:
        """Create all tables."""

        # Chat sessions
        await db.execute("""
            CREATE TABLE IF NOT EXISTS chat_sessions (
                id          INTEGER PRIMARY KEY AUTOINCREMENT,
                session_id  TEXT UNIQUE NOT NULL,
                title       TEXT DEFAULT 'New Chat',
                created_at  TEXT NOT NULL,
                updated_at  TEXT NOT NULL
            )
        """)

        # Chat messages
        await db.execute("""
            CREATE TABLE IF NOT EXISTS chat_messages (
                id          INTEGER PRIMARY KEY AUTOINCREMENT,
                session_id  TEXT NOT NULL,
                role        TEXT NOT NULL,
                content     TEXT NOT NULL,
                timestamp   TEXT NOT NULL,
                FOREIGN KEY (session_id) REFERENCES chat_sessions(session_id)
            )
        """)

        # Index for fast session lookup
        await db.execute("""
            CREATE INDEX IF NOT EXISTS idx_messages_session
            ON chat_messages(session_id)
        """)

        # Long-term memory entries
        await db.execute("""
            CREATE TABLE IF NOT EXISTS memory_entries (
                id          INTEGER PRIMARY KEY AUTOINCREMENT,
                key         TEXT NOT NULL,
                value       TEXT NOT NULL,
                category    TEXT DEFAULT 'general',
                created_at  TEXT NOT NULL,
                updated_at  TEXT NOT NULL,
                UNIQUE(key, category)
            )
        """)

        # Saved workflows
        await db.execute("""
            CREATE TABLE IF NOT EXISTS workflows (
                id          INTEGER PRIMARY KEY AUTOINCREMENT,
                name        TEXT UNIQUE NOT NULL,
                description TEXT DEFAULT '',
                steps_json  TEXT NOT NULL,
                created_at  TEXT NOT NULL,
                last_run    TEXT
            )
        """)

        console_log.debug("Database tables created/verified")

    # ─────────────────────────────────────────────
    # Session operations
    # ─────────────────────────────────────────────

    async def create_session(self, session_id: str, title: str = "New Chat") -> Dict:
        """Create a new chat session."""
        now = datetime.now().isoformat()
        async with aiosqlite.connect(str(self._db_path)) as db:
            await db.execute(
                "INSERT OR IGNORE INTO chat_sessions (session_id, title, created_at, updated_at) VALUES (?, ?, ?, ?)",
                (session_id, title, now, now)
            )
            await db.commit()
        return {"session_id": session_id, "title": title, "created_at": now}

    async def get_session(self, session_id: str) -> Optional[Dict]:
        """Get session metadata."""
        async with aiosqlite.connect(str(self._db_path)) as db:
            db.row_factory = aiosqlite.Row
            async with db.execute(
                "SELECT * FROM chat_sessions WHERE session_id = ?", (session_id,)
            ) as cursor:
                row = await cursor.fetchone()
                return dict(row) if row else None

    async def list_sessions(self, limit: int = 50) -> List[Dict]:
        """List all sessions, most recent first."""
        async with aiosqlite.connect(str(self._db_path)) as db:
            db.row_factory = aiosqlite.Row
            async with db.execute(
                "SELECT * FROM chat_sessions ORDER BY updated_at DESC LIMIT ?", (limit,)
            ) as cursor:
                rows = await cursor.fetchall()
                return [dict(r) for r in rows]

    async def update_session_title(self, session_id: str, title: str) -> None:
        """Update session title."""
        now = datetime.now().isoformat()
        async with aiosqlite.connect(str(self._db_path)) as db:
            await db.execute(
                "UPDATE chat_sessions SET title = ?, updated_at = ? WHERE session_id = ?",
                (title, now, session_id)
            )
            await db.commit()

    async def delete_session(self, session_id: str) -> None:
        """Delete a session and all its messages."""
        async with aiosqlite.connect(str(self._db_path)) as db:
            await db.execute("DELETE FROM chat_messages WHERE session_id = ?", (session_id,))
            await db.execute("DELETE FROM chat_sessions WHERE session_id = ?", (session_id,))
            await db.commit()

    # ─────────────────────────────────────────────
    # Message operations
    # ─────────────────────────────────────────────

    async def add_message(self, session_id: str, role: str, content: str) -> Dict:
        """Add a message to a session."""
        now = datetime.now().isoformat()
        async with aiosqlite.connect(str(self._db_path)) as db:
            cursor = await db.execute(
                "INSERT INTO chat_messages (session_id, role, content, timestamp) VALUES (?, ?, ?, ?)",
                (session_id, role, content, now)
            )
            msg_id = cursor.lastrowid
            # Update session's updated_at
            await db.execute(
                "UPDATE chat_sessions SET updated_at = ? WHERE session_id = ?",
                (now, session_id)
            )
            await db.commit()
        return {"id": msg_id, "session_id": session_id, "role": role, "content": content, "timestamp": now}

    async def get_messages(self, session_id: str, limit: int = 100) -> List[Dict]:
        """Get all messages for a session."""
        async with aiosqlite.connect(str(self._db_path)) as db:
            db.row_factory = aiosqlite.Row
            async with db.execute(
                "SELECT * FROM chat_messages WHERE session_id = ? ORDER BY timestamp ASC LIMIT ?",
                (session_id, limit)
            ) as cursor:
                rows = await cursor.fetchall()
                return [dict(r) for r in rows]

    async def get_recent_messages(self, session_id: str, n_turns: int = 10) -> List[Dict]:
        """Get the last N turns (user+assistant pairs) for a session."""
        limit = n_turns * 2
        async with aiosqlite.connect(str(self._db_path)) as db:
            db.row_factory = aiosqlite.Row
            async with db.execute(
                """SELECT * FROM chat_messages WHERE session_id = ?
                   ORDER BY timestamp DESC LIMIT ?""",
                (session_id, limit)
            ) as cursor:
                rows = await cursor.fetchall()
                # Reverse to get chronological order
                return [dict(r) for r in reversed(rows)]

    # ─────────────────────────────────────────────
    # Memory operations
    # ─────────────────────────────────────────────

    async def save_memory(self, key: str, value: str, category: str = "general") -> Dict:
        """
        Save or update a memory entry.
        Uses INSERT OR REPLACE to handle updates.
        """
        now = datetime.now().isoformat()
        async with aiosqlite.connect(str(self._db_path)) as db:
            await db.execute(
                """INSERT INTO memory_entries (key, value, category, created_at, updated_at)
                   VALUES (?, ?, ?, ?, ?)
                   ON CONFLICT(key, category) DO UPDATE SET value=excluded.value, updated_at=excluded.updated_at""",
                (key, value, category, now, now)
            )
            await db.commit()
        return {"key": key, "value": value, "category": category, "updated_at": now}

    async def get_memory(self, key: str, category: str = "general") -> Optional[str]:
        """Get a specific memory entry by key."""
        async with aiosqlite.connect(str(self._db_path)) as db:
            async with db.execute(
                "SELECT value FROM memory_entries WHERE key = ? AND category = ?",
                (key, category)
            ) as cursor:
                row = await cursor.fetchone()
                return row[0] if row else None

    async def list_memory(self, category: Optional[str] = None) -> List[Dict]:
        """List all memory entries, optionally filtered by category."""
        async with aiosqlite.connect(str(self._db_path)) as db:
            db.row_factory = aiosqlite.Row
            if category:
                async with db.execute(
                    "SELECT * FROM memory_entries WHERE category = ? ORDER BY updated_at DESC",
                    (category,)
                ) as cursor:
                    rows = await cursor.fetchall()
            else:
                async with db.execute(
                    "SELECT * FROM memory_entries ORDER BY updated_at DESC"
                ) as cursor:
                    rows = await cursor.fetchall()
            return [dict(r) for r in rows]

    async def delete_memory(self, key: str, category: str = "general") -> bool:
        """Delete a memory entry."""
        async with aiosqlite.connect(str(self._db_path)) as db:
            cursor = await db.execute(
                "DELETE FROM memory_entries WHERE key = ? AND category = ?",
                (key, category)
            )
            await db.commit()
            return cursor.rowcount > 0

    async def search_memory(self, query: str) -> List[Dict]:
        """Full-text search over memory entries."""
        async with aiosqlite.connect(str(self._db_path)) as db:
            db.row_factory = aiosqlite.Row
            async with db.execute(
                "SELECT * FROM memory_entries WHERE key LIKE ? OR value LIKE ? ORDER BY updated_at DESC",
                (f"%{query}%", f"%{query}%")
            ) as cursor:
                rows = await cursor.fetchall()
                return [dict(r) for r in rows]

    # ─────────────────────────────────────────────
    # Workflow operations
    # ─────────────────────────────────────────────

    async def save_workflow(self, name: str, description: str, steps: List[Dict]) -> Dict:
        """Save or update a workflow."""
        now = datetime.now().isoformat()
        steps_json = json.dumps(steps)
        async with aiosqlite.connect(str(self._db_path)) as db:
            await db.execute(
                """INSERT INTO workflows (name, description, steps_json, created_at)
                   VALUES (?, ?, ?, ?)
                   ON CONFLICT(name) DO UPDATE SET
                     description=excluded.description,
                     steps_json=excluded.steps_json""",
                (name, description, steps_json, now)
            )
            await db.commit()
        return {"name": name, "description": description, "steps": steps, "created_at": now}

    async def get_workflow(self, name: str) -> Optional[Dict]:
        """Get a workflow by name."""
        async with aiosqlite.connect(str(self._db_path)) as db:
            db.row_factory = aiosqlite.Row
            async with db.execute(
                "SELECT * FROM workflows WHERE name = ?", (name,)
            ) as cursor:
                row = await cursor.fetchone()
                if not row:
                    return None
                d = dict(row)
                d["steps"] = json.loads(d["steps_json"])
                return d

    async def list_workflows(self) -> List[Dict]:
        """List all saved workflows."""
        async with aiosqlite.connect(str(self._db_path)) as db:
            db.row_factory = aiosqlite.Row
            async with db.execute(
                "SELECT * FROM workflows ORDER BY name"
            ) as cursor:
                rows = await cursor.fetchall()
                result = []
                for r in rows:
                    d = dict(r)
                    d["steps"] = json.loads(d["steps_json"])
                    result.append(d)
                return result

    async def delete_workflow(self, name: str) -> bool:
        """Delete a workflow."""
        async with aiosqlite.connect(str(self._db_path)) as db:
            cursor = await db.execute("DELETE FROM workflows WHERE name = ?", (name,))
            await db.commit()
            return cursor.rowcount > 0

    async def update_workflow_last_run(self, name: str) -> None:
        """Update the last_run timestamp for a workflow."""
        now = datetime.now().isoformat()
        async with aiosqlite.connect(str(self._db_path)) as db:
            await db.execute(
                "UPDATE workflows SET last_run = ? WHERE name = ?", (now, name)
            )
            await db.commit()


# Singleton
db = Database()
