from __future__ import annotations

import json
from typing import Any

from language_helper.db import Database
from language_helper.documents import DocumentRepository
from language_helper.exercise_types import RUSSIAN, answer_matches, target_answers
from language_helper.models import Entity, EntityType, EvaluationResult, Exercise, Language, Level, ValidationResult
from language_helper.openai_client import OpenAIClient, OpenAIClientError
from language_helper.serialization import to_jsonable
from language_helper.seed_data import fallback_new_entities, starter_entities


def _json_block(text: str) -> Any:
    stripped = text.strip()
    if stripped.startswith("```"):
        stripped = stripped.strip("`")
        if stripped.startswith("json"):
            stripped = stripped[4:].strip()
    first = stripped.find("{")
    last = stripped.rfind("}")
    if first >= 0 and last >= first:
        stripped = stripped[first : last + 1]
    return json.loads(stripped)


def _entity_from_payload(payload: dict[str, Any], *, source: str) -> Entity:
    return Entity(
        language=Language(payload["language"]),
        entity_type=EntityType(payload.get("entity_type", EntityType.WORD.value)),
        value=str(payload["value"]).strip(),
        translations_ru=[str(item).strip() for item in payload.get("translations_ru", []) if str(item).strip()],
        links=[int(item) for item in payload.get("links", []) if str(item).isdigit() or isinstance(item, int)],
        level=Level(payload.get("level", Level.A1.value)),
        comments_ru=str(payload.get("comments_ru", "")).strip(),
        metadata=dict(payload.get("metadata", {})),
        source=source,
    )


class ContentAgent:
    name = "content-agent"

    def __init__(self, db: Database, documents: DocumentRepository, client: OpenAIClient):
        self.db = db
        self.documents = documents
        self.client = client

    def ensure_initial_entities(self, *, target_count: int = 100) -> int:
        existing = self.db.entity_count()
        if existing >= target_count:
            return 0

        needed = target_count - existing
        if self.client.available:
            entities = self._ask_model_for_entities(needed=needed, reason="initial_seed")
        else:
            entities = starter_entities(limit=target_count)[existing:target_count]
        saved = self.db.bulk_upsert_entities(entities)
        self.db.log_agent_run(
            agent_name=self.name,
            reason="initial_seed",
            model=self.client.settings.openai_model,
            status="ok",
            input_count=existing,
            output_count=len(saved),
            message_ru=f"Добавлено стартовых сущностей: {len(saved)}.",
        )
        return len(saved)

    def grow_entities_for_admin(self, *, count: int = 10) -> int:
        if self.client.available:
            entities = self._ask_model_for_entities(needed=count, reason="admin_growth")
        else:
            current = self.db.entity_count()
            entities = fallback_new_entities(existing_count=current, count=count)
        saved = self.db.bulk_upsert_entities(entities)
        self.db.log_agent_run(
            agent_name=self.name,
            reason="admin_growth",
            model=self.client.settings.openai_model,
            status="ok",
            input_count=self.db.entity_count(),
            output_count=len(saved),
            message_ru=f"Админский запуск добавил сущностей: {len(saved)}.",
        )
        return len(saved)

    def _ask_model_for_entities(self, *, needed: int, reason: str) -> list[Entity]:
        existing = self.db.list_entities(limit=250)
        context = self.documents.context_block("частотные слова грамматика A1")
        prompt = {
            "reason": reason,
            "needed": needed,
            "existing_entities": [to_jsonable(entity) for entity in existing],
            "documents": context,
            "schema": {
                "language": "greek|japanese",
                "entity_type": "word|symbol|phrase|sentence|grammar|theory|particle|article|preposition|form",
                "value": "строка на изучаемом языке или короткое название теории",
                "translations_ru": ["варианты перевода на русский"],
                "links": ["id связанных сущностей, если уверенно известны"],
                "level": "A1|A2|B1|B2|C1|C2",
                "comments_ru": "короткое объяснение на русском",
                "metadata": "target_variants/forms/theory/examples если применимо",
            },
        }
        instructions = (
            "Ты наполняешь базу языкового приложения. Верни только JSON: "
            '{"entities":[...]} без markdown. Начинай с самых простых и частотных единиц, '
            "не дублируй existing_entities, учитывай пользовательские документы."
        )
        try:
            response = self.client.response(
                instructions=instructions,
                user_input=json.dumps(prompt, ensure_ascii=False),
                reasoning_effort="high",
            )
            payload = _json_block(response.text)
            entities = [_entity_from_payload(item, source="openai") for item in payload.get("entities", [])]
        except (OpenAIClientError, json.JSONDecodeError, KeyError, ValueError) as error:
            self.db.log_agent_run(
                agent_name=self.name,
                reason=reason,
                model=self.client.settings.openai_model,
                status="fallback",
                message_ru=f"OpenAI не вернул пригодный список, использован локальный seed: {error}",
            )
            current = self.db.entity_count()
            entities = fallback_new_entities(existing_count=current, count=needed)
        return entities[:needed]


