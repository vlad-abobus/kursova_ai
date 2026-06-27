import logging
import re
from typing import Optional

from openai import OpenAI

from config import (
    LANG, LANGUAGE,
    OPENROUTER_API_KEY, OPENROUTER_BASE_URL, MODEL_NAME,
    EDITOR_MAX_TOKENS, USE_AI_EDITOR,
)
from utils.api_budget import (
    disable_ai_editor,
    effective_max_tokens,
    is_ai_editor_enabled,
    is_insufficient_credits_error,
    update_token_cap_from_error,
)
from utils.text_cleaner import clean_text

logger = logging.getLogger(__name__)

EDITOR_TEMPERATURE = 0.2

_CLICHE_PATTERN = re.compile(
    r"(?i)("
    r"Важливо відзначити,?\s*|"
    r"Варто зауважити,?\s*|"
    r"Як було сказано раніше,?\s*|"
    r"Таким чином,?\s*|"
    r"Необхідно підкреслити,?\s*|"
    r"На завершення варто зазначити,?\s*|"
    r"Слід зазначити,?\s*|"
    r"Підсумовуючи,?\s*|"
    r"Важно отметить,?\s*|"
    r"Стоит отметить,?\s*|"
    r"Как было сказано ранее,?\s*|"
    r"Таким образом,?\s*|"
    r"Необходимо подчеркнуть,?\s*|"
    r"В заключение хотелось бы отметить,?\s*|"
    r"Следует отметить,?\s*|"
    r"Подводя итог,?\s*|"
    r"Атап өткен жөн,?\s*|"
    r"Алдыңғыда айтылғандай,?\s*|"
    r"Осылайша,?\s*"
    r")"
)

_IMPERSONAL_REPLACEMENTS = (
    (re.compile(r"\bМи розглянули\b"), "Розглянуто"),
    (re.compile(r"\bми розглянули\b"), "розглянуто"),
    (re.compile(r"\bМи проаналізували\b"), "Проаналізовано"),
    (re.compile(r"\bМи дослідили\b"), "Досліджено"),
    (re.compile(r"\bМы рассмотрели\b"), "Рассмотрено"),
    (re.compile(r"\bмы рассмотрели\b"), "рассмотрено"),
    (re.compile(r"\bМы проанализировали\b"), "Проанализировано"),
    (re.compile(r"\bМы исследовали\b"), "Исследовано"),
    (re.compile(r"\bБіз қарастырдық\b"), "Қарастырылды"),
    (re.compile(r"\bБіз зерттедік\b"), "Зерттелді"),
    (re.compile(r"\bя считаю\b"), "считается"),
    (re.compile(r"\bЯ вважаю\b"), "вважається"),
)

_BULLET_LINE = re.compile(r"^[-•*▪–—]\s+(.+)$")
_NUMBERED_LINE = re.compile(r"^(\d+)[.)]\s+(.+)$")
_HEADING_LINE = re.compile(r"^#{1,6}\s+")


def normalize_lists(text: str) -> str:
    if not text:
        return text

    lines = text.splitlines()
    result = []
    for line in lines:
        stripped = line.strip()
        if not stripped:
            result.append("")
            continue

        heading = _HEADING_LINE.match(stripped)
        if heading:
            result.append(_HEADING_LINE.sub("", stripped))
            continue

        bullet = _BULLET_LINE.match(stripped)
        if bullet:
            result.append(f"- {bullet.group(1).strip()}")
            continue

        numbered = _NUMBERED_LINE.match(stripped)
        if numbered:
            result.append(f"{numbered.group(1)}. {numbered.group(2).strip()}")
            continue

        result.append(line.rstrip())

    return "\n".join(result).strip()


def _strip_cliches_local(text: str) -> str:
    text = _CLICHE_PATTERN.sub("", text)
    for pattern, replacement in _IMPERSONAL_REPLACEMENTS:
        text = pattern.sub(replacement, text)
    return text


def _estimate_max_tokens(text: str) -> int:
    estimated = len(text) // 2 + 400
    return effective_max_tokens(min(EDITOR_MAX_TOKENS, max(800, estimated)))


class AcademicEditor:
    def __init__(self, client: Optional[OpenAI] = None):
        self.client = client or OpenAI(
            api_key=OPENROUTER_API_KEY,
            base_url=OPENROUTER_BASE_URL,
        )

    def _ai_edit(
        self,
        text: str,
        section_title: str,
        previous_context: str,
        task_type: str,
    ) -> str:
        lang = LANG[LANGUAGE]
        context_block = ""
        if previous_context and task_type in ("subsection", "conclusion"):
            context_block = lang["editor_context_block"].format(
                previous_context=previous_context,
            )

        user_prompt = lang["editor_user"].format(
            section_title=section_title or "—",
            task_type=task_type,
            context_block=context_block,
            text=text,
        )

        max_tokens = _estimate_max_tokens(text)
        for attempt in range(3):
            try:
                response = self.client.chat.completions.create(
                    model=MODEL_NAME,
                    messages=[
                        {"role": "system", "content": lang["editor_system"]},
                        {"role": "user", "content": user_prompt},
                    ],
                    temperature=EDITOR_TEMPERATURE,
                    max_tokens=max_tokens,
                )
                edited = response.choices[0].message.content.strip()
                if not edited:
                    raise ValueError("AI-редактор вернул пустой ответ")
                return edited
            except Exception as e:
                if is_insufficient_credits_error(e):
                    cap = update_token_cap_from_error(e)
                    disable_ai_editor()
                    if cap and attempt < 2:
                        max_tokens = cap
                        logger.info(f"Повтор вычитки с max_tokens={max_tokens}...")
                        continue
                raise

    def clean(
        self,
        text: str,
        *,
        section_title: str = "",
        previous_context: str = "",
        task_type: str = "subsection",
        use_ai: bool = True,
    ) -> str:
        if not text or not text.strip():
            return text

        text = clean_text(text)
        text = _strip_cliches_local(text)
        text = normalize_lists(text)

        if use_ai and USE_AI_EDITOR and task_type != "references" and is_ai_editor_enabled():
            try:
                logger.info(f"AI-вычитка раздела «{section_title}»...")
                text = self._ai_edit(text, section_title, previous_context, task_type)
            except Exception as e:
                if is_insufficient_credits_error(e):
                    disable_ai_editor()
                logger.warning(f"AI-редактор недоступен, применена локальная вычитка: {e}")

        text = normalize_lists(text)
        return clean_text(text)


_default_editor: Optional[AcademicEditor] = None


def clean_academic_text(
    text: str,
    *,
    section_title: str = "",
    previous_context: str = "",
    task_type: str = "subsection",
    use_ai: bool = True,
    client: Optional[OpenAI] = None,
) -> str:
    global _default_editor
    if client is not None:
        return AcademicEditor(client).clean(
            text,
            section_title=section_title,
            previous_context=previous_context,
            task_type=task_type,
            use_ai=use_ai,
        )

    if _default_editor is None:
        _default_editor = AcademicEditor()
    return _default_editor.clean(
        text,
        section_title=section_title,
        previous_context=previous_context,
        task_type=task_type,
        use_ai=use_ai,
    )
