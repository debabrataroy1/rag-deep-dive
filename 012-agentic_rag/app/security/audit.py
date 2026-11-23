import asyncio
import json
import logging
import sqlite3
import uuid
from datetime import datetime, timezone
from pathlib import Path
from typing import Any


logger = logging.getLogger("audit")


class AuditLogger:

    def __init__(self, db_path: str):
        self.db_path = Path(db_path)
        self.db_path.parent.mkdir(parents=True, exist_ok=True)
        self._initialized = False
        self._lock = asyncio.Lock()

    def _connect(self) -> sqlite3.Connection:
        connection = sqlite3.connect(self.db_path, check_same_thread=False)
        connection.row_factory = sqlite3.Row
        return connection

    def _initialize_sync(self) -> None:
        with self._connect() as connection:
            connection.execute(
                """
                CREATE TABLE IF NOT EXISTS audit_events (
                    id TEXT PRIMARY KEY,
                    created_at TEXT NOT NULL,
                    actor_key TEXT,
                    actor_role TEXT,
                    customer_id TEXT,
                    action TEXT NOT NULL,
                    resource TEXT,
                    success INTEGER NOT NULL,
                    detail_json TEXT NOT NULL
                )
                """
            )

    async def initialize(self) -> None:
        async with self._lock:
            if self._initialized:
                return
            await asyncio.to_thread(self._initialize_sync)
            self._initialized = True

    def _log_sync(
        self,
        *,
        actor_key: str | None,
        actor_role: str | None,
        customer_id: str | None,
        action: str,
        resource: str | None,
        success: bool,
        detail: dict[str, Any] | None,
    ) -> None:

        event_id = str(uuid.uuid4())
        created_at = datetime.now(timezone.utc).isoformat()
        payload = detail or {}

        with self._connect() as connection:
            connection.execute(
                """
                INSERT INTO audit_events (
                    id, created_at, actor_key, actor_role, customer_id,
                    action, resource, success, detail_json
                ) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?)
                """,
                (
                    event_id,
                    created_at,
                    actor_key,
                    actor_role,
                    customer_id,
                    action,
                    resource,
                    1 if success else 0,
                    json.dumps(payload),
                ),
            )

        logger.info(
            "audit action=%s success=%s actor=%s role=%s customer=%s resource=%s",
            action,
            success,
            actor_key,
            actor_role,
            customer_id,
            resource,
        )

    async def log(
        self,
        *,
        actor_key: str | None,
        actor_role: str | None,
        customer_id: str | None = None,
        action: str,
        resource: str | None = None,
        success: bool = True,
        detail: dict[str, Any] | None = None,
    ) -> None:

        await self.initialize()
        await asyncio.to_thread(
            self._log_sync,
            actor_key=actor_key,
            actor_role=actor_role,
            customer_id=customer_id,
            action=action,
            resource=resource,
            success=success,
            detail=detail,
        )
