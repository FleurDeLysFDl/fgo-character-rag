"""crawler.character_list

通过 Mooncell 的 MediaWiki API (`https://fgo.wiki/api.php`) 获取从者列表。
"""

from __future__ import annotations

import requests

API_URL = "https://fgo.wiki/api.php"
# 通过分类抓取最稳定：分类:从者
SERVANT_CATEGORY = "分类:从者"


def get_character_list() -> list[str]:
    chars: list[str] = []
    cmcontinue: str | None = None

    while True:
        params = {
            "action": "query",
            "format": "json",
            "list": "categorymembers",
            "cmtitle": SERVANT_CATEGORY,
            "cmnamespace": 0,  # 只要主命名空间条目
            "cmlimit": 500,
        }
        if cmcontinue:
            params["cmcontinue"] = cmcontinue

        r = requests.get(
            API_URL,
            params=params,
            headers={"User-Agent": "Mozilla/5.0"},
            timeout=30,
        )
        r.raise_for_status()
        payload = r.json()
        if "error" in payload:
            raise RuntimeError(f"API error: {payload['error']}")

        members = payload.get("query", {}).get("categorymembers", [])
        chars.extend(m["title"] for m in members if "title" in m)

        cmcontinue = payload.get("continue", {}).get("cmcontinue")
        if not cmcontinue:
            break

    return sorted(set(chars))


if __name__ == "__main__":

    chars = get_character_list()

    print(len(chars))

    print(chars[:20])
