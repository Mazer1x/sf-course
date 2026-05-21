"""
Survey flow definition — full state machine from conversation_map.plantuml.
No Quick Start. Only the full brief path.

Each state defines: text, buttons, input config, transitions, progress.
"""

from __future__ import annotations

from dataclasses import dataclass, field
from enum import Enum


class Stage(str, Enum):
    STRATEGY = "strategy"
    DESIGN = "design"
    DOMAIN = "domain"
    GENERATE = "generate"
    PAYMENT = "payment"
    DEPLOY = "deploy"


@dataclass(frozen=True)
class Button:
    text: str
    action: str  # "goto" | "answer"
    target: str | None = None
    key: str | None = None  # answer key
    value: str | None = None  # answer value
    cls: str | None = None  # CSS class hint: "secondary", "success", "back", "danger"


@dataclass(frozen=True)
class StepDef:
    """Definition of a single survey step."""

    stage: Stage
    progress: int  # 0-100
    text: str
    buttons: list[Button] = field(default_factory=list)
    input_enabled: bool = False
    input_key: str | None = None
    hint: str | None = None
    next_state: str | None = None
    prev_state: str | None = None
    step_type: str | None = None  # special types: summary, file_upload, etc.
    file_key: str | None = None
    return_to: str | None = None  # after answer, redirect to this state (for edit flows)
    validation: str | None = None  # validation type: "inn", "phone", "email"


# ═══════════════════════════════════════════════════
# FLOW DEFINITION
# ═══════════════════════════════════════════════════

