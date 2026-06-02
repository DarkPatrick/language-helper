from __future__ import annotations

import json
import sqlite3
from collections.abc import Iterable
from datetime import UTC, datetime, timedelta
from pathlib import Path
from typing import Any

from language_helper.models import Entity, EntityType, Language, Level, Student


def utc_now() -> str:
    return datetime.now(UTC).isoformat(timespec="seconds")


def _json(value: Any) -> str:
    return json.dumps(value, ensure_ascii=False, sort_keys=True)


def _loads(value: str | None, fallback: Any) -> Any:
    if not value:
        return fallback
    try:
        return json.loads(value)
    except json.JSONDecodeError:
        return fallback


class Database:
    def __init__(self, path: Path):
        self.path = path
        self.path.parent.mkdir(parents=True, exist_ok=True)
        self.connection = sqlite3.connect(self.path)
        self.connection.row_factory = sqlite3.Row
        self.connection.execute("PRAGMA foreign_keys = ON")

    def close(self) -> None:
        self.connection.close()

    def initialize(self) -> None:
        self.connection.executescript(
            """
            CREATE TABLE IF NOT EXISTS entities (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                language TEXT NOT NULL,
                entity_type TEXT NOT NULL,
                value TEXT NOT NULL,
                translations_ru TEXT NOT NULL DEFAULT '[]',
                links TEXT NOT NULL DEFAULT '[]',
                level TEXT NOT NULL DEFAULT 'A1',
                comments_ru TEXT NOT NULL DEFAULT '',
                metadata TEXT NOT NULL DEFAULT '{}',
                source TEXT NOT NULL DEFAULT 'manual',
                created_at TEXT NOT NULL,
                updated_at TEXT NOT NULL,
                UNIQUE(language, entity_type, value)
            );

            CREATE INDEX IF NOT EXISTS idx_entities_language ON entities(language);
            CREATE INDEX IF NOT EXISTS idx_entities_level ON entities(level);

            CREATE TABLE IF NOT EXISTS students (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                nickname TEXT NOT NULL,
                email TEXT NOT NULL UNIQUE,
                password_hash TEXT NOT NULL DEFAULT '',
                registered_at TEXT NOT NULL,
                last_practiced_at TEXT,
                is_admin INTEGER NOT NULL DEFAULT 0
            );

            CREATE TABLE IF NOT EXISTS student_language_progress (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                student_id INTEGER NOT NULL REFERENCES students(id) ON DELETE CASCADE,
                language TEXT NOT NULL,
                started_at TEXT NOT NULL,
                last_practiced_at TEXT,
                total_seconds INTEGER NOT NULL DEFAULT 0,
                level TEXT NOT NULL DEFAULT 'A1',
                vocabulary_estimate INTEGER NOT NULL DEFAULT 0,
                UNIQUE(student_id, language)
            );

            CREATE TABLE IF NOT EXISTS student_entity_progress (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                student_id INTEGER NOT NULL REFERENCES students(id) ON DELETE CASCADE,
                entity_id INTEGER NOT NULL REFERENCES entities(id) ON DELETE CASCADE,
                last_practiced_at TEXT,
                exercise_type TEXT,
                success INTEGER NOT NULL DEFAULT 0,
                difficulty_rating INTEGER,
                attempts INTEGER NOT NULL DEFAULT 0,
                successes INTEGER NOT NULL DEFAULT 0,
                next_due_at TEXT,
                notes TEXT NOT NULL DEFAULT '',
                UNIQUE(student_id, entity_id)
            );

            CREATE TABLE IF NOT EXISTS exercise_attempts (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                student_id INTEGER NOT NULL REFERENCES students(id) ON DELETE CASCADE,
                entity_id INTEGER REFERENCES entities(id) ON DELETE SET NULL,
                language TEXT NOT NULL,
                exercise_type TEXT NOT NULL,
                answer TEXT NOT NULL DEFAULT '',
                success INTEGER NOT NULL DEFAULT 0,
                difficulty_rating INTEGER,
                feedback_ru TEXT NOT NULL DEFAULT '',
                created_at TEXT NOT NULL
            );

            CREATE TABLE IF NOT EXISTS agent_runs (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                agent_name TEXT NOT NULL,
                reason TEXT NOT NULL,
                model TEXT NOT NULL,
                status TEXT NOT NULL,
                input_count INTEGER NOT NULL DEFAULT 0,
                output_count INTEGER NOT NULL DEFAULT 0,
                message_ru TEXT NOT NULL DEFAULT '',
                created_at TEXT NOT NULL
            );
            """
        )
        self.connection.commit()

    def entity_count(self, *, language: Language | None = None) -> int:
        if language is None or language == Language.MIXED:
            row = self.connection.execute("SELECT COUNT(*) AS count FROM entities").fetchone()
        else:
            row = self.connection.execute(
                "SELECT COUNT(*) AS count FROM entities WHERE language = ?",
                (language.value,),
            ).fetchone()
        return int(row["count"])

    def list_entities(
        self,
        *,
        language: Language | None = None,
        include_theory: bool = True,
        limit: int | None = None,
        offset: int = 0,
    ) -> list[Entity]:
        where: list[str] = []
        params: list[Any] = []
        if language and language != Language.MIXED:
            where.append("language = ?")
            params.append(language.value)
        if not include_theory:
            where.append("entity_type != ?")
            params.append(EntityType.THEORY.value)
        sql = "SELECT * FROM entities"
        if where:
            sql += " WHERE " + " AND ".join(where)
        sql += " ORDER BY level, id"
        if limit is not None:
            sql += " LIMIT ? OFFSET ?"
            params.extend([limit, offset])
        rows = self.connection.execute(sql, params).fetchall()
        return [self._entity_from_row(row) for row in rows]

    def get_entity(self, entity_id: int) -> Entity | None:
        row = self.connection.execute("SELECT * FROM entities WHERE id = ?", (entity_id,)).fetchone()
        return self._entity_from_row(row) if row else None

    def upsert_entity(self, entity: Entity) -> Entity:
        now = utc_now()
        if entity.id is not None:
            self.connection.execute(
                """
                UPDATE entities
                SET language = ?, entity_type = ?, value = ?, translations_ru = ?, links = ?,
                    level = ?, comments_ru = ?, metadata = ?, source = ?, updated_at = ?
                WHERE id = ?
                """,
                self._entity_values(entity, updated_at=now) + (entity.id,),
            )
        else:
            cursor = self.connection.execute(
                """
                INSERT INTO entities (
                    language, entity_type, value, translations_ru, links, level,
                    comments_ru, metadata, source, created_at, updated_at
                )
                VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
                ON CONFLICT(language, entity_type, value) DO UPDATE SET
                    translations_ru = excluded.translations_ru,
                    links = excluded.links,
                    level = excluded.level,
                    comments_ru = excluded.comments_ru,
                    metadata = excluded.metadata,
                    source = excluded.source,
                    updated_at = excluded.updated_at
                RETURNING id
                """,
                self._entity_values(entity, created_at=now, updated_at=now),
            )
            entity.id = int(cursor.fetchone()["id"])
        self.connection.commit()
        return entity

    def bulk_upsert_entities(self, entities: Iterable[Entity]) -> list[Entity]:
        saved = []
        for entity in entities:
            saved.append(self.upsert_entity(entity))
        return saved

    def find_duplicate(self, entity: Entity) -> Entity | None:
        row = self.connection.execute(
            """
            SELECT * FROM entities
            WHERE language = ? AND entity_type = ? AND lower(value) = lower(?) AND (? IS NULL OR id != ?)
            LIMIT 1
            """,
            (entity.language.value, entity.entity_type.value, entity.value, entity.id, entity.id),
        ).fetchone()
        return self._entity_from_row(row) if row else None

    def remove_local_duplicates(self) -> int:
        rows = self.connection.execute(
            """
            SELECT id, language, entity_type, lower(value) AS key
            FROM entities
            ORDER BY language, entity_type, lower(value), id
            """
        ).fetchall()
        seen: set[tuple[str, str, str]] = set()
        duplicate_ids: list[int] = []
        for row in rows:
            key = (row["language"], row["entity_type"], row["key"])
            if key in seen:
                duplicate_ids.append(int(row["id"]))
            else:
                seen.add(key)
        if not duplicate_ids:
            return 0
        placeholders = ",".join("?" for _ in duplicate_ids)
        self.connection.execute(f"DELETE FROM entities WHERE id IN ({placeholders})", duplicate_ids)
        self.connection.commit()
        return len(duplicate_ids)

    def get_or_create_student(
        self,
        *,
        nickname: str,
        email: str,
        password_hash: str = "",
        is_admin: bool = False,
    ) -> Student:
        normalized_email = email.strip().lower()
        row = self.connection.execute("SELECT * FROM students WHERE email = ?", (normalized_email,)).fetchone()
        if row:
            student = self._student_from_row(row)
            if is_admin and not student.is_admin:
                self.connection.execute("UPDATE students SET is_admin = 1 WHERE id = ?", (student.id,))
                self.connection.commit()
                student.is_admin = True
            return student

        now = utc_now()
        cursor = self.connection.execute(
            """
            INSERT INTO students (nickname, email, password_hash, registered_at, is_admin)
            VALUES (?, ?, ?, ?, ?)
            """,
            (nickname.strip() or normalized_email, normalized_email, password_hash, now, int(is_admin)),
        )
        self.connection.commit()
        return Student(
            id=int(cursor.lastrowid),
            nickname=nickname.strip() or normalized_email,
            email=normalized_email,
            password_hash=password_hash,
            registered_at=now,
            is_admin=is_admin,
        )

    def ensure_language_progress(self, student_id: int, language: Language) -> None:
        if language == Language.MIXED:
            for concrete in (Language.GREEK, Language.JAPANESE):
                self.ensure_language_progress(student_id, concrete)
            return
        now = utc_now()
        self.connection.execute(
            """
            INSERT INTO student_language_progress (student_id, language, started_at)
            VALUES (?, ?, ?)
            ON CONFLICT(student_id, language) DO NOTHING
            """,
            (student_id, language.value, now),
        )
        self.connection.commit()

    def progress_summary(self, student_id: int) -> dict[str, Any]:
        rows = self.connection.execute(
            """
            SELECT e.language, COUNT(*) AS practiced, SUM(p.successes) AS successes
            FROM student_entity_progress p
            JOIN entities e ON e.id = p.entity_id
            WHERE p.student_id = ?
            GROUP BY e.language
            """,
            (student_id,),
        ).fetchall()
        return {
            row["language"]: {
                "practiced": int(row["practiced"] or 0),
                "successes": int(row["successes"] or 0),
            }
            for row in rows
        }

    def due_entities(self, *, student_id: int, language: Language, limit: int = 20) -> list[Entity]:
        params: list[Any] = [student_id]
        language_filter = ""
        if language != Language.MIXED:
            language_filter = "AND e.language = ?"
            params.append(language.value)
        params.append(limit)
        rows = self.connection.execute(
            f"""
            SELECT e.*
            FROM entities e
            LEFT JOIN student_entity_progress p ON p.entity_id = e.id AND p.student_id = ?
            WHERE e.entity_type != 'theory' {language_filter}
            ORDER BY
                CASE WHEN p.id IS NULL THEN 0 ELSE 1 END,
                COALESCE(p.next_due_at, '1970-01-01T00:00:00+00:00'),
                e.level,
                RANDOM()
            LIMIT ?
            """,
            params,
        ).fetchall()
        return [self._entity_from_row(row) for row in rows]

    def theory_entities(self, *, language: Language, limit: int = 5) -> list[Entity]:
        if language == Language.MIXED:
            rows = self.connection.execute(
                "SELECT * FROM entities WHERE entity_type = ? ORDER BY id LIMIT ?",
                (EntityType.THEORY.value, limit),
            ).fetchall()
        else:
            rows = self.connection.execute(
                "SELECT * FROM entities WHERE entity_type = ? AND language = ? ORDER BY id LIMIT ?",
                (EntityType.THEORY.value, language.value, limit),
            ).fetchall()
        return [self._entity_from_row(row) for row in rows]

    def record_attempt(
        self,
        *,
        student_id: int,
        entity_ids: list[int],
        language: Language,
        exercise_type: str,
        answer: str,
        success: bool,
        feedback_ru: str,
        difficulty_rating: int | None = None,
    ) -> None:
        now = utc_now()
        for entity_id in entity_ids or [None]:
            self.connection.execute(
                """
                INSERT INTO exercise_attempts (
                    student_id, entity_id, language, exercise_type, answer, success,
                    difficulty_rating, feedback_ru, created_at
                )
                VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?)
                """,
                (
                    student_id,
                    entity_id,
                    language.value,
                    exercise_type,
                    answer,
                    int(success),
                    difficulty_rating,
                    feedback_ru,
                    now,
                ),
            )
            if entity_id is not None:
                next_due = datetime.now(UTC) + timedelta(days=max(1, difficulty_rating or 1) if success else 0)
                self.connection.execute(
                    """
                    INSERT INTO student_entity_progress (
                        student_id, entity_id, last_practiced_at, exercise_type, success,
                        difficulty_rating, attempts, successes, next_due_at
                    )
                    VALUES (?, ?, ?, ?, ?, ?, 1, ?, ?)
                    ON CONFLICT(student_id, entity_id) DO UPDATE SET
                        last_practiced_at = excluded.last_practiced_at,
                        exercise_type = excluded.exercise_type,
                        success = excluded.success,
                        difficulty_rating = excluded.difficulty_rating,
                        attempts = student_entity_progress.attempts + 1,
                        successes = student_entity_progress.successes + excluded.successes,
                        next_due_at = excluded.next_due_at
                    """,
                    (
                        student_id,
                        entity_id,
                        now,
                        exercise_type,
                        int(success),
                        difficulty_rating,
                        int(success),
                        next_due.isoformat(timespec="seconds"),
                    ),
                )
        self.connection.execute("UPDATE students SET last_practiced_at = ? WHERE id = ?", (now, student_id))
        if language == Language.MIXED:
            for concrete in (Language.GREEK, Language.JAPANESE):
                self._touch_language_progress(student_id, concrete, now, success)
        else:
            self._touch_language_progress(student_id, language, now, success)
        self.connection.commit()

    def log_agent_run(
        self,
        *,
        agent_name: str,
        reason: str,
        model: str,
        status: str,
        input_count: int = 0,
        output_count: int = 0,
        message_ru: str = "",
    ) -> None:
        self.connection.execute(
            """
            INSERT INTO agent_runs (
                agent_name, reason, model, status, input_count, output_count, message_ru, created_at
            )
            VALUES (?, ?, ?, ?, ?, ?, ?, ?)
            """,
            (agent_name, reason, model, status, input_count, output_count, message_ru, utc_now()),
        )
        self.connection.commit()

    def _touch_language_progress(self, student_id: int, language: Language, now: str, success: bool) -> None:
        self.ensure_language_progress(student_id, language)
        self.connection.execute(
            """
            UPDATE student_language_progress
            SET last_practiced_at = ?,
                vocabulary_estimate = vocabulary_estimate + ?
            WHERE student_id = ? AND language = ?
            """,
            (now, 1 if success else 0, student_id, language.value),
        )

    def _entity_values(self, entity: Entity, *, created_at: str | None = None, updated_at: str) -> tuple[Any, ...]:
        values = (
            entity.language.value,
            entity.entity_type.value,
            entity.value,
            _json(entity.translations_ru),
            _json(entity.links),
            entity.level.value,
            entity.comments_ru,
            _json(entity.metadata),
            entity.source,
        )
        if created_at is not None:
            return values + (created_at, updated_at)
        return values + (updated_at,)

    def _entity_from_row(self, row: sqlite3.Row) -> Entity:
        return Entity(
            id=int(row["id"]),
            language=Language(row["language"]),
            entity_type=EntityType(row["entity_type"]),
            value=row["value"],
            translations_ru=list(_loads(row["translations_ru"], [])),
            links=list(_loads(row["links"], [])),
            level=Level(row["level"]),
            comments_ru=row["comments_ru"],
            metadata=dict(_loads(row["metadata"], {})),
            source=row["source"],
        )

    def _student_from_row(self, row: sqlite3.Row) -> Student:
        return Student(
            id=int(row["id"]),
            nickname=row["nickname"],
            email=row["email"],
            password_hash=row["password_hash"],
            registered_at=row["registered_at"],
            last_practiced_at=row["last_practiced_at"],
            is_admin=bool(row["is_admin"]),
        )

