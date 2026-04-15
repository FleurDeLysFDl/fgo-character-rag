"""crawler.crawl_character"""

from __future__ import annotations

import re
import urllib.parse

import requests
from bs4 import BeautifulSoup

from utils.cleaner import drop_unlock_prefix, strip_japanese

API_URL = "https://fgo.wiki/api.php"
headers = {"User-Agent": "Mozilla/5.0"}
# Wiki 偶发较慢，全量抓取时建议 ≥60
REQUEST_TIMEOUT = 60
BLOCK_PHRASE = "请升级浏览器"
CHINESE_RANGE = ("\u4e00", "\u9fff")


def get_page_by_title(page_title: str) -> BeautifulSoup:
    r = requests.get(
        API_URL,
        params={
            "action": "parse",
            "format": "json",
            "page": page_title,
            "prop": "text",
            "redirects": 1,
        },
        headers=headers,
        timeout=REQUEST_TIMEOUT,
    )
    r.raise_for_status()
    payload = r.json()
    if "error" in payload:
        raise RuntimeError(f"API error: {payload['error']}")

    html = payload["parse"]["text"]["*"]
    return BeautifulSoup(html, "lxml")


def get_wikitext_by_title(page_title: str) -> str:
    r = requests.get(
        API_URL,
        params={
            "action": "parse",
            "format": "json",
            "page": page_title,
            "prop": "wikitext",
            "redirects": 1,
        },
        headers=headers,
        timeout=REQUEST_TIMEOUT,
    )
    r.raise_for_status()
    payload = r.json()
    if "error" in payload:
        raise RuntimeError(f"API error: {payload['error']}")
    return payload["parse"]["wikitext"]["*"]


_TRUE_NAME_UNLOCK_RE = re.compile(r"^\|\s*真名解放\s*=\s*(?P<val>.+?)\s*$", re.MULTILINE)
_ZH_NAME_RE = re.compile(r"^\|\s*中文名\s*=\s*(?P<val>.+?)\s*$", re.MULTILINE)


def _strip_wiki_markup(text: str) -> str:
    # [[Title|Label]] -> Label ; [[Title]] -> Title
    text = re.sub(r"\[\[([^\]|]+)\|([^\]]+)\]\]", r"\2", text)
    text = re.sub(r"\[\[([^\]]+)\]\]", r"\1", text)
    # {{heimu|X}} / {{...|X}} -> X (take last pipe segment)
    text = re.sub(r"\{\{[^{}|]*\|([^{}]+)\}\}", r"\1", text)
    # remove remaining braces/brackets
    text = text.replace("{", "").replace("}", "").replace("[", "").replace("]", "")
    return _normalize_text(text)


def get_true_name(name: str) -> str | None:
    wt = get_wikitext_by_title(name)
    unlock = _TRUE_NAME_UNLOCK_RE.search(wt)
    if not unlock:
        return None
    v = _strip_wiki_markup(unlock.group("val")).lower()
    if v not in ("yes", "y", "1", "true"):
        return None

    m = _ZH_NAME_RE.search(wt)
    if not m:
        return None

    val = _strip_wiki_markup(m.group("val"))
    return val or None
def _has_chinese(text: str) -> bool:
    lo, hi = CHINESE_RANGE
    return any(lo <= c <= hi for c in text)


def _normalize_text(text: str) -> str:
    return " ".join(text.split()).strip()


def _clean_body_text(text: str) -> str:
    """资料/详情：去解锁前缀后再去日语假名。"""
    return strip_japanese(drop_unlock_prefix(text))


def _is_block_text(text: str) -> bool:
    # 有时会出现“请升级 浏览器。”这种带空格/标点的变体
    compact = re.sub(r"\s+", "", text)
    compact = compact.replace("。", "").replace(".", "")
    return BLOCK_PHRASE in compact


