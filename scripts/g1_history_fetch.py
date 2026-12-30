#!/usr/bin/env python3
"""JRA のG1の全着順（1984〜2007年）を「日本競馬G1ガイド」から集める（騎手の歴代記録の確認用。投稿はしない）。
race.netkeiba.com の日程は2008年からなので、それより前だけ。1ページごとに1秒あける。
使い方: python scripts/g1_history_fetch.py <開始年> <終了年> <出力jsonl>
"""
import json
import re
import sys
import time

import requests
from bs4 import BeautifulSoup

import year_results_fetch as Y

BASE = "https://www.g1-guide.com/search/race/"


def main():
    a, b, out = int(sys.argv[1]), int(sys.argv[2]), sys.argv[3]
    s = requests.Session()
    with open(out, "w", encoding="utf-8") as fp:
        for y in range(a, b + 1):
            ids = sorted({int(x) for x in re.findall(r"/search/race/detail/(\d+)", Y.get(s, f"{BASE}year/{y}"))})
            time.sleep(1)
            for i in ids:
                soup = BeautifulSoup(Y.get(s, f"{BASE}detail/{i}"), "html.parser")
                time.sleep(1)
                rows = [[c.get_text(" ", strip=True) for c in tr.find_all(["th", "td"])] for tr in soup.find_all("tr")]
                fp.write(json.dumps({"year": y, "id": i, "title": soup.title.get_text() if soup.title else "", "rows": rows}, ensure_ascii=False) + "\n")
                fp.flush()
            print(f"{y}: {len(ids)} レース", flush=True)


if __name__ == "__main__":
    main()