class CuratorAgent:
    name = "curator-agent"

    def __init__(self, db: Database, client: OpenAIClient):
        self.db = db
        self.client = client

    def curate_database(self) -> str:
        duplicates = self.db.remove_local_duplicates()
        fixed_links = self._drop_missing_links()
        message = f"Удалено дублей: {duplicates}. Исправлено битых связей: {fixed_links}."
        self.db.log_agent_run(
            agent_name=self.name,
            reason="curate_database",
            model=self.client.settings.openai_model,
            status="ok",
            input_count=self.db.entity_count(),
            output_count=duplicates + fixed_links,
            message_ru=message,
        )
        return message

    def validate_entity(self, entity: Entity) -> ValidationResult:
        duplicate = self.db.find_duplicate(entity)
        if duplicate:
            return ValidationResult(
                ok=False,
                message_ru=f"Похоже на дубль сущности #{duplicate.id}: {duplicate.value}.",
                duplicate_entity_id=duplicate.id,
            )

        if not entity.value.strip():
            return ValidationResult(ok=False, message_ru="Сущность пустая, ее нельзя сохранить.")
        if entity.entity_type != EntityType.THEORY and not entity.translations_ru:
            return ValidationResult(ok=False, message_ru="Для учебной сущности нужен хотя бы один русский перевод.")

        if self.client.available:
            model_result = self._ask_model_to_validate(entity)
            if model_result is not None:
                return model_result

        return ValidationResult(ok=True, message_ru="Проверка пройдена.")

    def save_checked_entity(self, entity: Entity) -> ValidationResult:
        result = self.validate_entity(entity)
        if result.ok:
            self.db.upsert_entity(result.suggestion or entity)
        return result

    def _drop_missing_links(self) -> int:
        all_ids = {entity.id for entity in self.db.list_entities() if entity.id is not None}
        fixed = 0
        for entity in self.db.list_entities():
            valid_links = [link for link in entity.links if link in all_ids and link != entity.id]
            if valid_links != entity.links:
                entity.links = valid_links
                self.db.upsert_entity(entity)
                fixed += 1
        return fixed

    def _ask_model_to_validate(self, entity: Entity) -> ValidationResult | None:
        instructions = (
            "Ты редактор базы изучения языков. Проверь одну сущность. "
            "Верни только JSON: {\"ok\": bool, \"message_ru\": str, \"suggestion\": object|null}. "
            "Не придирайся к допустимым японским вариантам записи. Для греческого требуй корректные ударения."
        )
        try:
            response = self.client.response(
                instructions=instructions,
                user_input=json.dumps(to_jsonable(entity), ensure_ascii=False),
                reasoning_effort="medium",
            )
            payload = _json_block(response.text)
        except (OpenAIClientError, json.JSONDecodeError, KeyError, ValueError):
            return None

        suggestion = payload.get("suggestion")
        return ValidationResult(
            ok=bool(payload.get("ok")),
            message_ru=str(payload.get("message_ru", "Проверено агентом.")),
            suggestion=_entity_from_payload(suggestion, source="openai_curated") if suggestion else None,
        )


