from __future__ import annotations

import hashlib
import json
import shutil
import sqlite3
import uuid
from collections.abc import Sequence
from dataclasses import dataclass
from datetime import UTC, datetime
from pathlib import Path


def _now_iso() -> str:
    return datetime.now(UTC).isoformat(timespec="seconds")


def _make_title(scenario: str, preset_name: str) -> str:
    first_line = " ".join(scenario.strip().splitlines()).strip()
    if not first_line:
        return f"Untitled ({preset_name})"
    if len(first_line) > 52:
        return f"{first_line[:49].rstrip()}..."
    return first_line


@dataclass(frozen=True)
class ProjectRecord:
    id: str
    name: str
    created_at: str
    updated_at: str


@dataclass(frozen=True)
class PromptVersion:
    label: str
    prompt: str
    instruction: str = ""


@dataclass(frozen=True)
class ConversationRecord:
    id: str
    project_id: str
    title: str
    preset_name: str
    task_mode: str
    effective_mode: str
    system_prompt: str
    scenario: str
    image_paths: list[str]
    versions: list[PromptVersion]
    created_at: str
    updated_at: str


class HistoryStore:
    """SQLite-backed storage for Projects -> Conversations -> Prompt Versions."""

    def __init__(self, data_dir: str | Path) -> None:
        self.data_dir = Path(data_dir).expanduser().resolve()
        self.images_dir = self.data_dir / "images"
        self.db_path = self.data_dir / "history.db"
        self.data_dir.mkdir(parents=True, exist_ok=True)
        self.images_dir.mkdir(parents=True, exist_ok=True)
        self._init_db()
        self.ensure_default_project()

    def _connect(self) -> sqlite3.Connection:
        conn = sqlite3.connect(self.db_path)
        conn.row_factory = sqlite3.Row
        conn.execute("PRAGMA foreign_keys = ON")
        return conn

    def _init_db(self) -> None:
        with self._connect() as conn:
            conn.executescript(
                """
                CREATE TABLE IF NOT EXISTS projects (
                    id TEXT PRIMARY KEY,
                    name TEXT NOT NULL UNIQUE,
                    created_at TEXT NOT NULL,
                    updated_at TEXT NOT NULL
                );

                CREATE TABLE IF NOT EXISTS conversations (
                    id TEXT PRIMARY KEY,
                    project_id TEXT NOT NULL,
                    title TEXT NOT NULL,
                    preset_name TEXT NOT NULL,
                    task_mode TEXT NOT NULL,
                    effective_mode TEXT NOT NULL,
                    system_prompt TEXT NOT NULL,
                    scenario TEXT NOT NULL,
                    image_paths_json TEXT NOT NULL,
                    versions_json TEXT NOT NULL,
                    created_at TEXT NOT NULL,
                    updated_at TEXT NOT NULL,
                    FOREIGN KEY (project_id) REFERENCES projects(id) ON DELETE CASCADE
                );

                CREATE INDEX IF NOT EXISTS idx_conversations_project_updated
                    ON conversations (project_id, updated_at DESC);
                """
            )

    def ensure_default_project(self) -> ProjectRecord:
        projects = self.list_projects()
        if projects:
            return projects[0]
        return self.create_project("Default")

    def list_projects(self) -> list[ProjectRecord]:
        with self._connect() as conn:
            rows = conn.execute(
                "SELECT id, name, created_at, updated_at FROM projects ORDER BY updated_at DESC, name ASC"
            ).fetchall()
        return [
            ProjectRecord(
                id=row["id"],
                name=row["name"],
                created_at=row["created_at"],
                updated_at=row["updated_at"],
            )
            for row in rows
        ]

    def create_project(self, name: str) -> ProjectRecord:
        clean_name = name.strip()
        if not clean_name:
            raise ValueError("Project name cannot be empty.")

        now = _now_iso()
        project_id = str(uuid.uuid4())
        with self._connect() as conn:
            existing = conn.execute(
                "SELECT id, name, created_at, updated_at FROM projects WHERE lower(name) = lower(?)",
                (clean_name,),
            ).fetchone()
            if existing:
                return ProjectRecord(
                    id=existing["id"],
                    name=existing["name"],
                    created_at=existing["created_at"],
                    updated_at=existing["updated_at"],
                )

            conn.execute(
                "INSERT INTO projects (id, name, created_at, updated_at) VALUES (?, ?, ?, ?)",
                (project_id, clean_name, now, now),
            )
        return ProjectRecord(id=project_id, name=clean_name, created_at=now, updated_at=now)

    def delete_project(self, project_id: str) -> ProjectRecord:
        with self._connect() as conn:
            conn.execute("DELETE FROM projects WHERE id = ?", (project_id,))
        return self.ensure_default_project()

    def persist_images(self, image_paths: Sequence[str | Path]) -> list[str]:
        """Copy uploaded images into data_dir/images (deduplicated by SHA-256) so history survives restarts."""
        persisted: list[str] = []
        for raw_path in image_paths:
            src = Path(raw_path)
            if not src.is_file():
                continue
            try:
                if src.resolve().parent == self.images_dir.resolve():
                    persisted.append(str(src.resolve()))
                    continue
            except OSError:
                pass

            digest = hashlib.sha256(src.read_bytes()).hexdigest()[:16]
            suffix = src.suffix.lower() if src.suffix else ".png"
            dest = self.images_dir / f"{digest}{suffix}"
            if not dest.exists():
                shutil.copy2(src, dest)
            persisted.append(str(dest))
        return persisted

    def _row_to_conversation(self, row: sqlite3.Row) -> ConversationRecord:
        raw_images = json.loads(row["image_paths_json"])
        existing_images = [p for p in raw_images if isinstance(p, str) and Path(p).is_file()]
        raw_versions = json.loads(row["versions_json"])
        versions = [
            PromptVersion(
                label=str(item.get("label", "")),
                prompt=str(item.get("prompt", "")),
                instruction=str(item.get("instruction", "")),
            )
            for item in raw_versions
            if isinstance(item, dict)
        ]
        return ConversationRecord(
            id=row["id"],
            project_id=row["project_id"],
            title=row["title"],
            preset_name=row["preset_name"],
            task_mode=row["task_mode"],
            effective_mode=row["effective_mode"],
            system_prompt=row["system_prompt"],
            scenario=row["scenario"],
            image_paths=existing_images,
            versions=versions,
            created_at=row["created_at"],
            updated_at=row["updated_at"],
        )

    def list_conversations(self, project_id: str) -> list[ConversationRecord]:
        with self._connect() as conn:
            rows = conn.execute(
                """
                SELECT * FROM conversations
                WHERE project_id = ?
                ORDER BY updated_at DESC
                """,
                (project_id,),
            ).fetchall()
        return [self._row_to_conversation(row) for row in rows]

    def get_conversation(self, conversation_id: str) -> ConversationRecord | None:
        with self._connect() as conn:
            row = conn.execute(
                "SELECT * FROM conversations WHERE id = ?",
                (conversation_id,),
            ).fetchone()
        return self._row_to_conversation(row) if row else None

    def create_conversation(
        self,
        *,
        project_id: str,
        preset_name: str,
        task_mode: str,
        effective_mode: str,
        system_prompt: str,
        scenario: str,
        image_paths: Sequence[str | Path],
        initial_version: PromptVersion,
        title: str | None = None,
    ) -> ConversationRecord:
        now = _now_iso()
        conv_id = str(uuid.uuid4())
        persisted_images = self.persist_images(image_paths)
        conv_title = (title or "").strip() or _make_title(scenario, preset_name)
        versions = [initial_version]

        with self._connect() as conn:
            conn.execute(
                """
                INSERT INTO conversations (
                    id, project_id, title, preset_name, task_mode, effective_mode,
                    system_prompt, scenario, image_paths_json, versions_json,
                    created_at, updated_at
                ) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
                """,
                (
                    conv_id,
                    project_id,
                    conv_title,
                    preset_name,
                    task_mode,
                    effective_mode,
                    system_prompt,
                    scenario,
                    json.dumps(persisted_images),
                    json.dumps([vars(v) for v in versions]),
                    now,
                    now,
                ),
            )
            conn.execute("UPDATE projects SET updated_at = ? WHERE id = ?", (now, project_id))

        return ConversationRecord(
            id=conv_id,
            project_id=project_id,
            title=conv_title,
            preset_name=preset_name,
            task_mode=task_mode,
            effective_mode=effective_mode,
            system_prompt=system_prompt,
            scenario=scenario,
            image_paths=persisted_images,
            versions=versions,
            created_at=now,
            updated_at=now,
        )

    def append_version(
        self,
        conversation_id: str,
        new_version: PromptVersion,
        system_prompt: str | None = None,
    ) -> ConversationRecord | None:
        conv = self.get_conversation(conversation_id)
        if not conv:
            return None

        now = _now_iso()
        updated_versions = [*conv.versions, new_version]
        updated_system = system_prompt if system_prompt is not None else conv.system_prompt

        with self._connect() as conn:
            conn.execute(
                """
                UPDATE conversations
                SET versions_json = ?, system_prompt = ?, updated_at = ?
                WHERE id = ?
                """,
                (
                    json.dumps([vars(v) for v in updated_versions]),
                    updated_system,
                    now,
                    conversation_id,
                ),
            )
            conn.execute("UPDATE projects SET updated_at = ? WHERE id = ?", (now, conv.project_id))

        return self.get_conversation(conversation_id)

    def delete_conversation(self, conversation_id: str) -> None:
        with self._connect() as conn:
            conn.execute("DELETE FROM conversations WHERE id = ?", (conversation_id,))
