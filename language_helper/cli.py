from __future__ import annotations

import argparse
import json
import os
from pathlib import Path

from language_helper.app import LanguageHelperService
from language_helper.config import Settings
from language_helper.exercise_types import RUSSIAN
from language_helper.models import Exercise, ExerciseMode, ExerciseType, Language
from language_helper.serialization import to_jsonable


def main(argv: list[str] | None = None) -> None:
    parser = argparse.ArgumentParser(description="Language Helper MVP")
    parser.add_argument("--email", default="student@example.com", help="Email used as login.")
    parser.add_argument("--nickname", default="student", help="Student nickname.")
    parser.add_argument("--language", choices=[item.value for item in Language], default=Language.MIXED.value)
    parser.add_argument("--admin", action="store_true", help="Run as admin and grow/curate entities.")
    parser.add_argument("--offline", action="store_true", help="Disable OpenAI calls for this run.")
    parser.add_argument("--snapshot", action="store_true", help="Print database snapshot and exit.")
    parser.add_argument("--list-entities", action="store_true", help="Print first entities and exit.")
    parser.add_argument("--exercise-type", choices=[item.value for item in ExerciseType])
    parser.add_argument("--mode", choices=[item.value for item in ExerciseMode])
    args = parser.parse_args(argv)

    if args.offline:
        os.environ["LANG_HELPER_DISABLE_OPENAI"] = "1"

    service = LanguageHelperService(Settings.from_env())
    try:
        bootstrap = service.bootstrap()
        if args.snapshot:
            print(json.dumps(service.snapshot(), ensure_ascii=False, indent=2))
            return
        if args.list_entities:
            for entity in service.list_entities(language=Language(args.language), limit=40):
                print(f"#{entity.id} {entity.language.value}/{entity.entity_type.value}: {entity.value} -> {entity.translations_ru}")
            return

        student = service.login_or_register(
            nickname=args.nickname,
            email=args.email,
            force_admin=args.admin,
            auto_admin_growth=args.admin,
        )
        print(f"База готова. Добавлено при bootstrap: {bootstrap['added']}. {bootstrap['curation']}")
        print(f"Ученик: {student.nickname} <{student.email}>. Админ: {'да' if student.is_admin else 'нет'}")
        run_card_loop(
            service=service,
            student=student,
            language=Language(args.language),
            preferred_type=ExerciseType(args.exercise_type) if args.exercise_type else None,
            mode=ExerciseMode(args.mode) if args.mode else None,
        )
    finally:
        service.close()


def run_card_loop(
    *,
    service: LanguageHelperService,
    student,
    language: Language,
    preferred_type: ExerciseType | None,
    mode: ExerciseMode | None,
) -> None:
    print("Команды: /skip, /chat вопрос, /quit")
    while True:
        exercise = service.next_exercise(
            student=student,
            language=language,
            preferred_type=preferred_type,
            mode=mode,
        )
        print_card(exercise)
        answer = input("Ответ: ").strip()
        if answer == "/quit":
            return
        if answer.startswith("/chat "):
            print(service.chat(student=student, language=language, question=answer.removeprefix("/chat ").strip()))
            continue
        if answer == "/skip" or not answer:
            reveal(exercise)
            service.submit_answer(student=student, exercise=exercise, answer="")
            continue

        result = service.evaluate_answer(exercise=exercise, answer=answer)
        print(result.feedback_ru)
        if result.theory_ru:
            print(f"Теория: {result.theory_ru}")
        if result.is_correct:
            rating = input("Сложность 1-5: ").strip()
            try:
                difficulty = max(1, min(5, int(rating)))
            except ValueError:
                difficulty = 3
            service.record_answer(
                student=student,
                exercise=exercise,
                answer=answer,
                result=result,
                difficulty_rating=difficulty,
            )
        else:
            service.record_answer(student=student, exercise=exercise, answer=answer, result=result)
            reveal(exercise)


def print_card(exercise: Exercise) -> None:
    print("\n" + "=" * 72)
    print(f"{exercise.language.title_ru} | {exercise.exercise_type.title_ru} | {exercise.mode.value}")
    if exercise.theory:
        print(f"Теория: {exercise.theory}")
    print(exercise.prompt)
    if exercise.hint_length:
        print(f"Подсказка: {exercise.hint_length} символов.")
    if exercise.options:
        print("Варианты: " + ", ".join(exercise.options))
    if exercise.pairs:
        left = ", ".join(pair[0] for pair in exercise.pairs)
        right = ", ".join(pair[1] for pair in exercise.pairs)
        print(f"Слова: {left}")
        print(f"Переводы: {right}")


def reveal(exercise: Exercise) -> None:
    answers = ", ".join(exercise.expected_answers)
    if exercise.answer_language != RUSSIAN and exercise.answer_language != Language.MIXED:
        print(f"Правильный ответ на {exercise.answer_language.title_ru}: {answers}")
    else:
        print(f"Правильный ответ: {answers}")
    print("JSON карточки:")
    print(json.dumps(to_jsonable(exercise), ensure_ascii=False, indent=2))


if __name__ == "__main__":
    main()
