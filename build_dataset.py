import json
from crawler.character_list import get_character_list
from crawler.crawl_character import crawl_character
from tqdm import tqdm

data = []

chars = get_character_list()

ok = 0
failed = 0

bar = tqdm(chars[:], desc="Crawling", unit="char", dynamic_ncols=True)  #爬取全部角色数据 
for c in bar:

    try:

        result = crawl_character(c)

        data.extend(result)
        ok += 1

        bar.set_postfix(ok=ok, failed=failed, current=c)

    except Exception as e:

        failed += 1
        bar.set_postfix(ok=ok, failed=failed, current=c)
        tqdm.write(f"[FAILED] {c}: {type(e).__name__}: {e}")


with open("data/raw/fgo.json","w",encoding="utf-8") as f:

    json.dump(data,f,ensure_ascii=False,indent=2)