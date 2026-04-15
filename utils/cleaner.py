"""utils.cleaner"""

import re

# 平假名、片假名、片假名扩展、半角片假名（去除后保留中文等）
_JAPANESE_KANA_RE = re.compile(
    r"[\u3040-\u309f\u30a0-\u30ff\u31f0-\u31ff\uff66-\uff9f]"
)


def strip_japanese(text: str) -> str:
    """去掉日语段落：从「第一个假名之前的那个换行符」起整段删除（含该换行及之后全部）。

    若首个假名所在行之前没有换行（首行内才出现假名），则只保留该行内第一个假名之前的部分。
    """
    if not text:
        return text
    m = _JAPANESE_KANA_RE.search(text)
    if not m:
        return text.strip()

    i = m.start()
    prev_nl = text.rfind("\n", 0, i)
    if prev_nl == -1:
        cut = text[:i]
    else:
        cut = text[:prev_nl]

    lines = [ln.strip() for ln in cut.splitlines()]
    lines = [ln for ln in lines if ln]
    out = "\n".join(lines)
    out = re.sub(r"[ \t]{2,}", " ", out)
    return out.strip()


def keep_chinese(text):
    return strip_japanese(text)


_UNLOCK_PREFIX_RE = re.compile(
    r"^\s*解锁条件\s*[:：]\s*[\s\S]{0,2000}?后开放\s*",
    re.MULTILINE,
)


def drop_unlock_prefix(text: str) -> str:
    """去除“解锁条件：…后开放”这类前置说明（常见于个人资料页）。"""
    if not text:
        return text
    cleaned = _UNLOCK_PREFIX_RE.sub("", text, count=1)
    return cleaned.lstrip()