import json
import logging
import os
from typing import Optional

logger = logging.getLogger(__name__)

SPECIAL_SECTIONS = ("introduction", "conclusion", "references")


class StateManager:
    def __init__(self, path: str = "progress.json"):
        self.path = path
        self.data = self._load()
        self._normalize()

    def _load(self) -> dict:
        if not os.path.exists(self.path):
            raise FileNotFoundError(f"Файл {self.path} не найден. Сначала сгенерируй план через planner.py")
        with open(self.path, "r", encoding="utf-8") as f:
            return json.load(f)

    def _normalize(self):
        for chapter in self.data.get("chapters", []):
            subs = []
            for s in chapter.get("subsections", []):
                if isinstance(s, str):
                    subs.append({"title": s})
                else:
                    subs.append(s)
            chapter["subsections"] = subs
        self._save()

    def _save(self):
        with open(self.path, "w", encoding="utf-8") as f:
            json.dump(self.data, f, ensure_ascii=False, indent=2)

    def _section_text_key(self, section: str) -> str:
        return f"{section}_text"

    def _has_text(self, key: str) -> bool:
        return bool(self.data.get(key, "").strip())

    def _find_current(self) -> Optional[dict]:
        for ci, chapter in enumerate(self.data.get("chapters", [])):
            for si, sub in enumerate(chapter.get("subsections", [])):
                if not sub.get("text", "").strip():
                    return {"type": "subsection", "ci": ci, "si": si}

        for section in SPECIAL_SECTIONS:
            if not self._has_text(self._section_text_key(section)):
                return {"type": section}

        return None

    def get_title(self) -> str:
        return self.data.get("title", "")

    def total_subsections(self) -> int:
        count = 0
        for ch in self.data.get("chapters", []):
            count += len(ch.get("subsections", []))
        return count + len(SPECIAL_SECTIONS)

    def completed_count(self) -> int:
        count = 0
        for ch in self.data.get("chapters", []):
            for sub in ch.get("subsections", []):
                if sub.get("text", "").strip():
                    count += 1
        for section in SPECIAL_SECTIONS:
            if self._has_text(self._section_text_key(section)):
                count += 1
        return count

    def get_current_task(self) -> Optional[dict]:
        task = self._find_current()
        if task is None:
            return None

        if task["type"] == "subsection":
            chapter = self.data["chapters"][task["ci"]]
            sub = chapter["subsections"][task["si"]]
            return {
                "type": "subsection",
                "chapter_title": chapter["title"],
                "section_title": sub["title"],
            }

        section_title = self.data.get(task["type"], task["type"])
        return {
            "type": task["type"],
            "chapter_title": "",
            "section_title": section_title,
        }

    def _get_last_subsection_text(self) -> str:
        chapters = self.data.get("chapters", [])
        if not chapters:
            return ""
        last_chapter = chapters[-1]
        subs = last_chapter.get("subsections", [])
        if not subs:
            return ""
        return subs[-1].get("text", "")

    def get_previous_text(self, word_limit: int = 300) -> str:
        task = self._find_current()
        if task is None:
            return ""

        if task["type"] == "subsection":
            ci, si = task["ci"], task["si"]
            if si > 0:
                prev_sub = self.data["chapters"][ci]["subsections"][si - 1]
            elif ci > 0:
                prev_chapter = self.data["chapters"][ci - 1]
                prev_sub = prev_chapter["subsections"][-1]
            else:
                return ""
            prev_text = prev_sub.get("text", "")
        elif task["type"] == "introduction":
            return ""
        elif task["type"] == "conclusion":
            prev_text = self.data.get("introduction_text", "") or self._get_last_subsection_text()
        elif task["type"] == "references":
            prev_text = (
                self.data.get("conclusion_text", "")
                or self.data.get("introduction_text", "")
                or self._get_last_subsection_text()
            )
        else:
            return ""

        if not prev_text:
            return ""

        words = prev_text.split()
        if len(words) <= word_limit:
            return prev_text
        return " ".join(words[-word_limit:])

    def update_current_subsection(self, text: str):
        task = self._find_current()
        if task is None:
            raise RuntimeError("Нет незаполненных разделов")

        if task["type"] == "subsection":
            ci, si = task["ci"], task["si"]
            self.data["chapters"][ci]["subsections"][si]["text"] = text
        else:
            self.data[self._section_text_key(task["type"])] = text

        self._save()
