from __future__ import annotations

from pathlib import Path

from language_helper.agents import ContentAgent, CuratorAgent, TutorAgent
from language_helper.config import Settings
from language_helper.db import Database
from language_helper.documents import DocumentRepository
from language_helper.exercise_types import ExerciseFactory
from language_helper.models import Entity, EvaluationResult, Exercise, ExerciseMode, ExerciseType, Language, Student
from language_helper.openai_client import OpenAIClient
from language_helper.serialization import to_jsonable


class LanguageHelperService:
    def __init__(self, settings: Settings | None = None):
        self.settings = settings or Settings.from_env()
        self.db = Database(Path(self.settings.database_path))
        self.documents = DocumentRepository(Path(self.settings.learning_documents_path))
        self.client = OpenAIClient(self.settings)
        self.content_agent = ContentAgent(self.db, self.documents, self.client)
        self.curator_agent = CuratorAgent(self.db, self.client)
        self.tutor_agent = TutorAgent(self.db, self.documents, self.client)
        self.exercise_factory = ExerciseFactory()
        self.db.initialize()

    def close(self) -> None:
        self.db.close()

    def bootstrap(self) -> dict[str, str | int]:
        added = self.content_agent.ensure_initial_entities(target_count=100)
        curation = self.curator_agent.curate_database()
        return {"added": added, "curation": curation}

    def login_or_register(
        self,
        *,
        nickname: str,
        email: str,
        password: str = "",
        auto_admin_growth: bool = True,
        force_admin: bool = False,
    ) -> Student:
        is_admin = force_admin or email.strip().lower() in self.settings.admin_emails
        student = self.db.get_or_create_student(
            nickname=nickname,
            email=email,
            password_hash=password,
            is_admin=is_admin,
        )
        self.db.ensure_language_progress(student.id or 0, Language.GREEK)
        self.db.ensure_language_progress(student.id or 0, Language.JAPANESE)
        if student.is_admin and auto_admin_growth:
            self.content_agent.grow_entities_for_admin(count=10)
            self.curator_agent.curate_database()
        return student

    def next_exercise(
        self,
        *,
        student: Student,
        language: Language = Language.MIXED,
        preferred_type: ExerciseType | None = None,
        mode: ExerciseMode | None = None,
    ) -> Exercise:
        student_id = student.id or 0
        exercise_language = self._resolve_exercise_language(student_id=student_id, requested_language=language)
        summary = self.db.progress_summary(student.id or 0)
        if not summary:
            theory = self.tutor_agent.introductory_theory(language=exercise_language)
            entities = self.db.due_entities(student_id=student_id, language=exercise_language, limit=12)
            exercise = self.exercise_factory.create(
                entities,
                language=exercise_language,
                preferred_type=preferred_type,
                mode=mode,
            )
            exercise.theory = theory
            return exercise

        entities = self.db.due_entities(student_id=student_id, language=exercise_language, limit=24)
        return self.exercise_factory.create(
            entities,
            language=exercise_language,
            preferred_type=preferred_type,
            mode=mode,
        )

    def _resolve_exercise_language(self, *, student_id: int, requested_language: Language) -> Language:
        if requested_language != Language.MIXED:
            return requested_language

        available = [
            language
            for language in (Language.GREEK, Language.JAPANESE)
            if self.db.due_entities(student_id=student_id, language=language, limit=1)
        ]
        if not available:
            return Language.GREEK
        return self.exercise_factory.random.choice(available)

    def submit_answer(
        self,
        *,
        student: Student,
        exercise: Exercise,
        answer: str,
        difficulty_rating: int | None = None,
    ) -> EvaluationResult:
        result = self.tutor_agent.evaluate_answer(exercise, answer)
        self.record_answer(
            student=student,
            exercise=exercise,
            answer=answer,
            result=result,
            difficulty_rating=difficulty_rating,
        )
        return result

    def evaluate_answer(self, *, exercise: Exercise, answer: str) -> EvaluationResult:
        return self.tutor_agent.evaluate_answer(exercise, answer)

    def record_answer(
        self,
        *,
        student: Student,
        exercise: Exercise,
        answer: str,
        result: EvaluationResult,
        difficulty_rating: int | None = None,
    ) -> None:
        self.db.record_attempt(
            student_id=student.id or 0,
            entity_ids=exercise.entity_ids,
            language=exercise.language,
            exercise_type=exercise.exercise_type.value,
            answer=answer,
            success=result.is_correct,
            difficulty_rating=difficulty_rating if result.is_correct else None,
            feedback_ru=result.feedback_ru,
        )

    def chat(self, *, student: Student, language: Language, question: str) -> str:
        return self.tutor_agent.explain(question, language=language, student_id=student.id)

    def list_entities(self, *, language: Language | None = None, limit: int | None = None) -> list[Entity]:
        return self.db.list_entities(language=language, limit=limit)

    def save_entity(self, entity: Entity):
        return self.curator_agent.save_checked_entity(entity)

    def snapshot(self) -> dict[str, object]:
        return {
            "settings": {
                "database_path": str(self.settings.database_path),
                "learning_documents_path": str(self.settings.learning_documents_path),
                "openai_model": self.settings.openai_model,
                "openai_enabled": self.client.available,
            },
            "entity_count": self.db.entity_count(),
            "sample_entities": [to_jsonable(entity) for entity in self.db.list_entities(limit=5)],
        }
