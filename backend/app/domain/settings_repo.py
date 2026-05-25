from __future__ import annotations
import json
from datetime import datetime, timezone
from .base import BaseRepo


class SettingsRepo(BaseRepo):
    def get_app_settings_payload(self) -> dict[str, object]:
        with self._connect() as connection:
            row = connection.execute(
                """
                SELECT value
                FROM app_settings
                WHERE key = 'main'
                """
            ).fetchone()
        if not row:
            return {}
        try:
            payload = json.loads(row["value"])
        except (TypeError, json.JSONDecodeError, KeyError):
            return {}
        return payload if isinstance(payload, dict) else {}

    def save_app_settings_payload(self, payload: dict[str, object]) -> None:
        serialized = json.dumps(payload, ensure_ascii=False)
        now = datetime.now(timezone.utc).isoformat()
        with self._connect() as connection:
            connection.execute(
                """
                INSERT INTO app_settings (key, value, updated_at)
                VALUES ('main', ?, ?)
                ON CONFLICT(key) DO UPDATE SET value = excluded.value, updated_at = excluded.updated_at
                """,
                (serialized, now),
            )
