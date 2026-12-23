#!/usr/bin/env python3
"""year_summary.py の出力に、騎手・調教師のフルネームと読み（カタカナ）を足す。

netkeiba の結果表は「大野」「美浦 新開」のような省略名なので、ID から db.netkeiba.com の
プロフィールページを引いて「大野拓弥（オオノタクヤ）」にする。読みは読み上げの確認にも使う。
使い方: python scripts/year_names.py <summary.json>（上書き）
"""
import json
import re
import sys
import time
from pathlib import Path

import requests

HEADERS = {"User-Agent": "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 "
                         "(KHTML, like Gecko) Chrome/124.0.0.0 Safari/537.36"}


def profile(kind: str, pid: str) -> tuple[str, str]:
    for k in range(3):
        try:
            r = requests.get(f"https://db.netkeiba.com/{kind}/{pid}/", headers=HEADERS, timeout=30)
            r.encoding = r.apparent_encoding
            m = re.search(r'<div class="Name">(.*?)</div>', r.text, re.S)
            if m:
                t = re.sub(r"\s+", " ", re.sub(r"<[^>]+>|&nbsp;", " ", m.group(1))).strip()
                mm = re.match(r"(\S+)\s*[（(]([ァ-ヴー・\s]+)[)）]", t)
                if mm:
                    return mm.group(1), mm.group(2).replace(" ", "")
        except requests.RequestException:
            pass
        time.sleep(3 * (k + 1))
    return "", ""


def main() -> None:
    p = Path(sys.argv[1])
    d = json.loads(p.read_text(encoding="utf-8"))
    cache = {}
    for key, kind in (("jockey_win", "jockey"), ("jockey_place", "jockey"), ("jockey_most_wins", "jockey"),
                      ("trainer_win", "trainer"), ("trainer_place", "trainer")):
        for row in d.get(key, []):
            ck = (kind, row["id"])
            if ck not in cache:
                cache[ck] = profile(kind, row["id"])
                time.sleep(1.0)
            row["full"], row["kana"] = cache[ck]
            if not row["full"]:
                print(f"  名前が取れない: {kind} {row['id']} {row['name']}")
    p.write_text(json.dumps(d, ensure_ascii=False, indent=1), encoding="utf-8")
    print(f"名前を {len(cache)} 件引いた")


if __name__ == "__main__":
    main()
