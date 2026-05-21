"""Pydantic schemas for the survey API.

Separate Create/Response schemas following FastAPI skill best practices.
"""

from typing import Any

from pydantic import BaseModel, ConfigDict, Field


# ─── Request schemas ───


class SessionCreate(BaseModel):
    """Create a new survey session."""

    source: str = Field(
        default="web",
        description="Client source: 'web' or 'telegram'",
        pattern="^(web|telegram)$",
    )
    telegram_id: int | None = Field(
        default=None,
        description="Telegram user ID (only for telegram source)",
    )


class AttachmentIn(BaseModel):
    """A media attachment submitted alongside a text answer."""

    url: str = Field(description="Public URL of the media item")
    type: str = Field(description="Media type: image | video")
    description: str | None = Field(default=None, description="AI-generated description (for images)")
    width: int | None = Field(default=None, description="Original media width in pixels")
    height: int | None = Field(default=None, description="Original media height in pixels")


class AnswerSubmit(BaseModel):
    """Submit an answer for the current step."""

    text: str | None = Field(
        default=None,
        description="Free-text answer from the user",
        max_length=15000,
    )
    button_index: int | None = Field(
        default=None,
        description="Index of the button clicked (0-based)",
        ge=0,
    )
    attachments: list[AttachmentIn] | None = Field(
        default=None,
        description="Media attachments to forward to the edit graph",
    )


class GotoRequest(BaseModel):
    """Navigate to a specific state (for edit flows)."""

    target_state: str = Field(
        ...,
        description="State name to navigate to",
        min_length=1,
    )


# ─── Response schemas ───


class ButtonResponse(BaseModel):
    """A single inline button."""

    text: str
    action: str  # "goto" | "answer"
    target: str | None = None
    key: str | None = None
    value: str | None = None
    cls: str | None = None

    model_config = ConfigDict(from_attributes=True)


class QuestionResponse(BaseModel):
    """The current question/step to display."""

    text: str
    hint: str | None = None
    input_enabled: bool = False
    input_key: str | None = None
    buttons: list[ButtonResponse] = []
    step_type: str | None = None
    file_key: str | None = None

    model_config = ConfigDict(from_attributes=True)


class SummaryRow(BaseModel):
    """A single row in a summary display."""

    label: str
    key: str
    value: str


class SessionStateResponse(BaseModel):
    """Full session state returned to the client."""

    session_id: str
    state: str
    stage: str
    progress: int = Field(ge=0, le=100)
    question: QuestionResponse
    can_go_back: bool = False
    prev_state: str | None = None
    answers: dict[str, Any] = {}
    summary: list[SummaryRow] | None = None
    requires_auth: bool = False

    model_config = ConfigDict(from_attributes=True)


class ErrorResponse(BaseModel):
    """Standard error response."""

    code: str
    message: str
    details: dict = {}


# ─── Export / Webhook schemas ───


class ContactData(BaseModel):
    """Collected contact/CTA channels."""

    telegram: str | None = None
    telegram_link: str | None = None
    whatsapp: str | None = None
    whatsapp_link: str | None = None
    phone: str | None = None
    phone_link: str | None = None
    form: str | None = None
    form_link: str | None = None


class StrategyData(BaseModel):
    """Strategy brief answers."""

    brand_name: str | None = None
    activity: str | None = None
    audience: str | None = None
    geo: str | None = None
    positioning: str | None = None
    exclude_clients: str | None = None
    competitors: str | None = None
    offer: str | None = None
    usp: str | None = None
    guarantees: str | None = None
    price: str | None = None
    work_hours: str | None = None
    address: str | None = None
    objections: str | None = None
    site_goal: str | None = None
    contacts: ContactData = Field(default_factory=ContactData)


class DesignData(BaseModel):
    """Design brief answers."""

    style: str | None = None
    logo: Any = None
    materials: Any = None
    materials_desc: str | None = None
    social_proof: str | None = None
    reviews: Any = None
    reviews_desc: str | None = None
    cases: Any = None
    cases_desc: str | None = None
    achievements: str | None = None
    team: str | None = None
    team_name: str | None = None
    team_photo: Any = None
    team_desc: str | None = None
    certificates: Any = None
    faq: str | None = None
    typography: str | None = None
    animations: str | None = None


class RknData(BaseModel):
    """RKN / legal entity data."""

    rkn_type: str | None = None  # Физлицо / ИП / ООО
    name: str | None = None
    inn: str | None = None
    ogrn: str | None = None
    ogrnip: str | None = None
    kpp: str | None = None
    address: str | None = None
    email: str | None = None
    phone: str | None = None
    city: str | None = None


class PaymentData(BaseModel):
    """Payment-related data."""

    promo: str | None = None
    amount: int | None = None
    method: str | None = None


class SessionExport(BaseModel):
    """Complete structured export of a session — sent to external API."""

    session_id: str
    source: str
    current_state: str
    current_stage: str
    progress: int = Field(ge=0, le=100)
    domain: str | None = None
    selected_variant: int | None = None
    strategy: StrategyData = Field(default_factory=StrategyData)
    design: DesignData = Field(default_factory=DesignData)
    rkn: RknData = Field(default_factory=RknData)
    payment: PaymentData = Field(default_factory=PaymentData)
    raw_answers: dict[str, Any] = {}
    created_at: str | None = None
    updated_at: str | None = None

    model_config = ConfigDict(from_attributes=True)


class WebhookResponse(BaseModel):
    """Response from webhook stub."""

    status: str = "received"
    session_id: str
    message: str = "Data received successfully"
