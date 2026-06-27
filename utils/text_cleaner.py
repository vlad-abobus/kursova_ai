import re


def clean_text(text: str) -> str:
    if not text:
        return text

    lines = text.splitlines()
    cleaned = []
    in_code_block = False
    prev_blank = False

    for line in lines:
        stripped = line.strip()
        is_code_fence = stripped.startswith("```")

        if is_code_fence:
            in_code_block = not in_code_block
            cleaned.append(line)
            prev_blank = False
            continue

        if in_code_block:
            cleaned.append(line)
            continue

        if not stripped:
            if prev_blank:
                continue
            prev_blank = True
            cleaned.append("")
            continue

        prev_blank = False
        normalized = re.sub(r" {2,}", " ", line)
        cleaned.append(normalized)

    result = "\n".join(cleaned)

    result = re.sub(r"\n{3,}", "\n\n", result)
    result = result.strip()

    return result
