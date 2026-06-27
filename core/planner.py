import json
import logging

from openai import OpenAI

from config import (
    LANG, LANGUAGE, NUM_CHAPTERS,
    OPENROUTER_API_KEY, OPENROUTER_BASE_URL, MODEL_NAME,
)

logging.basicConfig(level=logging.INFO, format="%(levelname)s: %(message)s")
logger = logging.getLogger(__name__)


class CourseworkPlanner:
    def __init__(self):
        self.client = OpenAI(api_key=OPENROUTER_API_KEY, base_url=OPENROUTER_BASE_URL)

    def generate_plan(self, topic: str, requirements: str = "") -> dict:
        lang = LANG[LANGUAGE]
        extra = lang["generate_plan_extra"].format(chapters=NUM_CHAPTERS)
        requirements_text = requirements or lang["plan_no_requirements"]

        user_prompt = lang["plan_user_prompt"].format(
            topic=topic,
            requirements=requirements_text,
            extra=extra,
            chapter_label=lang["chapter_label"],
            intro_title=lang["intro_title"],
            conclusion_title=lang["conclusion_title"],
            references_title=lang["references_title"],
        )

        try:
            response = self.client.chat.completions.create(
                model=MODEL_NAME,
                messages=[
                    {"role": "system", "content": lang["architect_system"]},
                    {"role": "user", "content": user_prompt},
                ],
                temperature=0.7,
                max_tokens=2000,
            )

            raw = response.choices[0].message.content.strip()
            raw = self._clean_json(raw)
            plan = json.loads(raw)

            title = plan.get("title", "")
            chapters = plan.get("chapters", [])
            if not title or not chapters:
                raise ValueError("Ответ API не содержит обязательных полей title или chapters")

            plan["introduction"] = lang["intro_title"]
            plan["conclusion"] = lang["conclusion_title"]
            plan["references"] = lang["references_title"]

            return plan

        except json.JSONDecodeError as e:
            logger.error(f"API вернул невалидный JSON: {e}")
            logger.error(f"Сырой ответ: {raw[:500]}")
            raise
        except Exception as e:
            logger.error(f"Ошибка при генерации плана: {e}")
            raise

    @staticmethod
    def _clean_json(raw: str) -> str:
        raw = raw.strip()
        if raw.startswith("```"):
            lines = raw.splitlines()
            if lines[0].startswith("```"):
                lines = lines[1:]
            if lines and lines[-1].strip() == "```":
                lines = lines[:-1]
            raw = "\n".join(lines).strip()
        return raw

    def save_plan(self, plan: dict, path: str = "progress.json") -> None:
        with open(path, "w", encoding="utf-8") as f:
            json.dump(plan, f, ensure_ascii=False, indent=2)
        logger.info(f"План сохранён в {path}")


if __name__ == "__main__":
    print("=== Генератор структуры курсовой работы ===\n")
    topic = input("Введите тему курсовой работы: ").strip()
    if not topic:
        logger.error("Тема не может быть пустой")
        exit(1)

    requirements = input("Введите требования (или оставьте пустым): ").strip()

    planner = CourseworkPlanner()

    try:
        plan = planner.generate_plan(topic, requirements)
        print(f"\nНазвание: {plan['title']}")
        print(f"\n{plan['introduction']}")
        for ch in plan["chapters"]:
            print(f"\n  {ch['title']}")
            for sub in ch.get("subsections", []):
                print(f"    - {sub}")
        print(f"\n{plan['conclusion']}")
        print(f"{plan['references']}")
        planner.save_plan(plan)
    except Exception:
        logger.error("Не удалось сгенерировать план. Проверьте API-ключ OpenRouter в config.py или переменную OPENROUTER_API_KEY.")
        exit(1)
