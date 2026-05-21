"""Build Telegram InlineKeyboardMarkup from API button responses.

Callback-data encoding (max 64 bytes):
  btn:N      — click button with index N
  back       — go to previous state
  restart    — create a new session
"""

from aiogram.types import InlineKeyboardButton, InlineKeyboardMarkup
from typing import Any


def build_keyboard(
    buttons: list[dict[str, Any]],
    can_go_back: bool = False,
) -> InlineKeyboardMarkup | None:
    """Convert API button list into a Telegram InlineKeyboardMarkup.

    Groups buttons into rows of max 2 (or 1 for wide/special buttons).
    """
    if not buttons and not can_go_back:
        return None

    rows: list[list[InlineKeyboardButton]] = []
    current_row: list[InlineKeyboardButton] = []

    for idx, btn in enumerate(buttons):
        text = btn.get("text", "")
        cls = btn.get("cls") or ""
        action = btn.get("action", "")

        tg_btn = InlineKeyboardButton(
            text=text,
            callback_data=f"btn:{idx}",
        )

        # "success", "back", "danger" buttons get their own row
        if cls in ("success", "back", "danger"):
            if current_row:
                rows.append(current_row)
                current_row = []
            rows.append([tg_btn])
        else:
            current_row.append(tg_btn)
            # Max 2 buttons per row for readability
            if len(current_row) >= 2:
                rows.append(current_row)
                current_row = []

    if current_row:
        rows.append(current_row)

    # Back button
    if can_go_back:
        rows.append([InlineKeyboardButton(text="Назад", callback_data="back")])

    return InlineKeyboardMarkup(inline_keyboard=rows)