def _extract_section_text_by_headline(soup: BeautifulSoup, headline: str) -> str | None:
    """Extract text under a heading with given headline until next heading of same/higher level."""
    span = soup.select_one(f"span.mw-headline#{headline}, span.mw-headline[id='{headline}']")
    if not span:
        # fallback by displayed text (some pages use same label but different id)
        span = next((s for s in soup.select("span.mw-headline") if s.get_text(strip=True) == headline), None)
    if not span:
        return None

    heading = span.find_parent(["h1", "h2", "h3", "h4"])
    if not heading:
        return None

    parts: list[str] = []
    for sib in heading.find_all_next():
        if sib == heading:
            continue
        if sib.name in ("h1", "h2", "h3", "h4"):
            break
        # 跳过导航/脚本/无意义块
        if sib.name in ("script", "style"):
            continue
        txt = sib.get_text("\n", strip=True)
        if not txt:
            continue
        if _is_block_text(txt):
            continue
        parts.append(txt)

    joined = "\n".join(parts).strip()
    return joined or None


def crawl_profile(name):

    soup = get_page_by_title(name)

    data = []

    tables = soup.find_all("table")

    for t in tables:

        text = t.get_text("\n",strip=True)

        if _is_block_text(text):
            continue

        if "个人资料" in text:
            t = _clean_body_text(text)
            if t:
                data.append(
                    {
                        "character": name,
                        "type": "profile",
                        "text": t,
                    }
                )

    return data


def crawl_profile_pages(name: str):
    """抓取主页面中 `个人资料1-6` 等分段文本（如果存在）。"""
    soup = get_page_by_title(name)
    data: list[dict] = []

    # Mooncell 常把“个人资料1-6/角色详情”等做成 Tab（如 tabber/tabbertab），不一定是页面标题
    for i in range(1, 7):
        key = f"个人资料{i}"
        tab = (
            soup.find(id=f"tabber-{key}")
            or soup.find(attrs={"title": key})
            or soup.find(attrs={"data-title": key})
        )
        if tab:
            txt = _clean_body_text(tab.get_text("\n", strip=True))
            if txt and not _is_block_text(txt):
                data.append({"character": name, "type": f"profile_{i}", "text": txt})

    # “角色详情”有时单独成段
    detail_tab = (
        soup.find(id="tabber-角色详情")
        or soup.find(attrs={"title": "角色详情"})
        or soup.find(attrs={"data-title": "角色详情"})
    )
    if detail_tab:
        detail = _clean_body_text(detail_tab.get_text("\n", strip=True))
        if detail and not _is_block_text(detail):
            data.append({"character": name, "type": "detail", "text": detail})
    else:
        detail = _extract_section_text_by_headline(soup, "角色详情")
        if detail:
            data.append({"character": name, "type": "detail", "text": _clean_body_text(detail)})

    return data


def _iter_voice_section_texts(soup: BeautifulSoup, section_name: str) -> list[str]:
    """从语音页按分区抓取文本（召唤/强化/个人空间）。"""
    # 用“包含关键词”定位分区标题（页面常见为“召唤与强化(...)”“个人空间(...)”等）
    span = next((s for s in soup.select("span.mw-headline") if section_name in s.get_text(strip=True)), None)
    if not span:
        return []
    heading = span.find_parent(["h2", "h3", "h4"])
    if not heading:
        return []

    texts: list[str] = []
    for node in heading.find_all_next():
        if node == heading:
            continue
        if node.name in ("h2", "h3", "h4"):
            break
        if node.name != "tr":
            continue

        tds = node.find_all("td")
        if len(tds) < 2:
            continue

        text = _normalize_text(tds[-1].get_text(" ", strip=True))
        if not text or _is_block_text(text):
            continue
        if _has_chinese(text):
            texts.append(text)

    return texts


_VOICE_PARAM_RE = re.compile(r"^\|(?P<key>.*?)(?P<idx>\d+)\s*=\s*(?P<val>.*)$")
_VOICE_SECTION_RE = re.compile(r"^==+\s*(?P<title>.+?)\s*==+\s*$")
_VOICE_TEXT_KEY_HINTS = ("台词", "台詞", "中文", "台词文本", "语音文本")


