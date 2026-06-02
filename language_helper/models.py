from __future__ import annotations

from dataclasses import dataclass, field
from enum import StrEnum
from typing import Any


class Language(StrEnum):
    GREEK = "greek"
    JAPANESE = "japanese"
    MIXED = "mixed"

    @property
    def title_ru(self) -> str:
        return {
            Language.GREEK: "греческий",
            Language.JAPANESE: "японский",
            Language.MIXED: "все подряд",
        }[self]


class EntityType(StrEnum):
    WORD = "word"
    SYMBOL = "symbol"
    PHRASE = "phrase"
    SENTENCE = "sentence"
    GRAMMAR = "grammar"
    THEORY = "theory"
    PARTICLE = "particle"
    ARTICLE = "article"
    PREPOSITION = "preposition"
    FORM = "form"


class Level(StrEnum):
    A1 = "A1"
    A2 = "A2"
    B1 = "B1"
    B2 = "B2"
    C1 = "C1"
    C2 = "C2"


class ExerciseType(StrEnum):
    RU_TO_TARGET = "ru_to_target"
    TARGET_TO_RU = "target_to_ru"
    MISSING_WORD_CHOICE = "missing_word_choice"
    MATCHING_PAIRS = "matching_pairs"
    GRAMMAR_FORM = "grammar_form"
    PLACE_PARTICLES_CHOICES = "place_particles_choices"
    FILL_PARTICLES = "fill_particles"
    RU_PHRASE_TO_TARGET = "ru_phrase_to_target"

    @property
    def title_ru(self) -> str:
        return {
            ExerciseType.RU_TO_TARGET: "перевод на изучаемый язык",
            ExerciseType.TARGET_TO_RU: "перевод на русский",
            ExerciseType.MISSING_WORD_CHOICE: "пропущенное слово",
            ExerciseType.MATCHING_PAIRS: "сопоставление",
            ExerciseType.GRAMMAR_FORM: "грамматическая форма",
            ExerciseType.PLACE_PARTICLES_CHOICES: "частицы из списка",
            ExerciseType.FILL_PARTICLES: "частицы без подсказки",
            ExerciseType.RU_PHRASE_TO_TARGET: "перевод фразы",
        }[self]


class ExerciseMode(StrEnum):
    HINTED = "hinted"
    BLANK = "blank"


@dataclass(slots=True)
class Entity:
    language: Language
    entity_type: EntityType
    value: str
    translations_ru: list[str]
    links: list[int] = field(default_factory=list)
    level: Level = Level.A1
    comments_ru: str = ""
    metadata: dict[str, Any] = field(default_factory=dict)
    source: str = "manual"
    id: int | None = None


@dataclass(slots=True)
class Student:
    nickname: str
    email: str
    password_hash: str = ""
    is_admin: bool = False
    id: int | None = None
    registered_at: str | None = None
    last_practiced_at: str | None = None


@dataclass(slots=True)
class Exercise:
    exercise_type: ExerciseType
    mode: ExerciseMode
    language: Language
    prompt: str
    expected_answers: list[str]
    entity_ids: list[int]
    answer_language: Language | str
    options: list[str] = field(default_factory=list)
    pairs: list[tuple[str, str]] = field(default_factory=list)
    hint_length: int | None = None
    theory: str = ""
    payload: dict[str, Any] = field(default_factory=dict)
    id: str | None = None


@dataclass(slots=True)
class EvaluationResult:
    is_correct: bool
    feedback_ru: str
    accepted_answer: str | None = None
    needs_difficulty_rating: bool = False
    theory_ru: str = ""


@dataclass(slots=True)
class ValidationResult:
    ok: bool
    message_ru: str
    suggestion: Entity | None = None
    duplicate_entity_id: int | None = None