class TutorAgent:
    name = "tutor-agent"

    def __init__(self, db: Database, documents: DocumentRepository, client: OpenAIClient):
        self.db = db
        self.documents = documents
        self.client = client

    def evaluate_answer(self, exercise: Exercise, answer: str) -> EvaluationResult:
        if not answer.strip():
            return EvaluationResult(
                is_correct=False,
                feedback_ru="Ничего страшного. Посмотри правильный ответ и попробуем рядом лежащую идею.",
                theory_ru=exercise.theory,
            )

        if exercise.exercise_type.value == "matching_pairs":
            local_ok = self._matches_pairs(exercise, answer)
        elif len(exercise.expected_answers) > 1 and "," in answer:
            local_ok = self._matches_sequence(answer, exercise.expected_answers, exercise.answer_language)
        else:
            local_ok = answer_matches(answer, exercise.expected_answers, exercise.answer_language)

        if local_ok:
            return EvaluationResult(
                is_correct=True,
                feedback_ru="Верно. Оцени сложность по пятибалльной шкале, чтобы следующие карточки подстроились.",
                accepted_answer=answer,
                needs_difficulty_rating=True,
                theory_ru=exercise.theory,
            )

        if self.client.available:
            model_result = self._ask_model_to_evaluate(exercise, answer)
            if model_result is not None:
                return model_result

        expected = ", ".join(exercise.expected_answers)
        return EvaluationResult(
            is_correct=False,
            feedback_ru=f"Пока не засчитываю. Подходящие ответы: {expected}.",
            theory_ru=exercise.theory,
        )

    def explain(self, question: str, *, language: Language, student_id: int | None = None) -> str:
        docs = self.documents.context_block(question)
        progress = self.db.progress_summary(student_id) if student_id else {}
        if self.client.available:
            instructions = (
                "Ты теплый и точный языковой наставник. Отвечай по-русски, короткими порциями, "
                "с примерами. Если уместно, добавь идею картинки/мема в квадратных скобках, но не обещай реальную генерацию."
            )
            user_input = json.dumps(
                {
                    "language": language.value,
                    "question": question,
                    "student_progress": progress,
                    "documents": docs,
                },
                ensure_ascii=False,
            )
            try:
                response = self.client.response(
                    instructions=instructions,
                    user_input=user_input,
                    reasoning_effort="medium",
                )
                if response.text.strip():
                    return response.text.strip()
            except OpenAIClientError:
                pass

        language_name = language.title_ru if isinstance(language, Language) else str(language)
        return (
            f"Коротко по теме для режима {language_name}: {question}. "
            "Я пока отвечаю локально, но уже учитываю базу и загруженные учебные документы. "
            f"Контекст документов: {docs[:500]}"
        )

    def introductory_theory(self, *, language: Language) -> str:
        theories = self.db.theory_entities(language=language, limit=1)
        if theories:
            return theories[0].metadata.get("theory") or theories[0].comments_ru
        if language == Language.GREEK:
            return "В греческом сразу следим за ударениями: они часть правильного написания."
        if language == Language.JAPANESE:
            return "В японском часто есть несколько нормальных записей одного слова: кандзи, кана или смесь."
        return "Начнем мягко: немного теории, затем короткая карточка."

    def _ask_model_to_evaluate(self, exercise: Exercise, answer: str) -> EvaluationResult | None:
        instructions = (
            "Ты проверяешь ответ ученика. Верни только JSON: "
            '{"is_correct": bool, "feedback_ru": str, "accepted_answer": str|null, "theory_ru": str}. '
            "Для греческого перевод на греческий засчитывай только с корректными ударениями. "
            "Для японского засчитывай нормальные варианты записи, например 友だち и 友達."
        )
        payload = {
            "exercise": to_jsonable(exercise),
            "answer": answer,
            "documents": self.documents.context_block(exercise.prompt),
        }
        try:
            response = self.client.response(
                instructions=instructions,
                user_input=json.dumps(payload, ensure_ascii=False),
                reasoning_effort="medium",
            )
            result = _json_block(response.text)
        except (OpenAIClientError, json.JSONDecodeError, KeyError, ValueError):
            return None

        return EvaluationResult(
            is_correct=bool(result.get("is_correct")),
            feedback_ru=str(result.get("feedback_ru", "")) or "Проверено наставником.",
            accepted_answer=result.get("accepted_answer"),
            needs_difficulty_rating=bool(result.get("is_correct")),
            theory_ru=str(result.get("theory_ru", "")) or exercise.theory,
        )

    def _matches_sequence(self, answer: str, expected: list[str], language: Language | str) -> bool:
        parts = [part.strip() for part in answer.split(",") if part.strip()]
        if len(parts) != len(expected):
            return False
        return all(answer_matches(part, [expected_item], language) for part, expected_item in zip(parts, expected))

    def _matches_pairs(self, exercise: Exercise, answer: str) -> bool:
        expected = {left.strip(): right.strip() for left, right in exercise.pairs}
        seen: dict[str, str] = {}
        for line in answer.splitlines():
            if "=" not in line:
                continue
            left, right = line.split("=", 1)
            seen[left.strip()] = right.strip()
        if set(seen) != set(expected):
            return False
        return all(answer_matches(seen[left], [right], RUSSIAN) for left, right in expected.items())
