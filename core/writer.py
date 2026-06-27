import logging
import random
import time

from openai import OpenAI

from config import (
    LANG, LANGUAGE, WORDS_PER_SECTION,
    OPENROUTER_API_KEY, OPENROUTER_BASE_URL, MODEL_NAME,
    WRITER_MAX_TOKENS, REFERENCES_MAX_TOKENS, USE_AI_EDITOR,
)
from utils.api_budget import (
    effective_max_tokens,
    get_token_cap,
    is_insufficient_credits_error,
    update_token_cap_from_error,
)
from utils.state_manager import StateManager
from utils.text_cleaner import clean_text
from utils.academic_editor import clean_academic_text

logging.basicConfig(level=logging.INFO, format="%(levelname)s: %(message)s")
logger = logging.getLogger(__name__)


class AgenticWriter:
    def __init__(self, state_manager: StateManager):
        self.state = state_manager
        self.client = OpenAI(api_key=OPENROUTER_API_KEY, base_url=OPENROUTER_BASE_URL)

    def _build_prompt(self, task: dict) -> str:
        lang = LANG[LANGUAGE]
        prev_text = self.state.get_previous_text(word_limit=150)
        task_type = task["type"]
        section_title = task["section_title"]

        parts = [
            f"{lang['writer_prefix']} «{self.state.get_title()}».",
            "",
        ]

        if task_type == "subsection":
            parts.extend([
                f"{lang['writer_chapter_label']}: «{task['chapter_title']}»",
                f"{lang['writer_section_label']}: «{section_title}»",
                "",
                lang["writer_body"].format(words_per_section=WORDS_PER_SECTION),
            ])
        elif task_type == "introduction":
            parts.append(
                lang["writer_intro"].format(
                    section_title=section_title,
                    words_per_section=WORDS_PER_SECTION,
                )
            )
        elif task_type == "conclusion":
            parts.append(
                lang["writer_conclusion"].format(
                    section_title=section_title,
                    words_per_section=WORDS_PER_SECTION,
                )
            )
        elif task_type == "references":
            parts.append(
                lang["writer_references"].format(section_title=section_title)
            )

        if prev_text:
            parts.extend([
                "",
                lang["writer_prev"],
                prev_text,
            ])
        return "\n".join(parts)

    def _max_tokens_for_task(self, task: dict) -> int:
        if task["type"] == "references":
            return REFERENCES_MAX_TOKENS
        return WRITER_MAX_TOKENS

    def _call_api(self, prompt: str, max_tokens: int):
        return self.client.chat.completions.create(
            model=MODEL_NAME,
            messages=[{"role": "user", "content": prompt}],
            temperature=0.7,
            max_tokens=max_tokens,
        )

    def _generate_text(self, prompt: str, max_tokens: int) -> str:
        max_tokens = effective_max_tokens(max_tokens)

        for attempt in range(4):
            try:
                response = self._call_api(prompt, max_tokens)
                choice = response.choices[0]
                text = choice.message.content.strip()
                finish_reason = getattr(choice, "finish_reason", None)

                if finish_reason == "length":
                    increased = effective_max_tokens(max_tokens + 1024)
                    if increased > max_tokens:
                        logger.warning(
                            f"Ответ обрезан (max_tokens={max_tokens}), "
                            f"повтор с лимитом {increased}..."
                        )
                        response = self._call_api(prompt, increased)
                        text = response.choices[0].message.content.strip()
                    else:
                        logger.warning(
                            "Ответ обрезан, но увеличить max_tokens нельзя — "
                            "недостаточно кредитов"
                        )

                return text

            except Exception as e:
                if is_insufficient_credits_error(e):
                    cap = update_token_cap_from_error(e)
                    if cap and attempt < 3:
                        max_tokens = cap
                        logger.info(f"Повтор генерации с max_tokens={max_tokens}...")
                        continue
                raise

        raise RuntimeError("Не удалось сгенерировать текст после нескольких попыток")

    def run(self, progress_callback=None):
        total = self.state.total_subsections()
        cap = get_token_cap()
        cap_info = f", cap={cap}" if cap else ""
        logger.info(
            f"Всего разделов для генерации: {total} | "
            f"writer_max_tokens={WRITER_MAX_TOKENS}{cap_info} | "
            f"ai_editor={'вкл' if USE_AI_EDITOR else 'выкл (экономия кредитов)'}"
        )

        while True:
            task = self.state.get_current_task()
            if task is None:
                logger.info("Все разделы готовы! Генерация завершена.")
                break

            section_title = task["section_title"]
            done = self.state.completed_count()
            logger.info(f"[{done + 1}/{total}] Генерация «{section_title}»...")

            prompt = self._build_prompt(task)
            max_tokens = self._max_tokens_for_task(task)

            try:
                text = self._generate_text(prompt, max_tokens)
            except Exception as e:
                logger.error(f"Ошибка API при генерации «{section_title}»: {e}")
                if is_insufficient_credits_error(e):
                    logger.error(
                        "Пополните баланс OpenRouter: https://openrouter.ai/settings/credits"
                    )
                logger.info("Повтор через 10 секунд...")
                time.sleep(10)
                continue

            text = clean_text(text)
            if not text.strip():
                logger.warning(f"Пустой ответ для «{section_title}», повтор через 10 секунд...")
                time.sleep(10)
                continue

            logger.info(f"Вычитка «{section_title}»...")
            text = clean_academic_text(
                text,
                section_title=section_title,
                previous_context=self.state.get_previous_text(word_limit=150),
                task_type=task["type"],
                client=self.client,
                use_ai=USE_AI_EDITOR,
            )
            if not text.strip():
                logger.warning(f"Пустой ответ для «{section_title}», повтор через 10 секунд...")
                time.sleep(10)
                continue

            self.state.update_current_subsection(text)
            completed = self.state.completed_count()
            logger.info(f"[{completed}/{total}] «{section_title}» готов.")

            if progress_callback:
                progress_callback(section_title, completed, total)

            if self.state.get_current_task() is not None:
                delay = random.uniform(2, 3)
                logger.debug(f"Пауза {delay:.1f} сек...")
                time.sleep(delay)

        logger.info(f"Курсовая сохранена в {self.state.path}")


if __name__ == "__main__":
    import sys

    path = sys.argv[1] if len(sys.argv) > 1 else "progress.json"
    writer = AgenticWriter(StateManager(path))
    writer.run()
