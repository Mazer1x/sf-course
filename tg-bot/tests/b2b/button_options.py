"""
Допустимые значения кнопок для тестовых сценариев.
Источник: bot/survey_flow.py

Использование:
    from tests.b2b.button_options import Geo, Price, SiteGoal, ContactType, ...
    
    scenario = Scenario(
        geo=Geo.RUSSIA,
        price=Price.MEDIUM,
        ...
    )
"""


class Geo:
    """География работы."""
    RUSSIA = "Россия"
    CIS = "СНГ"
    WORLD = "Мир"
    # Текстовые ответы также допускаются (например "Москва и МО")


class Price:
    """Уровень цен."""
    LOW = "Низкий"
    MEDIUM = "Средний"
    HIGH = "Высокий"
    INDIVIDUAL = "Индивидуально"
    # Текстовые ответы также допускаются (например "Выше среднего")


class Location:
    """Физическое место."""
    SPECIFY = "Указать адрес и часы"
    NO = "Нет"
    ONLINE = "Онлайн-бизнес"


class SiteGoal:
    """Задача сайта."""
    SALES = "Продажи"
    LEADS = "Заявки"
    TRUST = "Доверие"
    PRESENTATION = "Презентация"


class ContactType:
    """Способ связи."""
    TELEGRAM = "Telegram"
    WHATSAPP = "WhatsApp"
    PHONE = "Телефон"  # Маппится в "Звонок" в scenario_runner
    FORM = "Форма"


class Logo:
    """Логотип."""
    UPLOAD = "Загрузить файл"
    NO = "Нет логотипа"


class Materials:
    """Материалы."""
    UPLOAD = "Загрузить файл"
    NO = "Нет материалов"


class SocialProof:
    """Отзывы."""
    YES = "Да, добавить"
    NO = "Нет"


class Cases:
    """Кейсы."""
    YES = "Добавить кейс"
    NO = "Нет"


class Achievements:
    """Достижения."""
    YES = "Добавить"
    NO = "Нет"


class Team:
    """Команда."""
    YES = "Да, добавить участников"
    NO = "Нет"


class Certificates:
    """Сертификаты."""
    UPLOAD = "Загрузить"
    NO = "Нет"


class FAQ:
    """FAQ."""
    YES = "Да, добавить вопросы"
    NO = "Нет"


class Typography:
    """Читаемость текста."""
    COMPACT = "Компактно"
    COMFORTABLE = "Комфортно"
    SPACIOUS = "Просторно"
    AUTO = "На ваше усмотрение"


class Animations:
    """Уровень анимаций."""
    NONE = "Без анимаций"
    SUBTLE = "Деликатные"
    MEDIUM = "Средние"
    MAX = "Максимум анимаций"


class DomainChoice:
    """Выбор домена."""
    SUGGEST = "Предложить варианты"
    OWN = "У меня есть домен"


class StrategySummary:
    """Подтверждение стратегии."""
    OK = "Всё верно"
    EDIT = "Хочу поправить"


class DesignSummary:
    """Подтверждение дизайна."""
    OK = "Всё верно"
    EDIT = "Исправить"


class DomainConfirm:
    """Подтверждение отправки."""
    YES = "Да, отправить"
    NO = "Нет, вернуться"


class Skip:
    """Пропуск вопроса."""
    SKIP = "Пропустить"


class Competitors:
    """Конкуренты."""
    ADD = "Добавить ссылки"
    NO = "Нет"