FLOW: dict[str, StepDef] = {
    # ─── WELCOME ───
    "welcome": StepDef(
        stage=Stage.STRATEGY,
        progress=0,
        text=(
            "Добро пожаловать в **Automatoria**! 👋\n\n"
            "Мы соберём сайт как в агентстве — сначала смысл, потом форма.\n\n"
            "В процессе вы сможете загрузить материалы, которые помогут сделать сайт максимально точным:\n"
            "— **Логотип** (PNG, JPG, SVG)\n"
            "— **Фото товаров и услуг** (JPG, PNG)\n"
            "— **Фото команды** (JPG, PNG)\n"
            "— **Отзывы клиентов** — скриншоты или текст\n"
            "— **Кейсы и портфолио** — фото, видео или описание\n"
            "— **Сертификаты и лицензии** (PNG, JPG, PDF)\n"
            "— **Любые другие материалы** о проекте — тексты, презентации, фотографии\n\n"
            "Ни один файл не является обязательным — всё, что не загрузите, можно добавить позже."
        ),
        buttons=[
            Button(text="Начать бриф", action="goto", target="brand_name", cls="success"),
        ],
    ),
    # ─── STRATEGY BRIEF ───
    "brand_name": StepDef(
        stage=Stage.STRATEGY,
        progress=5,
        text="Как называется ваш бренд или проект?",
        hint="Введите название бренда",
        input_enabled=True,
        input_key="brand_name",
        next_state="activity",
        prev_state="welcome",
    ),
    "activity": StepDef(
        stage=Stage.STRATEGY,
        progress=8,
        text="Чем вы занимаетесь?\n\n_Опишите сферу деятельности._",
        hint="Опишите вашу деятельность",
        input_enabled=True,
        input_key="activity",
        next_state="audience",
        prev_state="brand_name",
    ),
    "audience": StepDef(
        stage=Stage.STRATEGY,
        progress=11,
        text="Кто ваши клиенты?\n\n_Опишите целевую аудиторию._",
        hint="Опишите вашу целевую аудиторию",
        input_enabled=True,
        input_key="audience",
        next_state="positioning",
        prev_state="activity",
    ),
    "positioning": StepDef(
        stage=Stage.STRATEGY,
        progress=17,
        text="Каким вы хотите выглядеть в глазах клиента?\n\n_Надёжный? Премиальный? Дружелюбный? Инновационный?_",
        buttons=[
            Button(text="Пропустить", action="answer", key="positioning", value="Пропустить", target="exclude_clients", cls="secondary"),
        ],
        input_enabled=True,
        input_key="positioning",
        next_state="exclude_clients",
        prev_state="audience",
    ),
    "exclude_clients": StepDef(
        stage=Stage.STRATEGY,
        progress=19,
        text="С какими клиентами вы точно **не хотите** работать?",
        buttons=[
            Button(text="Пропустить", action="answer", key="exclude_clients", value="Пропустить", target="competitors", cls="secondary"),
        ],
        input_enabled=True,
        input_key="exclude_clients",
        next_state="competitors",
        prev_state="positioning",
    ),
    "competitors": StepDef(
        stage=Stage.STRATEGY,
        progress=22,
        text="Есть ли конкуренты или сайты-ориентиры?\n\n_Можете добавить ссылки._",
        buttons=[
            Button(text="Пропустить", action="answer", key="competitors", value="Пропустить", target="product_choice", cls="secondary"),
        ],
        input_enabled=True,
        input_key="competitors",
        next_state="product_choice",
        prev_state="exclude_clients",
    ),
    # ─── PRODUCTS ───
    "product_choice": StepDef(
        stage=Stage.STRATEGY,
        progress=24,
        text="Нужна ли витрина товаров или услуг на сайте?",
        buttons=[
            Button(text="Да, добавить", action="goto", target="product_name", cls="success"),
            Button(text="Нет", action="answer", key="product_choice", value="Нет", target="usp", cls="secondary"),
        ],
        prev_state="competitors",
    ),
    "product_name": StepDef(
        stage=Stage.STRATEGY,
        progress=25,
        text="Название товара или услуги:",
        hint="Например: Диван угловой Модерн",
        input_enabled=True,
        input_key="name",
        next_state="product_price",
        prev_state="product_choice",
    ),
    "product_price": StepDef(
        stage=Stage.STRATEGY,
        progress=25,
        text="Стоимость:",
        hint="Например: от 1 500 руб.",
        input_enabled=True,
        input_key="price",
        buttons=[
            Button(text="Пропустить", action="goto", target="product_photo", cls="secondary"),
        ],
        next_state="product_photo",
        prev_state="product_name",
    ),
    "product_photo": StepDef(
        stage=Stage.STRATEGY,
        progress=26,
        text="Загрузите фото товара (опционально).",
        step_type="file_upload",
        file_key="photo",
        input_enabled=True,
        input_key="photo",
        buttons=[
            Button(text="Нет фото", action="goto", target="product_desc", cls="secondary"),
        ],
        next_state="product_desc",
        prev_state="product_price",
    ),
    "product_desc": StepDef(
        stage=Stage.STRATEGY,
        progress=26,
        text="Добавьте описание товара (опционально).",
        hint="Размеры, материал, особенности...",
        input_enabled=True,
        input_key="desc",
        buttons=[
            Button(text="Без описания", action="goto", target="product_more", cls="secondary"),
        ],
        next_state="product_more",
        prev_state="product_photo",
    ),
    "product_more": StepDef(
        stage=Stage.STRATEGY,
        progress=27,
        text="Товар добавлен. Добавить ещё?",
        buttons=[
            Button(text="Да, ещё товар", action="goto", target="product_name"),
            Button(text="Нет, продолжить", action="goto", target="usp", cls="success"),
        ],
        prev_state="product_desc",
    ),
    "usp": StepDef(
        stage=Stage.STRATEGY,
        progress=28,
        text="Чем вы отличаетесь от конкурентов? Ваше **УТП**?",
        buttons=[
            Button(text="Пропустить", action="answer", key="usp", value="Пропустить", target="guarantees", cls="secondary"),
        ],
        input_enabled=True,
        input_key="usp",
        next_state="guarantees",
        prev_state="product_more",
    ),
    "guarantees": StepDef(
        stage=Stage.STRATEGY,
        progress=30,
        text="Какие гарантии вы даёте клиентам?",
        buttons=[
            Button(text="Пропустить", action="answer", key="guarantees", value="Пропустить", target="price", cls="secondary"),
        ],
        input_enabled=True,
        input_key="guarantees",
        next_state="price",
        prev_state="usp",
    ),
    "price": StepDef(
        stage=Stage.STRATEGY,
        progress=32,
        text="Какой у вас уровень цен?",
        buttons=[
            Button(text="Низкий", action="answer", key="price", value="Низкий", target="work_hours"),
            Button(text="Средний", action="answer", key="price", value="Средний", target="work_hours"),
            Button(text="Высокий", action="answer", key="price", value="Высокий", target="work_hours"),
            Button(text="Индивидуально", action="answer", key="price", value="Индивидуально", target="work_hours"),
        ],
        prev_state="guarantees",
    ),
    "work_hours": StepDef(
        stage=Stage.STRATEGY,
        progress=33,
        text="Укажите часы работы:",
        hint="Например: Пн–Пт 9:00–18:00, Сб 10:00–15:00",
        buttons=[
            Button(text="Круглосуточно", action="answer", key="work_hours", value="Круглосуточно", target="address"),
        ],
        input_enabled=True,
        input_key="work_hours",
        next_state="address",
        prev_state="price",
    ),
    "address": StepDef(
        stage=Stage.STRATEGY,
        progress=35,
        text="У вас есть физический адрес?\n\n_Если да — напишите в чат._",
        hint="Укажите адрес",
        buttons=[
            Button(text="Нет / Онлайн", action="answer", key="address", value="Онлайн-бизнес", target="objections", cls="secondary"),
        ],
        input_enabled=True,
        input_key="address",
        next_state="objections",
        prev_state="work_hours",
    ),
    "objections": StepDef(
        stage=Stage.STRATEGY,
        progress=36,
        text="Из-за чего клиенты сомневаются или не покупают сразу?",
        buttons=[
            Button(text="Пропустить", action="answer", key="objections", value="Пропустить", target="site_goal", cls="secondary"),
        ],
        input_enabled=True,
        input_key="objections",
        next_state="site_goal",
        prev_state="address",
    ),
    "site_goal": StepDef(
        stage=Stage.STRATEGY,
        progress=38,
        text="Какую задачу сайт должен решать в первую очередь?",
        buttons=[
            Button(text="Продажи", action="answer", key="site_goal", value="Продажи", target="contact_choice"),
            Button(text="Заявки", action="answer", key="site_goal", value="Заявки", target="contact_choice"),
            Button(text="Доверие", action="answer", key="site_goal", value="Доверие", target="contact_choice"),
            Button(text="Презентация", action="answer", key="site_goal", value="Презентация", target="contact_choice"),
        ],
        prev_state="objections",
    ),
    "contact_choice": StepDef(
        stage=Stage.STRATEGY,
        progress=39,
        text="Куда вести клиентов?\n\n_Можно выбрать несколько вариантов._",
        step_type="multi_select",
        buttons=[
            Button(text="Telegram", action="toggle", key="cta_telegram", value="1"),
            Button(text="WhatsApp", action="toggle", key="cta_whatsapp", value="1"),
            Button(text="Звонок", action="toggle", key="cta_phone", value="1"),
            Button(text="Форма / Онлайн запись", action="toggle", key="cta_form", value="1"),
            Button(text="Готово", action="goto", target="contact_details", cls="success"),
        ],
        prev_state="site_goal",
    ),
    "contact_details": StepDef(
        stage=Stage.STRATEGY,
        progress=40,
        text="",  # Generated dynamically based on selected channels
        step_type="contact_details",
        prev_state="contact_choice",
    ),
    "contact_telegram": StepDef(
        stage=Stage.STRATEGY,
        progress=40,
        text="Укажите ваш Telegram-ник:",
        hint="@username или t.me/username",
        input_enabled=True,
        input_key="cta_telegram_link",
        next_state="contact_details",
        prev_state="contact_details",
    ),
    "contact_whatsapp": StepDef(
        stage=Stage.STRATEGY,
        progress=40,
        text="Укажите номер WhatsApp:",
        hint="+7 XXX XXX XX XX",
        input_enabled=True,
        input_key="cta_whatsapp_link",
        next_state="contact_details",
        prev_state="contact_details",
    ),
    "contact_phone": StepDef(
        stage=Stage.STRATEGY,
        progress=40,
        text="Укажите номер телефона для звонков:",
        hint="+7 XXX XXX XX XX",
        input_enabled=True,
        input_key="cta_phone_link",
        next_state="contact_details",
        prev_state="contact_details",
    ),
    "contact_form": StepDef(
        stage=Stage.STRATEGY,
        progress=40,
        text="Укажите ссылку на форму или онлайн-запись:",
        hint="https://...",
        input_enabled=True,
        input_key="cta_form_link",
        next_state="contact_details",
        prev_state="contact_details",
    ),
    # ─── STRATEGY SUMMARY ───
    "strategy_summary": StepDef(
        stage=Stage.STRATEGY,
        progress=40,
        text="",  # Generated dynamically
        step_type="strategy_summary",
        buttons=[
            Button(text="Всё верно", action="goto", target="style", cls="success"),
            Button(text="Изменить ответ", action="goto", target="strategy_edit", cls="secondary"),
        ],
    ),
    "strategy_edit": StepDef(
        stage=Stage.STRATEGY,
        progress=40,
        text="Какой ответ хотите изменить?",
        buttons=[
            Button(text="Название бренда", action="goto", target="brand_name"),
            Button(text="Деятельность", action="goto", target="activity"),
            Button(text="ЦА", action="goto", target="audience"),
            Button(text="Позиционирование", action="goto", target="positioning"),
            Button(text="Товары", action="goto", target="product_name"),
            Button(text="УТП", action="goto", target="usp"),
            Button(text="Цены", action="goto", target="price"),
            Button(text="CTA", action="goto", target="contact_choice"),
            Button(text="Назад к саммари", action="goto", target="strategy_summary", cls="back"),
        ],
    ),
    # ─── DESIGN BRIEF ───
    "style": StepDef(
        stage=Stage.DESIGN,
        progress=42,
        text="Какой стиль вам ближе?\n\n_Опишите желаемый стиль или оставьте на наше усмотрение._",
        hint="Опишите желаемый стиль сайта",
        buttons=[
            Button(text="На ваше усмотрение", action="answer", key="style", value="На ваше усмотрение", target="logo", cls="secondary"),
        ],
        input_enabled=True,
        input_key="style",
        next_state="logo",
        prev_state="strategy_summary",
    ),
    "logo": StepDef(
        stage=Stage.DESIGN,
        progress=45,
        text="Загрузите логотип (если есть).\n\n_Поддерживаемые форматы: PNG, JPG, SVG_",
        step_type="file_upload",
        file_key="logo",
        input_enabled=True,
        input_key="logo",
        buttons=[
            Button(text="Нет логотипа", action="answer", key="logo", value="Нет логотипа", target="materials", cls="secondary"),
        ],
        next_state="materials",
        prev_state="style",
    ),
    "materials": StepDef(
        stage=Stage.DESIGN,
        progress=48,
        text="Загрузите фото, видео или тексты для сайта.",
        step_type="file_upload",
        file_key="materials",
        input_enabled=True,
        input_key="materials",
        buttons=[
            Button(text="Нет материалов", action="answer", key="materials", value="Нет материалов", target="social_proof", cls="secondary"),
        ],
        next_state="social_proof",
        prev_state="logo",
    ),
    "materials_desc": StepDef(
        stage=Stage.DESIGN,
        progress=48,
        text="Добавьте описание к загруженному файлу:",
        hint="Что изображено / о чём материал",
        input_enabled=True,
        input_key="materials_desc",
        next_state="materials_more",
        prev_state="materials",
    ),
    "materials_more": StepDef(
        stage=Stage.DESIGN,
        progress=49,
        text="Материал добавлен. Есть ещё?",
        buttons=[
            Button(text="Да, загрузить ещё", action="goto", target="materials"),
            Button(text="Нет, продолжить", action="goto", target="social_proof", cls="success"),
        ],
        prev_state="materials_desc",
    ),
    "social_proof": StepDef(
        stage=Stage.DESIGN,
        progress=51,
        text="Есть отзывы клиентов для публикации?",
        buttons=[
            Button(text="Да, добавить", action="goto", target="reviews_input"),
            Button(text="Нет", action="answer", key="social_proof", value="Нет", target="cases", cls="secondary"),
        ],
        prev_state="materials_more",
    ),
    "reviews_input": StepDef(
        stage=Stage.DESIGN,
        progress=52,
        text="Введите текст отзыва или загрузите скриншот.",
        hint="Текст отзыва клиента",
        step_type="file_upload",
        file_key="reviews",
        input_enabled=True,
        input_key="reviews",
        next_state="reviews_desc",
        prev_state="social_proof",
    ),
    "reviews_desc": StepDef(
        stage=Stage.DESIGN,
        progress=52,
        text="Добавьте описание к отзыву:\n\n_Имя клиента, компания (если есть)_",
        hint="Иван Петров, ООО Рога и Копыта",
        input_enabled=True,
        input_key="reviews_desc",
        next_state="reviews_more",
        prev_state="reviews_input",
    ),
    "reviews_more": StepDef(
        stage=Stage.DESIGN,
        progress=52,
        text="Отзыв добавлен. Добавить ещё?",
        buttons=[
            Button(text="Да", action="goto", target="reviews_input"),
            Button(text="Нет, продолжить", action="goto", target="cases", cls="success"),
        ],
        prev_state="reviews_desc",
    ),
    "cases": StepDef(
        stage=Stage.DESIGN,
        progress=53,
        text="Есть кейсы или примеры работ?",
        buttons=[
            Button(text="Добавить кейс", action="goto", target="cases_input"),
            Button(text="Нет", action="answer", key="cases", value="Нет", target="achievements", cls="secondary"),
        ],
        prev_state="reviews_more",
    ),
    "cases_input": StepDef(
        stage=Stage.DESIGN,
        progress=54,
        text="Загрузите материал кейса (фото, видео, документ) или опишите кейс текстом.",
        hint="Файл кейса или краткое описание",
        step_type="file_upload",
        file_key="cases",
        input_enabled=True,
        input_key="cases",
        next_state="cases_file_more",
        prev_state="cases",
    ),
    "cases_file_more": StepDef(
        stage=Stage.DESIGN,
        progress=54,
        text="Есть ещё материалы по этому кейсу?",
        buttons=[
            Button(text="Да, добавить ещё", action="goto", target="cases_input"),
            Button(text="Нет, всё по кейсу", action="goto", target="cases_desc", cls="success"),
        ],
        prev_state="cases_input",
    ),
    "cases_desc": StepDef(
        stage=Stage.DESIGN,
        progress=54,
        text="Опишите кейс:\n\n_Что сделали, какой результат получили._",
        hint="Описание кейса",
        input_enabled=True,
        input_key="cases_desc",
        next_state="cases_more",
        prev_state="cases_file_more",
    ),
    "cases_more": StepDef(
        stage=Stage.DESIGN,
        progress=54,
        text="Кейс добавлен. Хотите добавить ещё один кейс?",
        buttons=[
            Button(text="Да, ещё кейс", action="goto", target="cases_input"),
            Button(text="Нет, продолжить", action="goto", target="achievements", cls="success"),
        ],
        prev_state="cases_desc",
    ),
    "achievements": StepDef(
        stage=Stage.DESIGN,
        progress=55,
        text="Есть цифры для блока достижений?\n\n_500+ клиентов, 10 лет опыта, 1000+ проектов..._",
        buttons=[
            Button(text="Нет", action="answer", key="achievements", value="Нет", target="team", cls="secondary"),
        ],
        input_enabled=True,
        input_key="achievements",
        next_state="team",
        prev_state="cases_more",
    ),
    "team": StepDef(
        stage=Stage.DESIGN,
        progress=57,
        text="Показать команду на сайте?",
        buttons=[
            Button(text="Да, добавить", action="goto", target="team_name"),
            Button(text="Нет", action="answer", key="team", value="Нет", target="certificates", cls="secondary"),
        ],
        prev_state="achievements",
    ),
    "team_name": StepDef(
        stage=Stage.DESIGN,
        progress=58,
        text="Как представить сотрудника?\n\n_Укажите имя и должность._",
        hint="Иванов Иван Иванович, CEO",
        input_enabled=True,
        input_key="team_name",
        next_state="team_photo",
        prev_state="team",
    ),
    "team_photo": StepDef(
        stage=Stage.DESIGN,
        progress=58,
        text="Загрузите фото сотрудника (опционально).",
        hint="Фото сотрудника",
        step_type="file_upload",
        file_key="team_photo",
        input_enabled=True,
        input_key="team_photo",
        buttons=[
            Button(text="Без фото", action="goto", target="team_desc", cls="secondary"),
        ],
        next_state="team_desc",
        prev_state="team_name",
    ),
    "team_desc": StepDef(
        stage=Stage.DESIGN,
        progress=58,
        text="Коротко опишите сотрудника:\n\n_Чем занимается, опыт, достижения._",
        hint="Описание сотрудника",
        buttons=[
            Button(text="Пропустить", action="goto", target="team_more", cls="secondary"),
        ],
        input_enabled=True,
        input_key="team_desc",
        next_state="team_more",
        prev_state="team_photo",
    ),
    "team_more": StepDef(
        stage=Stage.DESIGN,
        progress=58,
        text="Сотрудник добавлен. Добавить ещё?",
        buttons=[
            Button(text="Да", action="goto", target="team_name"),
            Button(text="Нет, продолжить", action="goto", target="certificates", cls="success"),
        ],
        prev_state="team_desc",
    ),
    "certificates": StepDef(
        stage=Stage.DESIGN,
        progress=59,
        text="Есть сертификаты или лицензии?",
        buttons=[
            Button(text="Загрузить", action="goto", target="certificates_upload"),
            Button(text="Нет", action="answer", key="certificates", value="Нет", target="faq", cls="secondary"),
        ],
        prev_state="team_more",
    ),
    "certificates_upload": StepDef(
        stage=Stage.DESIGN,
        progress=60,
        text="Загрузите сертификат или лицензию.\n\n_Форматы: PNG, JPG, PDF_",
        step_type="file_upload",
        file_key="certificates",
        input_enabled=True,
        input_key="certificates",
        next_state="certificates_more",
        prev_state="certificates",
    ),
    "certificates_more": StepDef(
        stage=Stage.DESIGN,
        progress=60,
        text="Сертификат добавлен. Загрузить ещё?",
        buttons=[
            Button(text="Да, ещё", action="goto", target="certificates_upload"),
            Button(text="Нет, продолжить", action="goto", target="faq", cls="success"),
        ],
        prev_state="certificates_upload",
    ),
    "faq": StepDef(
        stage=Stage.DESIGN,
        progress=61,
        text="Добавить блок частых вопросов (FAQ)?",
        buttons=[
            Button(text="Да, добавить", action="goto", target="faq_input"),
            Button(text="Нет", action="answer", key="faq", value="Нет", target="typography", cls="secondary"),
        ],
        prev_state="certificates_more",
    ),
    "faq_input": StepDef(
        stage=Stage.DESIGN,
        progress=62,
        text="Введите вопрос и ответ.\n\n_Формат: Вопрос? — Ответ._",
        hint="Вопрос? — Ответ",
        input_enabled=True,
        input_key="faq",
        next_state="faq_more",
        prev_state="faq",
    ),
    "faq_more": StepDef(
        stage=Stage.DESIGN,
        progress=62,
        text="Вопрос добавлен. Добавить ещё?",
        buttons=[
            Button(text="Да", action="goto", target="faq_input"),
            Button(text="Нет, продолжить", action="goto", target="typography", cls="success"),
        ],
        prev_state="faq_input",
    ),
    "typography": StepDef(
        stage=Stage.DESIGN,
        progress=63,
        text="Сколько текста будет на сайте?",
        buttons=[
            Button(text="Лаконично и по делу", action="answer", key="typography", value="Минимум текста", target="animations"),
            Button(text="Золотая середина", action="answer", key="typography", value="Средний объём", target="animations"),
            Button(text="Подробно и детально", action="answer", key="typography", value="Много текста", target="animations"),
        ],
        prev_state="faq_more",
    ),
    "animations": StepDef(
        stage=Stage.DESIGN,
        progress=64,
        text="Какой уровень анимаций на сайте?",
        buttons=[
            Button(text="Без анимаций", action="answer", key="animations", value="Без анимаций", target="design_summary"),
            Button(text="Деликатные", action="answer", key="animations", value="Деликатные", target="design_summary"),
            Button(text="Средние", action="answer", key="animations", value="Средние", target="design_summary"),
            Button(text="Максимум", action="answer", key="animations", value="Максимум", target="design_summary"),
        ],
        prev_state="typography",
    ),
    # ─── DESIGN SUMMARY ───
    "design_summary": StepDef(
        stage=Stage.DESIGN,
        progress=65,
        text="",
        step_type="design_summary",
        buttons=[
            Button(text="Всё верно", action="goto", target="generate_mode", cls="success"),
            Button(text="Изменить", action="goto", target="design_edit", cls="secondary"),
        ],
    ),
    "generate_mode": StepDef(
        stage=Stage.GENERATE,
        progress=70,
        text="Сколько вариантов сайта сгенерировать?",
        step_type="generate_mode",
        prev_state="design_summary",
        buttons=[
            Button(text="1 вариант", action="answer", key="_generate_count", value="1", target="generate_start"),
            Button(text="3 варианта", action="answer", key="_generate_count", value="3", target="generate_start"),
        ],
    ),
    "design_edit": StepDef(
        stage=Stage.DESIGN,
        progress=65,
        text="Что хотите изменить?",
        buttons=[
            Button(text="Стиль", action="goto", target="style"),
            Button(text="Логотип", action="goto", target="logo"),
            Button(text="Материалы", action="goto", target="materials"),
            Button(text="Отзывы", action="goto", target="social_proof"),
            Button(text="Кейсы", action="goto", target="cases"),
            Button(text="Команда", action="goto", target="team"),
            Button(text="Типографика", action="goto", target="typography"),
            Button(text="Анимации", action="goto", target="animations"),
            Button(text="Назад к саммари", action="goto", target="design_summary", cls="back"),
        ],
    ),
    # ─── DOMAIN ───
    "domain_choice": StepDef(
        stage=Stage.DOMAIN,
        progress=95,
        text="Теперь выберем домен для вашего сайта.",
        buttons=[
            Button(text="Предложите варианты", action="goto", target="domain_gen", cls="success"),
        ],
        prev_state="payment_process",
    ),
    "domain_gen": StepDef(
        stage=Stage.DOMAIN,
        progress=69,
        text="",
        step_type="domain_gen",
        prev_state="domain_choice",
    ),
    "domain_user": StepDef(
        stage=Stage.DOMAIN,
        progress=69,
        text="Введите желаемый домен (например: mysite.ru)",
        hint="Формат: mysite.ru",
        input_enabled=True,
        input_key="domain",
        next_state="domain_confirm",
        prev_state="domain_choice",
    ),
    "domain_confirm": StepDef(
        stage=Stage.DOMAIN,
        progress=96,
        text="",
        step_type="domain_confirm",
        buttons=[
            Button(text="Подтвердить", action="goto", target="deploy", cls="success"),
            Button(text="Выбрать другой", action="goto", target="domain_choice", cls="secondary"),
        ],
    ),
    # ─── GENERATION ───
    "generate_start": StepDef(
        stage=Stage.GENERATE,
        progress=76,
        text="Генерируем сайт...\nЭто займёт 2-3 минуты.",
        step_type="generate_start",
        prev_state="generate_mode",
    ),
    "variant_select": StepDef(
        stage=Stage.GENERATE,
        progress=80,
        text="Готовы 3 варианта вашего сайта. Откройте каждый и выберите понравившийся:",
        step_type="variant_select",
    ),
    "generate_done": StepDef(
        stage=Stage.GENERATE,
        progress=83,
        text="Готово! Ваш сайт сгенерирован:",
        step_type="generate_done",
        buttons=[
            Button(text="Внести правки", action="goto", target="edit_describe"),
            Button(text="Запустить сайт", action="goto", target="rkn_type", cls="success"),
        ],
    ),
    # ─── EDITS ───
    "edit_describe": StepDef(
        stage=Stage.GENERATE,
        progress=84,
        text="Опишите, что хотите изменить.",
        hint="Например: сделать заголовок больше, изменить цвет кнопки, добавить текст",
        input_enabled=True,
        input_key="edit_description",
        next_state="edit_apply",
        prev_state="generate_done",
    ),
    "edit_apply": StepDef(
        stage=Stage.GENERATE,
        progress=84,
        text="Применяю изменения...",
        step_type="edit_apply",
    ),
    # ─── RKN DATA ───
    "rkn_type": StepDef(
        stage=Stage.PAYMENT,
        progress=86,
        text="По закону для публикации сайта нужны данные владельца.\n\nКакой у вас статус?",
        buttons=[
            Button(text="Физлицо", action="answer", key="rkn_type", value="Физлицо", target="rkn_fiz_name"),
            Button(text="ИП", action="answer", key="rkn_type", value="ИП", target="rkn_ip_name"),
            Button(text="ООО", action="answer", key="rkn_type", value="ООО", target="rkn_ooo_name"),
        ],
        prev_state="generate_done",
    ),
    # ── Физлицо: ФИО, email, телефон, город ──
    "rkn_fiz_name": StepDef(
        stage=Stage.PAYMENT,
        progress=87,
        text="Укажите ваше ФИО:",
        hint="Иванов Иван Иванович",
        input_enabled=True,
        input_key="rkn_name",
        next_state="rkn_fiz_email",
        prev_state="rkn_type",
        validation="fio",
    ),
    "rkn_fiz_email": StepDef(
        stage=Stage.PAYMENT,
        progress=88,
        text="Email для связи:",
        hint="email@example.com",
        input_enabled=True,
        input_key="rkn_email",
        next_state="rkn_fiz_phone",
        prev_state="rkn_fiz_name",
        validation="email",
    ),
    "rkn_fiz_phone": StepDef(
        stage=Stage.PAYMENT,
        progress=89,
        text="Телефон для связи:",
        hint="+7 XXX XXX XX XX",
        input_enabled=True,
        input_key="rkn_phone",
        next_state="rkn_fiz_city",
        prev_state="rkn_fiz_email",
        validation="phone",
    ),
    "rkn_fiz_city": StepDef(
        stage=Stage.PAYMENT,
        progress=90,
        text="Город / населённый пункт:",
        hint="Москва",
        input_enabled=True,
        input_key="rkn_city",
        next_state="rkn_summary",
        prev_state="rkn_fiz_phone",
    ),
    # ── ИП: ФИО ИП, ОГРНИП, адрес регистрации, email, ИНН ──
    "rkn_ip_name": StepDef(
        stage=Stage.PAYMENT,
        progress=87,
        text="ФИО индивидуального предпринимателя:",
        hint="Иванов Иван Иванович",
        input_enabled=True,
        input_key="rkn_name",
        next_state="rkn_ip_ogrnip",
        prev_state="rkn_type",
        validation="fio",
    ),
    "rkn_ip_ogrnip": StepDef(
        stage=Stage.PAYMENT,
        progress=88,
        text="ОГРНИП (15 цифр):",
        hint="ОГРНИП",
        input_enabled=True,
        input_key="rkn_ogrnip",
        next_state="rkn_ip_inn",
        prev_state="rkn_ip_name",
        validation="ogrnip",
    ),
    "rkn_ip_inn": StepDef(
        stage=Stage.PAYMENT,
        progress=88,
        text="ИНН (12 цифр):",
        hint="12 цифр",
        input_enabled=True,
        input_key="rkn_inn",
        next_state="rkn_ip_address",
        prev_state="rkn_ip_ogrnip",
        validation="inn",
    ),
    "rkn_ip_address": StepDef(
        stage=Stage.PAYMENT,
        progress=89,
        text="Адрес регистрации ИП:",
        hint="Город, улица, дом",
        input_enabled=True,
        input_key="rkn_address",
        next_state="rkn_ip_email",
        prev_state="rkn_ip_inn",
    ),
    "rkn_ip_email": StepDef(
        stage=Stage.PAYMENT,
        progress=90,
        text="Email:",
        hint="email@example.com",
        input_enabled=True,
        input_key="rkn_email",
        next_state="rkn_summary",
        prev_state="rkn_ip_address",
        validation="email",
    ),
    # ── ООО: Наименование, ОГРН, ИНН, КПП, юр. адрес, email ──
    "rkn_ooo_name": StepDef(
        stage=Stage.PAYMENT,
        progress=87,
        text="Полное наименование организации:",
        hint='ООО "Название"',
        input_enabled=True,
        input_key="rkn_name",
        next_state="rkn_ooo_ogrn",
        prev_state="rkn_type",
    ),
    "rkn_ooo_ogrn": StepDef(
        stage=Stage.PAYMENT,
        progress=88,
        text="ОГРН (13 цифр):",
        hint="ОГРН",
        input_enabled=True,
        input_key="rkn_ogrn",
        next_state="rkn_ooo_inn",
        prev_state="rkn_ooo_name",
        validation="ogrn",
    ),
    "rkn_ooo_inn": StepDef(
        stage=Stage.PAYMENT,
        progress=88,
        text="ИНН (10 цифр):",
        hint="10 цифр",
        input_enabled=True,
        input_key="rkn_inn",
        next_state="rkn_ooo_kpp",
        prev_state="rkn_ooo_ogrn",
        validation="inn",
    ),
    "rkn_ooo_kpp": StepDef(
        stage=Stage.PAYMENT,
        progress=89,
        text="КПП (9 цифр):",
        hint="КПП",
        input_enabled=True,
        input_key="rkn_kpp",
        next_state="rkn_ooo_address",
        prev_state="rkn_ooo_inn",
        validation="kpp",
    ),
    "rkn_ooo_address": StepDef(
        stage=Stage.PAYMENT,
        progress=89,
        text="Юридический адрес:",
        hint="Город, улица, дом",
        input_enabled=True,
        input_key="rkn_address",
        next_state="rkn_ooo_email",
        prev_state="rkn_ooo_kpp",
    ),
    "rkn_ooo_email": StepDef(
        stage=Stage.PAYMENT,
        progress=90,
        text="Email:",
        hint="email@example.com",
        input_enabled=True,
        input_key="rkn_email",
        next_state="rkn_summary",
        prev_state="rkn_ooo_address",
        validation="email",
    ),
    # ── RKN Summary (dynamic) ──
    "rkn_summary": StepDef(
        stage=Stage.PAYMENT,
        progress=91,
        text="",
        step_type="rkn_summary",
        buttons=[
            Button(text="Всё верно", action="goto", target="payment", cls="success"),
            Button(text="Изменить", action="goto", target="rkn_edit", cls="secondary"),
        ],
    ),
    "rkn_edit": StepDef(
        stage=Stage.PAYMENT,
        progress=91,
        text="",
        step_type="rkn_edit",
    ),
    # ─── PAYMENT ───
    "payment": StepDef(
        stage=Stage.PAYMENT,
        progress=92,
        text="",
        step_type="payment",
        input_enabled=True,  # Hidden: allows promo code entry
        input_key="promo",
        next_state="payment",  # Stay on payment to show discount
        prev_state="rkn_summary",
    ),
    "payment_promo": StepDef(
        stage=Stage.PAYMENT,
        progress=92,
        text="Введите промокод:",
        hint="Промокод",
        input_enabled=True,
        input_key="promo",
        next_state="payment_method",
        prev_state="payment",
    ),
    "payment_method": StepDef(
        stage=Stage.PAYMENT,
        progress=93,
        text="Выберите способ оплаты:",
        buttons=[
            Button(text="Банковская карта", action="goto", target="payment_process"),
            Button(text="СБП", action="goto", target="payment_process"),
            Button(text="Счёт для ИП/ООО", action="goto", target="payment_process"),
        ],
        prev_state="payment",
    ),
    "payment_process": StepDef(
        stage=Stage.PAYMENT,
        progress=94,
        text="Обработка платежа...",
        step_type="payment_process",
        next_state="domain_choice",
    ),
    # ─── DEPLOY ───
    "deploy": StepDef(
        stage=Stage.DEPLOY,
        progress=96,
        text="Публикуем ваш сайт...\nЭто займёт 1-2 минуты.",
        step_type="deploy",
    ),
    # ─── DONE ───
    "done": StepDef(
        stage=Stage.DEPLOY,
        progress=100,
        text="",
        step_type="done",
    ),
    "feedback": StepDef(
        stage=Stage.DEPLOY,
        progress=100,
        text="",
        step_type="feedback",
    ),
}


