from __future__ import annotations

import tempfile
import unittest
from pathlib import Path

from language_helper.app import LanguageHelperService
from language_helper.config import Settings
from language_helper.exercise_types import answer_matches, target_answers
from language_helper.models import ExerciseMode, ExerciseType, Language
from language_helper.seed_data import starter_entities


class LanguageHelperTests(unittest.TestCase):
    def make_service(self) -> LanguageHelperService:
        self.tempdir = tempfile.TemporaryDirectory()
        root = Path(self.tempdir.name)
        settings = Settings(
            database_path=root / "app.sqlite3",
            learning_documents_path=root / "learning_documents",
            openai_api_key=None,
            openai_model="gpt-5.5",
            admin_emails=frozenset({"admin@example.com"}),
            enable_openai=False,
        )
        service = LanguageHelperService(settings)
        self.addCleanup(service.close)
        self.addCleanup(self.tempdir.cleanup)
        return service

    def test_bootstrap_creates_initial_entities_with_theory(self) -> None:
        service = self.make_service()
        result = service.bootstrap()

        self.assertGreater(result["added"], 0)
        self.assertGreater(service.db.entity_count(), 0)
        theories = service.db.theory_entities(language=Language.MIXED)
        self.assertGreaterEqual(len(theories), 2)

    def test_japanese_variants_are_accepted(self) -> None:
        friend = next(entity for entity in starter_entities(100) if entity.value == "友達")

        self.assertIn("友だち", target_answers(friend))
        self.assertTrue(answer_matches("友だち", target_answers(friend), Language.JAPANESE))
        self.assertTrue(answer_matches("ともだち", target_answers(friend), Language.JAPANESE))

    def test_greek_accent_is_required_for_target_answer(self) -> None:
        self.assertTrue(answer_matches("φίλος", ["φίλος"], Language.GREEK))
        self.assertFalse(answer_matches("φιλος", ["φίλος"], Language.GREEK))

    def test_student_can_get_and_answer_card(self) -> None:
        service = self.make_service()
        service.bootstrap()
        student = service.login_or_register(
            nickname="Test",
            email="test@example.com",
            auto_admin_growth=False,
        )
        exercise = service.next_exercise(
            student=student,
            language=Language.JAPANESE,
            preferred_type=ExerciseType.RU_TO_TARGET,
            mode=ExerciseMode.BLANK,
        )

        result = service.submit_answer(
            student=student,
            exercise=exercise,
            answer=exercise.expected_answers[0],
            difficulty_rating=2,
        )

        self.assertTrue(result.is_correct)
        self.assertTrue(service.db.progress_summary(student.id or 0))

    def test_mixed_mode_picks_one_language_per_card(self) -> None:
        service = self.make_service()
        service.bootstrap()
        student = service.login_or_register(
            nickname="Test",
            email="test@example.com",
            auto_admin_growth=False,
        )

        for _ in range(20):
            exercise = service.next_exercise(
                student=student,
                language=Language.MIXED,
                preferred_type=ExerciseType.MATCHING_PAIRS,
                mode=ExerciseMode.BLANK,
            )
            entity_languages = {
                service.db.get_entity(entity_id).language
                for entity_id in exercise.entity_ids
                if service.db.get_entity(entity_id) is not None
            }

            self.assertIn(exercise.language, {Language.GREEK, Language.JAPANESE})
            self.assertNotEqual(exercise.language, Language.MIXED)
            self.assertLessEqual(len(entity_languages), 1)
            if entity_languages:
                self.assertEqual(entity_languages, {exercise.language})

    def test_admin_growth_is_best_effort(self) -> None:
        service = self.make_service()
        service.bootstrap()
        before = service.db.entity_count()

        added = service.content_agent.grow_entities_for_admin(count=10)

        self.assertGreaterEqual(added, 0)
        self.assertLessEqual(added, 10)
        self.assertEqual(service.db.entity_count(), before + added)


if __name__ == "__main__":
    unittest.main()
