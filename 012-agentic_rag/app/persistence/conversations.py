import asyncio
import json
import sqlite3
import uuid
from datetime import datetime, timezone
from pathlib import Path
from typing import Any


def _utc_now() -> str:
    return datetime.now(timezone.utc).isoformat()


class ConversationStore:
    """SQLite-backed conversation history and turn checkpoints."""

    def __init__(self, db_path: str):
        self.db_path = Path(db_path)
        self.db_path.parent.mkdir(parents=True, exist_ok=True)
        self._init_lock = asyncio.Lock()
        self._initialized = False

    def _connect(self) -> sqlite3.Connection:
        connection = sqlite3.connect(
            self.db_path,
            check_same_thread=False,
        )
        connection.row_factory = sqlite3.Row
        connection.execute("PRAGMA foreign_keys = ON")
        return connection

    def _initialize_sync(self) -> None:
        with self._connect() as connection:
            connection.executescript(
                """
                CREATE TABLE IF NOT EXISTS conversations (
                    id TEXT PRIMARY KEY,
                    customer_id TEXT NOT NULL,
                    created_at TEXT NOT NULL,
                    updated_at TEXT NOT NULL,
                    metadata_json TEXT NOT NULL DEFAULT '{}'
                );

                CREATE TABLE IF NOT EXISTS messages (
                    id TEXT PRIMARY KEY,
                    conversation_id TEXT NOT NULL,
                    customer_id TEXT NOT NULL,
                    role TEXT NOT NULL,
                    content TEXT NOT NULL,
                    created_at TEXT NOT NULL,
                    metadata_json TEXT NOT NULL DEFAULT '{}',
                    FOREIGN KEY (conversation_id)
                        REFERENCES conversations(id)
                        ON DELETE CASCADE
                );

                CREATE TABLE IF NOT EXISTS checkpoints (
                    id TEXT PRIMARY KEY,
                    conversation_id TEXT NOT NULL,
                    customer_id TEXT NOT NULL,
                    turn INTEGER NOT NULL,
                    state_json TEXT NOT NULL,
                    created_at TEXT NOT NULL,
                    FOREIGN KEY (conversation_id)
                        REFERENCES conversations(id)
                        ON DELETE CASCADE
                );

                CREATE INDEX IF NOT EXISTS idx_conversations_customer
                    ON conversations(customer_id);

                CREATE INDEX IF NOT EXISTS idx_messages_conversation
                    ON messages(conversation_id, created_at);

                CREATE INDEX IF NOT EXISTS idx_checkpoints_conversation
                    ON checkpoints(conversation_id, turn);
                """
            )

    async def initialize(self) -> None:
        async with self._init_lock:
            if self._initialized:
                return
            await asyncio.to_thread(self._initialize_sync)
            self._initialized = True

    def _create_conversation_sync(
        self,
        customer_id: str,
        metadata: dict[str, Any] | None = None,
        conversation_id: str | None = None,
    ) -> dict[str, Any]:

        conversation_id = conversation_id or str(uuid.uuid4())
        now = _utc_now()
        metadata = metadata or {}

        with self._connect() as connection:
            connection.execute(
                """
                INSERT INTO conversations (
                    id, customer_id, created_at, updated_at, metadata_json
                ) VALUES (?, ?, ?, ?, ?)
                """,
                (
                    conversation_id,
                    customer_id,
                    now,
                    now,
                    json.dumps(metadata),
                ),
            )

        return {
            "id": conversation_id,
            "customer_id": customer_id,
            "created_at": now,
            "updated_at": now,
            "metadata": metadata,
        }

    async def create_conversation(
        self,
        customer_id: str,
        metadata: dict[str, Any] | None = None,
        conversation_id: str | None = None,
    ) -> dict[str, Any]:
        await self.initialize()
        return await asyncio.to_thread(
            self._create_conversation_sync,
            customer_id,
            metadata,
            conversation_id,
        )

    def _get_conversation_sync(
        self,
        conversation_id: str,
        customer_id: str,
    ) -> dict[str, Any] | None:

        with self._connect() as connection:
            row = connection.execute(
                """
                SELECT id, customer_id, created_at, updated_at, metadata_json
                FROM conversations
                WHERE id = ? AND customer_id = ?
                """,
                (conversation_id, customer_id),
            ).fetchone()

        if row is None:
            return None

        return {
            "id": row["id"],
            "customer_id": row["customer_id"],
            "created_at": row["created_at"],
            "updated_at": row["updated_at"],
            "metadata": json.loads(row["metadata_json"] or "{}"),
        }

    async def get_conversation(
        self,
        conversation_id: str,
        customer_id: str,
    ) -> dict[str, Any] | None:
        await self.initialize()
        return await asyncio.to_thread(
            self._get_conversation_sync,
            conversation_id,
            customer_id,
        )

    def _list_conversations_sync(
        self,
        customer_id: str,
        limit: int = 20,
    ) -> list[dict[str, Any]]:

        with self._connect() as connection:
            rows = connection.execute(
                """
                SELECT id, customer_id, created_at, updated_at, metadata_json
                FROM conversations
                WHERE customer_id = ?
                ORDER BY updated_at DESC
                LIMIT ?
                """,
                (customer_id, limit),
            ).fetchall()

        return [
            {
                "id": row["id"],
                "customer_id": row["customer_id"],
                "created_at": row["created_at"],
                "updated_at": row["updated_at"],
                "metadata": json.loads(row["metadata_json"] or "{}"),
            }
            for row in rows
        ]

    async def list_conversations(
        self,
        customer_id: str,
        limit: int = 20,
    ) -> list[dict[str, Any]]:
        await self.initialize()
        return await asyncio.to_thread(
            self._list_conversations_sync,
            customer_id,
            limit,
        )

    def _add_message_sync(
        self,
        *,
        conversation_id: str,
        customer_id: str,
        role: str,
        content: str,
        metadata: dict[str, Any] | None = None,
    ) -> dict[str, Any]:

        conversation = self._get_conversation_sync(conversation_id, customer_id)
        if conversation is None:
            raise PermissionError(
                "Conversation not found for this customer"
            )

        message_id = str(uuid.uuid4())
        now = _utc_now()
        metadata = metadata or {}

        with self._connect() as connection:
            connection.execute(
                """
                INSERT INTO messages (
                    id, conversation_id, customer_id, role,
                    content, created_at, metadata_json
                ) VALUES (?, ?, ?, ?, ?, ?, ?)
                """,
                (
                    message_id,
                    conversation_id,
                    customer_id,
                    role,
                    content,
                    now,
                    json.dumps(metadata),
                ),
            )
            connection.execute(
                """
                UPDATE conversations
                SET updated_at = ?
                WHERE id = ? AND customer_id = ?
                """,
                (now, conversation_id, customer_id),
            )

        return {
            "id": message_id,
            "conversation_id": conversation_id,
            "customer_id": customer_id,
            "role": role,
            "content": content,
            "created_at": now,
            "metadata": metadata,
        }

    async def add_message(
        self,
        *,
        conversation_id: str,
        customer_id: str,
        role: str,
        content: str,
        metadata: dict[str, Any] | None = None,
    ) -> dict[str, Any]:
        await self.initialize()
        return await asyncio.to_thread(
            self._add_message_sync,
            conversation_id=conversation_id,
            customer_id=customer_id,
            role=role,
            content=content,
            metadata=metadata,
        )

    def _get_messages_sync(
        self,
        conversation_id: str,
        customer_id: str,
        limit: int = 20,
    ) -> list[dict[str, Any]]:

        conversation = self._get_conversation_sync(conversation_id, customer_id)
        if conversation is None:
            raise PermissionError(
                "Conversation not found for this customer"
            )

        with self._connect() as connection:
            rows = connection.execute(
                """
                SELECT id, conversation_id, customer_id, role,
                       content, created_at, metadata_json
                FROM messages
                WHERE conversation_id = ? AND customer_id = ?
                ORDER BY created_at ASC
                LIMIT ?
                """,
                (conversation_id, customer_id, limit),
            ).fetchall()

        return [
            {
                "id": row["id"],
                "conversation_id": row["conversation_id"],
                "customer_id": row["customer_id"],
                "role": row["role"],
                "content": row["content"],
                "created_at": row["created_at"],
                "metadata": json.loads(row["metadata_json"] or "{}"),
            }
            for row in rows
        ]

    async def get_messages(
        self,
        conversation_id: str,
        customer_id: str,
        limit: int = 20,
    ) -> list[dict[str, Any]]:
        await self.initialize()
        return await asyncio.to_thread(
            self._get_messages_sync,
            conversation_id,
            customer_id,
            limit,
        )

    def _save_checkpoint_sync(
        self,
        *,
        conversation_id: str,
        customer_id: str,
        turn: int,
        state: dict[str, Any],
    ) -> dict[str, Any]:

        conversation = self._get_conversation_sync(conversation_id, customer_id)
        if conversation is None:
            raise PermissionError(
                "Conversation not found for this customer"
            )

        checkpoint_id = str(uuid.uuid4())
        now = _utc_now()

        with self._connect() as connection:
            connection.execute(
                """
                INSERT INTO checkpoints (
                    id, conversation_id, customer_id, turn,
                    state_json, created_at
                ) VALUES (?, ?, ?, ?, ?, ?)
                """,
                (
                    checkpoint_id,
                    conversation_id,
                    customer_id,
                    turn,
                    json.dumps(state),
                    now,
                ),
            )

        return {
            "id": checkpoint_id,
            "conversation_id": conversation_id,
            "customer_id": customer_id,
            "turn": turn,
            "created_at": now,
        }

    async def save_checkpoint(
        self,
        *,
        conversation_id: str,
        customer_id: str,
        turn: int,
        state: dict[str, Any],
    ) -> dict[str, Any]:
        await self.initialize()
        return await asyncio.to_thread(
            self._save_checkpoint_sync,
            conversation_id=conversation_id,
            customer_id=customer_id,
            turn=turn,
            state=state,
        )

    def _latest_checkpoint_sync(
        self,
        conversation_id: str,
        customer_id: str,
    ) -> dict[str, Any] | None:

        conversation = self._get_conversation_sync(conversation_id, customer_id)
        if conversation is None:
            raise PermissionError(
                "Conversation not found for this customer"
            )

        with self._connect() as connection:
            row = connection.execute(
                """
                SELECT id, conversation_id, customer_id, turn,
                       state_json, created_at
                FROM checkpoints
                WHERE conversation_id = ? AND customer_id = ?
                ORDER BY turn DESC
                LIMIT 1
                """,
                (conversation_id, customer_id),
            ).fetchone()

        if row is None:
            return None

        return {
            "id": row["id"],
            "conversation_id": row["conversation_id"],
            "customer_id": row["customer_id"],
            "turn": row["turn"],
            "state": json.loads(row["state_json"]),
            "created_at": row["created_at"],
        }

    async def latest_checkpoint(
        self,
        conversation_id: str,
        customer_id: str,
    ) -> dict[str, Any] | None:
        await self.initialize()
        return await asyncio.to_thread(
            self._latest_checkpoint_sync,
            conversation_id,
            customer_id,
        )
