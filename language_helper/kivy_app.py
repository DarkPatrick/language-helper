from __future__ import annotations

import os
from functools import partial
from pathlib import Path

from language_helper.app import LanguageHelperService
from language_helper.models import Exercise, Language


def run() -> None:
    from kivy.app import App
    from kivy.metrics import dp
    from kivy.uix.boxlayout import BoxLayout
    from kivy.uix.button import Button
    from kivy.uix.gridlayout import GridLayout
    from kivy.uix.label import Label
    from kivy.uix.scrollview import ScrollView
    from kivy.uix.spinner import Spinner
    from kivy.uix.textinput import TextInput

    class LanguageHelperRoot(BoxLayout):
        def __init__(self, **kwargs):
            super().__init__(orientation="vertical", padding=dp(12), spacing=dp(8), **kwargs)
            app_data_dir = Path(App.get_running_app().user_data_dir)
            os.environ.setdefault("LANG_HELPER_DB_PATH", str(app_data_dir / "language_helper.sqlite3"))
            os.environ.setdefault("LANG_HELPER_DOCUMENTS_PATH", str(app_data_dir / "learning_documents"))
            self.service = LanguageHelperService()
            self.service.bootstrap()
            self.student = None
            self.language = Language.MIXED
            self.exercise: Exercise | None = None
            self.last_answer = ""
            self.last_result = None

            self.topbar = BoxLayout(size_hint_y=None, height=dp(44), spacing=dp(8))
            self.language_spinner = Spinner(
                text=Language.MIXED.title_ru,
                values=[Language.MIXED.title_ru, Language.GREEK.title_ru, Language.JAPANESE.title_ru],
                size_hint_x=0.45,
            )
            self.language_spinner.bind(text=self.on_language)
            self.profile_button = Button(text="Профиль", size_hint_x=0.35)
            self.admin_button = Button(text="Admin", size_hint_x=0.2)
            self.admin_button.bind(on_release=self.show_admin)
            self.topbar.add_widget(self.language_spinner)
            self.topbar.add_widget(self.profile_button)
            self.topbar.add_widget(self.admin_button)
            self.add_widget(self.topbar)

            self.login_box = BoxLayout(size_hint_y=None, height=dp(48), spacing=dp(8))
            self.email_input = TextInput(text="student@example.com", multiline=False, hint_text="email")
            self.nickname_input = TextInput(text="student", multiline=False, hint_text="nickname")
            self.login_button = Button(text="Войти", size_hint_x=0.25)
            self.login_button.bind(on_release=self.login)
            self.login_box.add_widget(self.email_input)
            self.login_box.add_widget(self.nickname_input)
            self.login_box.add_widget(self.login_button)
            self.add_widget(self.login_box)

            self.card = BoxLayout(orientation="vertical", padding=dp(14), spacing=dp(10))
            self.prompt = Label(text="Войдите, чтобы начать.", halign="left", valign="top", font_size="22sp")
            self.prompt.bind(size=lambda instance, _: setattr(instance, "text_size", instance.size))
            self.options = GridLayout(cols=2, spacing=dp(8), size_hint_y=None)
            self.options.bind(minimum_height=self.options.setter("height"))
            self.answer = TextInput(multiline=False, hint_text="ответ")
            self.card.add_widget(self.prompt)
            self.card.add_widget(self.options)
            self.card.add_widget(self.answer)
            self.add_widget(self.card)

            self.actions = BoxLayout(size_hint_y=None, height=dp(44), spacing=dp(8))
            self.unknown_button = Button(text="Не знаю")
            self.unknown_button.bind(on_release=self.reveal)
            self.submit_button = Button(text="Ответить")
            self.submit_button.bind(on_release=self.submit)
            self.next_button = Button(text="Дальше")
            self.next_button.bind(on_release=self.next_card)
            self.actions.add_widget(self.unknown_button)
            self.actions.add_widget(self.submit_button)
            self.actions.add_widget(self.next_button)
            self.add_widget(self.actions)

            self.rating = BoxLayout(size_hint_y=None, height=dp(44), spacing=dp(6))
            for score in range(1, 6):
                button = Button(text=str(score))
                button.bind(on_release=partial(self.rate, score))
                self.rating.add_widget(button)
            self.add_widget(self.rating)

            self.chat_toggle = Button(text="Чат", size_hint_y=None, height=dp(36))
            self.chat_toggle.bind(on_release=self.toggle_chat)
            self.add_widget(self.chat_toggle)
            self.chat_box = BoxLayout(orientation="vertical", spacing=dp(6), size_hint_y=None, height=0)
            self.chat_history = Label(text="", halign="left", valign="top")
            self.chat_history.bind(size=lambda instance, _: setattr(instance, "text_size", instance.size))
            self.chat_input = TextInput(multiline=False, hint_text="вопрос наставнику")
            self.chat_send = Button(text="Спросить", size_hint_y=None, height=dp(40))
            self.chat_send.bind(on_release=self.ask)
            scroll = ScrollView()
            scroll.add_widget(self.chat_history)
            self.chat_box.add_widget(scroll)
            self.chat_box.add_widget(self.chat_input)
            self.chat_box.add_widget(self.chat_send)
            self.add_widget(self.chat_box)

        def login(self, *_):
            self.student = self.service.login_or_register(
                nickname=self.nickname_input.text,
                email=self.email_input.text,
                auto_admin_growth=False,
            )
            self.profile_button.text = self.student.nickname
            self.next_card()

        def on_language(self, _, text):
            mapping = {
                Language.MIXED.title_ru: Language.MIXED,
                Language.GREEK.title_ru: Language.GREEK,
                Language.JAPANESE.title_ru: Language.JAPANESE,
            }
            self.language = mapping[text]
            if self.student:
                self.next_card()

        def next_card(self, *_):
            if not self.student:
                return
            self.exercise = self.service.next_exercise(student=self.student, language=self.language)
            self.answer.text = ""
            self.render_exercise()

        def render_exercise(self):
            if not self.exercise:
                return
            text = f"{self.exercise.exercise_type.title_ru}\n\n{self.exercise.prompt}"
            if self.exercise.theory:
                text = f"{self.exercise.theory}\n\n{text}"
            if self.exercise.hint_length:
                text += f"\n\nПодсказка: {self.exercise.hint_length} символов"
            self.prompt.text = text
            self.options.clear_widgets()
            for option in self.exercise.options:
                button = Button(text=option, size_hint_y=None, height=dp(44))
                button.bind(on_release=lambda instance: setattr(self.answer, "text", instance.text))
                self.options.add_widget(button)

        def submit(self, *_):
            if not self.student or not self.exercise:
                return
            result = self.service.evaluate_answer(exercise=self.exercise, answer=self.answer.text)
            self.last_answer = self.answer.text
            self.last_result = result
            self.prompt.text = f"{self.prompt.text}\n\n{result.feedback_ru}"
            if not result.is_correct:
                self.service.record_answer(
                    student=self.student,
                    exercise=self.exercise,
                    answer=self.answer.text,
                    result=result,
                )

        def reveal(self, *_):
            if not self.exercise:
                return
            self.prompt.text = f"{self.prompt.text}\n\nОтвет: {', '.join(self.exercise.expected_answers)}"
            if self.student:
                self.service.submit_answer(student=self.student, exercise=self.exercise, answer="")

        def rate(self, score, *_):
            if not self.student or not self.exercise:
                return
            result = self.last_result or self.service.evaluate_answer(exercise=self.exercise, answer=self.last_answer)
            self.service.record_answer(
                student=self.student,
                exercise=self.exercise,
                answer=self.last_answer,
                result=result,
                difficulty_rating=score,
            )
            self.last_result = None
            self.last_answer = ""
            self.next_card()

        def toggle_chat(self, *_):
            self.chat_box.height = dp(180) if self.chat_box.height == 0 else 0

        def ask(self, *_):
            if not self.student:
                return
            question = self.chat_input.text.strip()
            if not question:
                return
            answer = self.service.chat(student=self.student, language=self.language, question=question)
            self.chat_history.text = f"{self.chat_history.text}\n\nQ: {question}\nA: {answer}".strip()
            self.chat_input.text = ""

        def show_admin(self, *_):
            if not self.student or not self.student.is_admin:
                self.prompt.text = "Админский режим доступен только администратору."
                return
            added = self.service.content_agent.grow_entities_for_admin(count=10)
            curation = self.service.curator_agent.curate_database()
            entities = self.service.list_entities(limit=20)
            preview = "\n".join(f"#{entity.id} {entity.value} -> {', '.join(entity.translations_ru)}" for entity in entities)
            self.prompt.text = f"Добавлено: {added}\n{curation}\n\n{preview}"

    class LanguageHelperApp(App):
        title = "Language Helper"

        def build(self):
            return LanguageHelperRoot()

    LanguageHelperApp().run()
