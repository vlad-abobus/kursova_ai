import logging
import re
from typing import Optional

logger = logging.getLogger(__name__)

_AFFORD_RE = re.compile(r"can only afford (\d+)", re.IGNORECASE)
_INSUFFICIENT_CREDITS_MARKERS = ("402", "requires more credits", "insufficient credits")
MIN_AFFORDABLE_TOKENS = 300

_token_cap: Optional[int] = None
_ai_editor_enabled = False


class CreditsExhaustedError(RuntimeError):
    """Баланс OpenRouter слишком мал для продолжения генерации."""


def is_insufficient_credits_error(exc: Exception) -> bool:
    message = str(exc).lower()
    return any(marker in message for marker in _INSUFFICIENT_CREDITS_MARKERS)


def parse_affordable_tokens(exc: Exception) -> Optional[int]:
    matches = _AFFORD_RE.findall(str(exc))
    if not matches:
        return None
    return min(int(value) for value in matches)


def is_credits_exhausted(exc: Exception) -> bool:
    affordable = parse_affordable_tokens(exc)
    return affordable is not None and affordable < MIN_AFFORDABLE_TOKENS


def update_token_cap_from_error(exc: Exception, *, reserve: int = 512) -> Optional[int]:
    global _token_cap
    affordable = parse_affordable_tokens(exc)
    if affordable is None or affordable < MIN_AFFORDABLE_TOKENS:
        return None

    cap = max(256, affordable - reserve)
    if _token_cap is None or cap < _token_cap:
        _token_cap = cap
        logger.warning(
            f"Лимит max_tokens снижен до {_token_cap} "
            f"(недостаточно кредитов OpenRouter)"
        )
    return _token_cap


def handle_insufficient_credits(exc: Exception) -> Optional[int]:
    if is_credits_exhausted(exc):
        affordable = parse_affordable_tokens(exc)
        raise CreditsExhaustedError(
            f"Кредиты OpenRouter закончились (доступно ~{affordable} токенов). "
            "Пополните баланс: https://openrouter.ai/settings/credits"
        ) from exc
    return update_token_cap_from_error(exc)


def get_token_cap() -> Optional[int]:
    return _token_cap


def effective_max_tokens(requested: int) -> int:
    if _token_cap is None:
        return requested
    return max(256, min(requested, _token_cap))


def disable_ai_editor():
    global _ai_editor_enabled
    if _ai_editor_enabled:
        _ai_editor_enabled = False
        logger.warning(
            "AI-вычитка отключена до конца сессии — недостаточно кредитов OpenRouter"
        )


def is_ai_editor_enabled() -> bool:
    return _ai_editor_enabled


def reset_budget():
    global _token_cap, _ai_editor_enabled

    from config import MAX_TOKENS_CAP, USE_AI_EDITOR

    _ai_editor_enabled = USE_AI_EDITOR
    _token_cap = None

    if MAX_TOKENS_CAP:
        try:
            _token_cap = max(256, int(MAX_TOKENS_CAP))
            logger.info(f"Стартовый лимит max_tokens: {_token_cap}")
        except ValueError:
            logger.warning(f"Некорректный COURSEWORK_MAX_TOKENS_CAP: {MAX_TOKENS_CAP}")
