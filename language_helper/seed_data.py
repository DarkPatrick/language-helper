from __future__ import annotations

from language_helper.models import Entity, EntityType, Language, Level


GREEK_WORDS: list[tuple[str, list[str]]] = [
    ("γειά", ["привет"]),
    ("καλημέρα", ["доброе утро", "добрый день"]),
    ("καλησπέρα", ["добрый вечер"]),
    ("καληνύχτα", ["спокойной ночи"]),
    ("ευχαριστώ", ["спасибо"]),
    ("παρακαλώ", ["пожалуйста"]),
    ("συγγνώμη", ["извините", "прости"]),
    ("ναι", ["да"]),
    ("όχι", ["нет"]),
    ("ίσως", ["возможно", "может быть"]),
    ("εγώ", ["я"]),
    ("εσύ", ["ты"]),
    ("αυτός", ["он"]),
    ("αυτή", ["она"]),
    ("εμείς", ["мы"]),
    ("σπίτι", ["дом"]),
    ("σχολείο", ["школа"]),
    ("δουλειά", ["работа"]),
    ("νερό", ["вода"]),
    ("ψωμί", ["хлеб"]),
    ("καφές", ["кофе"]),
    ("τσάι", ["чай"]),
    ("μήλο", ["яблоко"]),
    ("φίλος", ["друг"]),
    ("φίλη", ["подруга"]),
    ("οικογένεια", ["семья"]),
    ("μητέρα", ["мать", "мама"]),
    ("πατέρας", ["отец", "папа"]),
    ("παιδί", ["ребенок"]),
    ("βιβλίο", ["книга"]),
    ("πόλη", ["город"]),
    ("δρόμος", ["дорога", "улица"]),
    ("λεωφορείο", ["автобус"]),
    ("αυτοκίνητο", ["машина", "автомобиль"]),
    ("σήμερα", ["сегодня"]),
    ("αύριο", ["завтра"]),
    ("χθες", ["вчера"]),
    ("τώρα", ["сейчас"]),
    ("λίγο", ["немного"]),
    ("πολύ", ["много", "очень"]),
    ("καλός", ["хороший"]),
    ("κακός", ["плохой"]),
    ("μεγάλος", ["большой"]),
    ("μικρός", ["маленький"]),
    ("μιλάω", ["говорю", "говорить"]),
    ("διαβάζω", ["читаю", "читать"]),
    ("γράφω", ["пишу", "писать"]),
    ("τρώω", ["ем", "есть"]),
    ("πίνω", ["пью", "пить"]),
    ("πηγαίνω", ["иду", "идти", "ехать"]),
]


JAPANESE_WORDS: list[tuple[str, list[str], list[str]]] = [
    ("こんにちは", ["привет", "здравствуйте"], []),
    ("おはよう", ["доброе утро"], []),
    ("こんばんは", ["добрый вечер"], []),
    ("おやすみ", ["спокойной ночи"], []),
    ("ありがとう", ["спасибо"], []),
    ("すみません", ["извините"], []),
    ("はい", ["да"], []),
    ("いいえ", ["нет"], []),
    ("私", ["я"], ["わたし"]),
    ("あなた", ["ты", "вы"], []),
    ("これ", ["это"], []),
    ("それ", ["то", "это"], []),
    ("家", ["дом"], ["いえ", "うち"]),
    ("学校", ["школа"], ["がっこう"]),
    ("仕事", ["работа"], ["しごと"]),
    ("水", ["вода"], ["みず"]),
    ("パン", ["хлеб"], []),
    ("コーヒー", ["кофе"], []),
    ("お茶", ["чай"], ["おちゃ"]),
    ("りんご", ["яблоко"], ["リンゴ"]),
    ("友達", ["друг", "подруга", "приятель"], ["友だち", "ともだち"]),
    ("家族", ["семья"], ["かぞく"]),
    ("母", ["мать", "мама"], ["はは"]),
    ("父", ["отец", "папа"], ["ちち"]),
    ("子ども", ["ребенок"], ["子供", "こども"]),
    ("本", ["книга"], ["ほん"]),
    ("町", ["город"], ["まち"]),
    ("道", ["дорога", "путь"], ["みち"]),
    ("バス", ["автобус"], []),
    ("車", ["машина", "автомобиль"], ["くるま"]),
    ("今日", ["сегодня"], ["きょう"]),
    ("明日", ["завтра"], ["あした"]),
    ("昨日", ["вчера"], ["きのう"]),
    ("今", ["сейчас"], ["いま"]),
    ("少し", ["немного"], ["すこし"]),
    ("たくさん", ["много"], []),
    ("良い", ["хороший"], ["いい", "よい"]),
    ("悪い", ["плохой"], ["わるい"]),
    ("大きい", ["большой"], ["おおきい"]),
    ("小さい", ["маленький"], ["ちいさい"]),
    ("話す", ["говорить"], ["はなす"]),
    ("読む", ["читать"], ["よむ"]),
    ("書く", ["писать"], ["かく"]),
    ("食べる", ["есть", "кушать"], ["たべる"]),
    ("飲む", ["пить"], ["のむ"]),
    ("行く", ["идти", "ехать"], ["いく"]),
    ("先生", ["учитель"], ["せんせい"]),
    ("学生", ["студент", "ученик"], ["がくせい"]),
    ("駅", ["станция"], ["えき"]),
    ("時間", ["время"], ["じかん"]),
]


