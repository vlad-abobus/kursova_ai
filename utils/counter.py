import json
import os

_COUNTER_FILE = "counter.json"


def get_visit_count() -> int:
    try:
        with open(_COUNTER_FILE, "r", encoding="utf-8") as f:
            data = json.load(f)
            return data.get("visits", 0)
    except (FileNotFoundError, json.JSONDecodeError):
        return 0


def increment_visit_count() -> int:
    count = get_visit_count() + 1
    with open(_COUNTER_FILE, "w", encoding="utf-8") as f:
        json.dump({"visits": count}, f, ensure_ascii=False, indent=2)
    return count
