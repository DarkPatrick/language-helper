from __future__ import annotations

import random
import re
import unicodedata
from collections.abc import Sequence

from language_helper.models import Entity, EntityType, Exercise, ExerciseMode, ExerciseType, Language


RUSSIAN = "russian"


def normalize_answer(answer: str, language: Language | str) -> str:
    normalized = unicodedata.normalize("NFKC", answer.strip())
    normalized = re.sub(r"\s+", " ", normalized)
    if language == Language.JAPANESE:
        return normalized.replace(" ", "")
    if language == Language.GREEK:
        return normalized.casefold()
    return normalized.casefold().replace("ё", "е")


def target_answers(entity: Entity) -> list[str]:
    answers = [entity.value]
    answers.extend(str(value) for value in entity.metadata.get("target_variants", []))
    return list(dict.fromkeys(answer for answer in answers if answer))


def answer_matches(answer: str, expected_answers: Sequence[str], language: Language | str) -> bool:
    normalized = normalize_answer(answer, language)
    return any(normalized == normalize_answer(expected, language) for expected in expected_answers)


class ExerciseFactory:
    def __init__(self, random_source: random.Random | None = None):
        self.random = random_source or random.Random()

    def create(
        self,
        entities: Sequence[Entity],
        *,
        language: Language,
        preferred_type: ExerciseType | None = None,
        mode: ExerciseMode | None = None,
    ) -> Exercise:
        if not entities:
            return self.theory_card(language)

        entities = self._one_language_entities(entities, language)
        language = entities[0].language
        selected_mode = mode or self.random.choice([ExerciseMode.HINTED, ExerciseMode.BLANK])
        exercise_type = preferred_type or self._choose_type(entities)
        if exercise_type == ExerciseType.RU_TO_TARGET:
            return self.ru_to_target(entities, selected_mode)
        if exercise_type == ExerciseType.TARGET_TO_RU:
            return self.target_to_ru(entities, selected_mode)
        if exercise_type == ExerciseType.MISSING_WORD_CHOICE:
            return self.missing_word_choice(entities, selected_mode)
        if exercise_type == ExerciseType.MATCHING_PAIRS:
            return self.matching_pairs(entities, selected_mode)
        if exercise_type == ExerciseType.GRAMMAR_FORM:
            return self.grammar_form(entities, selected_mode)
        if exercise_type == ExerciseType.PLACE_PARTICLES_CHOICES:
            return self.place_particles_choices(entities, selected_mode)
        if exercise_type == ExerciseType.FILL_PARTICLES:
            return self.fill_particles(entities, selected_mode)
        return self.ru_phrase_to_target(entities, selected_mode)

    def theory_card(self, language: Language, theory: str | None = None) -> Exercise:
        return Exercise(
            exercise_type=ExerciseType.TARGET_TO_RU,
            mode=ExerciseMode.BLANK,
            language=language,
            prompt=theory or "Сначала короткая теория, затем упражнение.",
            expected_answers=[],
            entity_ids=[],
            answer_language=RUSSIAN,
            theory=theory or "",
        )

    def ru_to_target(self, entities: Sequence[Entity], mode: ExerciseMode) -> Exercise:
        entity = self._pick_translatable(entities)
        translation = self.random.choice(entity.translations_ru)
        expected = target_answers(entity)
        return Exercise(
            id=f"{ExerciseType.RU_TO_TARGET.value}:{entity.id}",
            exercise_type=ExerciseType.RU_TO_TARGET,
            mode=mode,
            language=entity.language,
            prompt=f"Напиши на {entity.language.title_ru}: {translation}",
            expected_answers=expected,
            entity_ids=[entity.id] if entity.id else [],
            answer_language=entity.language,
            hint_length=len(expected[0]) if mode == ExerciseMode.HINTED else None,
            theory=entity.comments_ru,
        )

    def target_to_ru(self, entities: Sequence[Entity], mode: ExerciseMode) -> Exercise:
        entity = self._pick_translatable(entities)
        return Exercise(
            id=f"{ExerciseType.TARGET_TO_RU.value}:{entity.id}",
            exercise_type=ExerciseType.TARGET_TO_RU,
            mode=mode,
            language=entity.language,
            prompt=f"Переведи на русский: {entity.value}",
            expected_answers=entity.translations_ru,
            entity_ids=[entity.id] if entity.id else [],
            answer_language=RUSSIAN,
            hint_length=len(entity.translations_ru[0]) if mode == ExerciseMode.HINTED else None,
            theory=entity.comments_ru,
        )

    def missing_word_choice(self, entities: Sequence[Entity], mode: ExerciseMode) -> Exercise:
        entity = self._pick_translatable(entities)
        distractors = [item.value for item in entities if item.id != entity.id and item.language == entity.language]
        options = self._options(entity.value, distractors, size=6)
        translation = self.random.choice(entity.translations_ru)
        return Exercise(
            id=f"{ExerciseType.MISSING_WORD_CHOICE.value}:{entity.id}",
            exercise_type=ExerciseType.MISSING_WORD_CHOICE,
            mode=mode,
            language=entity.language,
            prompt=f"Выбери пропущенное слово: {translation} = ___",
            expected_answers=target_answers(entity),
            entity_ids=[entity.id] if entity.id else [],
            answer_language=entity.language,
            options=options,
            hint_length=len(entity.value) if mode == ExerciseMode.HINTED else None,
            theory=entity.comments_ru,
        )

    def matching_pairs(self, entities: Sequence[Entity], mode: ExerciseMode) -> Exercise:
        sample = list(entities[:])
        self.random.shuffle(sample)
        sample = [entity for entity in sample if entity.translations_ru][:6]
        if len(sample) < 2:
            return self.target_to_ru(entities, mode)
        pairs = [(entity.value, entity.translations_ru[0]) for entity in sample]
        expected = [f"{left}={right}" for left, right in pairs]
        return Exercise(
            id=f"{ExerciseType.MATCHING_PAIRS.value}:{'-'.join(str(entity.id) for entity in sample if entity.id)}",
            exercise_type=ExerciseType.MATCHING_PAIRS,
            mode=mode,
            language=sample[0].language,
            prompt="Сопоставь пары в формате слово=перевод, по одной паре в строке.",
            expected_answers=expected,
            entity_ids=[entity.id for entity in sample if entity.id],
            answer_language=RUSSIAN,
            pairs=pairs,
            theory="",
        )

    def grammar_form(self, entities: Sequence[Entity], mode: ExerciseMode) -> Exercise:
        with_forms = [entity for entity in entities if entity.metadata.get("forms")]
        entity = self.random.choice(with_forms) if with_forms else self._pick_translatable(entities)
        forms = entity.metadata.get("forms") or {}
        if forms:
            label, answer = self.random.choice(list(forms.items()))
            prompt = f"Поставь {entity.value} в форму: {label}"
            expected = [str(answer)]
        else:
            prompt = f"Напиши базовую форму для: {entity.translations_ru[0]}"
            expected = target_answers(entity)
        return Exercise(
            id=f"{ExerciseType.GRAMMAR_FORM.value}:{entity.id}",
            exercise_type=ExerciseType.GRAMMAR_FORM,
            mode=mode,
            language=entity.language,
            prompt=prompt,
            expected_answers=expected,
            entity_ids=[entity.id] if entity.id else [],
            answer_language=entity.language,
            hint_length=len(expected[0]) if mode == ExerciseMode.HINTED else None,
            theory=entity.comments_ru,
        )

    def place_particles_choices(self, entities: Sequence[Entity], mode: ExerciseMode) -> Exercise:
        particles = [
            entity
            for entity in entities
            if entity.entity_type in {EntityType.PARTICLE, EntityType.ARTICLE, EntityType.PREPOSITION}
        ]
        if not particles:
            return self.missing_word_choice(entities, mode)
        sample = particles[:6]
        options = [entity.value for entity in sample]
        expected = options[:]
        return Exercise(
            id=f"{ExerciseType.PLACE_PARTICLES_CHOICES.value}:{'-'.join(str(entity.id) for entity in sample if entity.id)}",
            exercise_type=ExerciseType.PLACE_PARTICLES_CHOICES,
            mode=mode,
            language=sample[0].language,
            prompt="Расставь варианты по порядку пустых мест: " + " / ".join("___" for _ in sample),
            expected_answers=expected,
            entity_ids=[entity.id for entity in sample if entity.id],
            answer_language=sample[0].language,
            options=options,
            theory="",
        )

    def fill_particles(self, entities: Sequence[Entity], mode: ExerciseMode) -> Exercise:
        particles = [
            entity
            for entity in entities
            if entity.entity_type in {EntityType.PARTICLE, EntityType.ARTICLE, EntityType.PREPOSITION}
        ]
        if not particles:
            return self.grammar_form(entities, mode)
        sample = particles[:6]
        return Exercise(
            id=f"{ExerciseType.FILL_PARTICLES.value}:{'-'.join(str(entity.id) for entity in sample if entity.id)}",
            exercise_type=ExerciseType.FILL_PARTICLES,
            mode=mode,
            language=sample[0].language,
            prompt="Заполни пустые места по порядку, через запятую: " + " / ".join("___" for _ in sample),
            expected_answers=[entity.value for entity in sample],
            entity_ids=[entity.id for entity in sample if entity.id],
            answer_language=sample[0].language,
            hint_length=sum(len(entity.value) for entity in sample) if mode == ExerciseMode.HINTED else None,
            theory="",
        )

    def ru_phrase_to_target(self, entities: Sequence[Entity], mode: ExerciseMode) -> Exercise:
        phrases = [
            entity
            for entity in entities
            if entity.entity_type in {EntityType.PHRASE, EntityType.SENTENCE} and entity.translations_ru
        ]
        entity = self.random.choice(phrases) if phrases else self._pick_translatable(entities)
        return Exercise(
            id=f"{ExerciseType.RU_PHRASE_TO_TARGET.value}:{entity.id}",
            exercise_type=ExerciseType.RU_PHRASE_TO_TARGET,
            mode=mode,
            language=entity.language,
            prompt=f"Напиши фразу на {entity.language.title_ru}: {entity.translations_ru[0]}",
            expected_answers=target_answers(entity),
            entity_ids=[entity.id] if entity.id else [],
            answer_language=entity.language,
            hint_length=len(entity.value) if mode == ExerciseMode.HINTED else None,
            theory=entity.comments_ru,
        )

    def _choose_type(self, entities: Sequence[Entity]) -> ExerciseType:
        available = [
            ExerciseType.RU_TO_TARGET,
            ExerciseType.TARGET_TO_RU,
            ExerciseType.MISSING_WORD_CHOICE,
            ExerciseType.MATCHING_PAIRS,
            ExerciseType.GRAMMAR_FORM,
            ExerciseType.RU_PHRASE_TO_TARGET,
        ]
        if any(entity.entity_type in {EntityType.PARTICLE, EntityType.ARTICLE, EntityType.PREPOSITION} for entity in entities):
            available.extend([ExerciseType.PLACE_PARTICLES_CHOICES, ExerciseType.FILL_PARTICLES])
        return self.random.choice(available)

    def _pick_translatable(self, entities: Sequence[Entity]) -> Entity:
        candidates = [entity for entity in entities if entity.translations_ru]
        return self.random.choice(candidates or list(entities))

    def _options(self, answer: str, distractors: Sequence[str], *, size: int) -> list[str]:
        picked = [answer]
        shuffled = list(dict.fromkeys(distractors))
        self.random.shuffle(shuffled)
        for distractor in shuffled:
            if distractor != answer and len(picked) < size:
                picked.append(distractor)
        self.random.shuffle(picked)
        return picked

    def _one_language_entities(self, entities: Sequence[Entity], language: Language) -> list[Entity]:
        if language != Language.MIXED:
            filtered = [entity for entity in entities if entity.language == language]
            return filtered or list(entities)

        languages = list(dict.fromkeys(entity.language for entity in entities))
        selected_language = self.random.choice(languages)
        return [entity for entity in entities if entity.language == selected_language]
