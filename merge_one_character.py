"""从 Mooncell 单独抓取一名从者，合并进 data/raw/fgo.json（去掉同名旧记录后追加）。"""

from __future__ import annotations

import argparse
import json
import sys
from pathlib import Path

from crawler.crawl_character import crawl_character

DEFAULT_JSON = Path("data/raw/fgo.json")


def main() -> None:
    p = argparse.ArgumentParser(description="单独重跑一名从者并写入 fgo.json")
    p.add_argument("name", nargs="?", default="斋藤一", help="Wiki 页面标题（从者名）")
    p.add_argument(
        "--json-path",
        type=Path,
        default=DEFAULT_JSON,
        help=f"数据集路径（默认 {DEFAULT_JSON}）",
    )
    args = p.parse_args()
    name: str = args.name
    path: Path = args.json_path

    if not path.is_file():
        print(f"找不到文件: {path}", file=sys.stderr)
        sys.exit(1)

    with path.open(encoding="utf-8") as f:
        data: list[dict] = json.load(f)

    print(f"抓取: {name} …")
    new_items = crawl_character(name)
    if not new_items:
        print("未得到任何记录（可能仍失败或页面无数据），不修改 JSON。", file=sys.stderr)
        sys.exit(2)

    # 去掉该页面对应的旧记录：列表名 + 真名替换后的 character
    remove_chars = {name}
    remove_chars.update(x["character"] for x in new_items)

    before = len(data)
    data = [x for x in data if x.get("character") not in remove_chars]
    removed = before - len(data)
    data.extend(new_items)

    with path.open("w", encoding="utf-8") as f:
        json.dump(data, f, ensure_ascii=False, indent=2)

    print(f"完成: 删除旧记录 {removed} 条，新增 {len(new_items)} 条，当前共 {len(data)} 条。")


if __name__ == "__main__":
    main()
