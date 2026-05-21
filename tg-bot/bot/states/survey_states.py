from aiogram.fsm.state import State, StatesGroup


class ChatStates(StatesGroup):
    """Single FSM state — bot is an active thin client.

    The actual survey state machine lives on the API server.
    We only use FSM to persist session_id in Redis across restarts.
    """

    active = State()