THEORY: list[tuple[Language, str, str]] = [
    (
        Language.GREEK,
        "Греческие ударения",
        "В греческом ударение пишется знаком над гласной и меняет корректность написания: φίλος и φιλος для учебного ответа не равны.",
    ),
    (
        Language.JAPANESE,
        "Японские варианты записи",
        "В японском одно и то же слово часто допустимо записать кандзи, каной или смешанной записью: 友達, 友だち и ともだち.",
    ),
]


EXTRA_ENTITIES: list[tuple[Language, EntityType, str, list[str], str, dict[str, object]]] = [
    (Language.GREEK, EntityType.PHRASE, "Πώς σε λένε;", ["как тебя зовут"], "Очень частый первый вопрос.", {}),
    (Language.GREEK, EntityType.PHRASE, "Με λένε Άννα.", ["меня зовут Анна"], "Шаблон ответа на знакомство.", {}),
    (Language.GREEK, EntityType.PHRASE, "Είμαι καλά.", ["у меня все хорошо"], "Короткий ответ на вопрос о делах.", {}),
    (Language.GREEK, EntityType.PHRASE, "Δεν ξέρω.", ["я не знаю"], "Полезная фраза для живого диалога.", {}),
    (Language.GREEK, EntityType.PHRASE, "Πού είναι;", ["где находится", "где это"], "Вопрос о месте.", {}),
    (Language.GREEK, EntityType.ARTICLE, "ο", ["определенный артикль мужского рода"], "Один из базовых греческих артиклей.", {}),
    (Language.GREEK, EntityType.ARTICLE, "η", ["определенный артикль женского рода"], "Один из базовых греческих артиклей.", {}),
    (Language.GREEK, EntityType.ARTICLE, "το", ["определенный артикль среднего рода"], "Один из базовых греческих артиклей.", {}),
    (Language.GREEK, EntityType.PREPOSITION, "σε", ["в", "на", "к"], "Частотный предлог с широким значением.", {}),
    (Language.GREEK, EntityType.PREPOSITION, "με", ["с"], "Частотный предлог совместности или инструмента.", {}),
    (
        Language.JAPANESE,
        EntityType.PHRASE,
        "お名前は何ですか。",
        ["как вас зовут"],
        "Вежливый вопрос при знакомстве.",
        {"target_variants": ["おなまえは何ですか。"]},
    ),
    (
        Language.JAPANESE,
        EntityType.PHRASE,
        "私はアンナです。",
        ["я Анна"],
        "Простая фраза с は и です.",
        {"target_variants": ["わたしはアンナです。"]},
    ),
    (
        Language.JAPANESE,
        EntityType.PHRASE,
        "元気です。",
        ["у меня все хорошо"],
        "Короткий ответ о самочувствии.",
        {"target_variants": ["げんきです。"]},
    ),
    (
        Language.JAPANESE,
        EntityType.PHRASE,
        "分かりません。",
        ["я не понимаю", "я не знаю"],
        "Очень полезная учебная фраза.",
        {"target_variants": ["わかりません。"]},
    ),
    (
        Language.JAPANESE,
        EntityType.PHRASE,
        "これは何ですか。",
        ["что это"],
        "Базовый вопрос о предмете.",
        {"target_variants": ["これはなんですか。"]},
    ),
    (Language.JAPANESE, EntityType.PARTICLE, "は", ["тематическая частица"], "Пишется は, часто произносится wa.", {}),
    (Language.JAPANESE, EntityType.PARTICLE, "を", ["частица прямого дополнения"], "Маркирует объект действия.", {}),
    (
        Language.JAPANESE,
        EntityType.PARTICLE,
        "に",
        ["частица направления или времени"],
        "Помогает указать цель движения или момент времени.",
        {},
    ),
    (
        Language.JAPANESE,
        EntityType.PARTICLE,
        "で",
        ["частица места действия или инструмента"],
        "Отвечает на вопрос где или чем.",
        {},
    ),
    (Language.JAPANESE, EntityType.PARTICLE, "の", ["частица принадлежности"], "Соединяет обладателя и объект.", {}),
]


def starter_entities(limit: int = 100) -> list[Entity]:
    entities: list[Entity] = []
    for language, title, text in THEORY:
        entities.append(
            Entity(
                language=language,
                entity_type=EntityType.THEORY,
                value=title,
                translations_ru=[title.lower()],
                comments_ru=text,
                metadata={"theory": text},
                level=Level.A1,
                source="local_seed",
            )
        )
    for value, translations in GREEK_WORDS:
        entities.append(
            Entity(
                language=Language.GREEK,
                entity_type=EntityType.WORD,
                value=value,
                translations_ru=translations,
                comments_ru="Базовая частотная единица для первых карточек.",
                source="local_seed",
            )
        )
    for value, translations, variants in JAPANESE_WORDS:
        metadata = {"target_variants": variants} if variants else {}
        entities.append(
            Entity(
                language=Language.JAPANESE,
                entity_type=EntityType.WORD,
                value=value,
                translations_ru=translations,
                comments_ru="Базовая частотная единица для первых карточек.",
                metadata=metadata,
                source="local_seed",
            )
        )
    return entities[:limit]


def fallback_new_entities(existing_count: int, count: int) -> list[Entity]:
    base = starter_entities(limit=10_000)
    entities = base[existing_count : existing_count + count]
    if len(entities) >= count:
        return entities

    extra_offset = max(0, existing_count + len(entities) - len(base))
    for language, entity_type, value, translations, comment, metadata in EXTRA_ENTITIES[extra_offset:]:
        if len(entities) >= count:
            break
        entities.append(
            Entity(
                language=language,
                entity_type=entity_type,
                value=value,
                translations_ru=translations,
                comments_ru=comment,
                metadata=dict(metadata),
                source="local_extra",
            )
        )
    return entities