def _extract_voice_lines_from_wikitext_by_section(wikitext: str) -> dict[str, list[str]]:
    """从语音页 wikitext 中抽取台词，并按分区标题归类。

    语音页常用 `#invoke:VoiceTable|table`，每条语音的同一编号会出现多行参数：
    触发条件 / 日文 / 中文 / 音频。参数 key（如“条件”“日文”“台词”）在不同页面/模板下不固定，
    但同一编号会重复出现多行。这里用“包含中文字符”的那一行作为真正的台词。
    """
    result: dict[str, list[str]] = {}

    current_title = "unknown"
    # idx -> list of (key, val) encountered in order under current section
    bucket: dict[int, list[tuple[str, str]]] = {}

    def flush_section():
        if not bucket:
            return
        lines: list[str] = []
        for idx in sorted(bucket.keys()):
            items = bucket[idx]

            # 1) 优先匹配 key 中包含“台词/中文”等提示的字段
            cand = None
            for k, v in items:
                if any(h in k for h in _VOICE_TEXT_KEY_HINTS):
                    v = _normalize_text(v)
                    if v and _has_chinese(v) and not _is_block_text(v):
                        cand = v
                        break

            # 2) fallback：在所有值里选“更像句子”的那条（更长、中文占比更高）
            if not cand:
                scored: list[tuple[float, str]] = []
                for _, v in items:
                    v = _normalize_text(v)
                    if not v or _is_block_text(v) or not _has_chinese(v):
                        continue
                    chinese_cnt = sum(1 for ch in v if CHINESE_RANGE[0] <= ch <= CHINESE_RANGE[1])
                    score = chinese_cnt * 2 + len(v)
                    scored.append((score, v))
                if scored:
                    scored.sort(reverse=True)
                    cand = scored[0][1]

            if cand:
                lines.append(cand)
        if lines:
            result[current_title] = lines
        bucket.clear()

    for raw in wikitext.splitlines():
        line = raw.strip()
        msec = _VOICE_SECTION_RE.match(line)
        if msec:
            flush_section()
            current_title = msec.group("title").strip()
            continue

        m = _VOICE_PARAM_RE.match(line)
        if not m:
            continue
        try:
            idx = int(m.group("idx"))
        except ValueError:
            continue
        val = _normalize_text(m.group("val"))
        if not val:
            continue
        key = _normalize_text(m.group("key"))
        bucket.setdefault(idx, []).append((key, val))

    flush_section()
    return result


def crawl_voice(name):

    data: list[dict] = []

    # 优先用 wikitext 抽取真实台词，避免 HTML 播放器的“请升级浏览器”占位文案
    wt = get_wikitext_by_title(f"{name}/语音")
    sections = _extract_voice_lines_from_wikitext_by_section(wt)

    for title, lines in sections.items():
        typ = None
        if "个人空间" in title:
            typ = "voice_room"
        elif ("召唤" in title) or ("强化" in title):
            typ = "voice_summon_strengthen"

        # 只保留用户明确需要的两类
        if not typ:
            continue

        for text in lines:
            t = strip_japanese(text)
            if t:
                data.append({"character": name, "type": typ, "text": t})

    return data


def crawl_bond_ce(name: str):
    """抓取牵绊礼装的解说（如果能在主页面定位到礼装条目）。"""
    soup = get_page_by_title(name)

    # 常见位置：页面里有一个“牵绊礼装”折叠表格，链接在表格后续行的 <a href="/w/...">
    title = None
    bond_table: BeautifulSoup | None = None
    for table in soup.select("table"):
        header = table.find(["th", "td"], string=lambda s: isinstance(s, str) and "牵绊礼装" in s)
        if not header:
            continue
        a = table.find("a", href=True)
        if a and a["href"].startswith("/w/"):
            title = urllib.parse.unquote(a["href"].removeprefix("/w/"))
            bond_table = table
            break

    # 优先直接从该表格中抽取“解说”段，避免跳页与模板差异
    if bond_table is not None:
        lines = [ln.strip() for ln in bond_table.get_text("\n", strip=True).splitlines() if ln.strip()]
        if "解说" in lines:
            idx = lines.index("解说")
            explain_lines = lines[idx + 1 :]
            explain = "\n".join(explain_lines).strip()
            explain = strip_japanese(explain)
            if explain and not _is_block_text(explain):
                return [{"character": name, "type": "bond_ce_explain", "text": explain, "source": title or ""}]

    return []


def crawl_character(name):

    true_name = get_true_name(name) or name
    data: list[dict] = []

    data += crawl_profile(name)
    data += crawl_profile_pages(name)
    data += crawl_voice(name)
    data += crawl_bond_ce(name)

    if true_name and true_name != name:
        for item in data:
            item["character"] = true_name

    return data