# ─── Summary labels ───

STRATEGY_LABELS: dict[str, str] = {
    "brand_name": "Бренд",
    "activity": "Деятельность",
    "audience": "Клиенты",
    "positioning": "Позиция",
    "exclude_clients": "Исключения",
    "competitors": "Конкуренты",
    "product_name": "Товары",
    "usp": "УТП",
    "guarantees": "Гарантии",
    "price": "Цены",
    "work_hours": "Часы работы",
    "address": "Адрес",
    "objections": "Возражения",
    "site_goal": "Цель",
    "cta_telegram": "Telegram",
    "cta_whatsapp": "WhatsApp",
    "cta_phone": "Звонок",
    "cta_form": "Форма",
    "cta_telegram_link": "Telegram ник",
    "cta_whatsapp_link": "WhatsApp номер",
    "cta_phone_link": "Телефон",
    "cta_form_link": "Ссылка на форму",
}

DESIGN_LABELS: dict[str, str] = {
    "style": "Стиль",
    "logo": "Логотип",
    "materials": "Материалы",
    "materials_desc": "Описание материалов",
    "social_proof": "Отзывы",
    "reviews": "Тексты отзывов",
    "reviews_desc": "Описание отзывов",
    "cases": "Кейсы",
    "cases_desc": "Описание кейсов",
    "achievements": "Достижения",
    "team": "Команда",
    "team_name": "Сотрудники",
    "team_photo": "Фото команды",
    "certificates": "Сертификаты",
    "faq": "FAQ",
    "typography": "Объём текста",
    "animations": "Анимации",
}
