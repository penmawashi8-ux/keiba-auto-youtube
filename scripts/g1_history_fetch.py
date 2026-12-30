#!/usr/bin/env python3
"""JRA 平地G1の全着順を年ごとに集める（騎手の歴代記録の確認用。投稿はしない）。
使い方: python scripts/g1_history_fetch.py <開始年> <終了年> <出力jsonl>
"""
import json
import re
import sys
import time

import requests
from bs4 import BeautifulSoup

import year_results_fetch as Y


def g1_ids(html: str) -> list[str]:
    ids = []
    for li in BeautifulSoup(html, "html.parser").select("li.RaceList_DataItem"):
        cls = {c for sp in li.find_all("span") for c in sp.get("class", [])}
        a = li.find("a", href=re.compile(r"race_id=\d{12}"))
        if "Icon_GradeType1" in cls and a:
            ids.append(re.search(r"race_id=(\d{12})", a["href"]).group(1))
    return ids


def main():
    a, b, out = int(sys.argv[1]), int(sys.argv[2]), sys.argv[3]
    s = requests.Session()
    with open(out, "w", encoding="utf-8") as fp:
        for y in range(a, b + 1):
            ds, n, names = Y.dates_of(s, y), 0, []
            for d in ds:
                ids = g1_ids(Y.get(s, Y.LIST.format(d=d)))
                time.sleep(0.8)
                for rid in ids:
                    r = Y.parse(Y.get(s, Y.RESULT.format(r=rid)), rid)
                    time.sleep(0.8)
                    if not r or not r["runners"]:
                        print(f"  結果なし {rid}")
                        continue
                    r["date"] = r["date"] or f"{d[:4]}-{d[4:6]}-{d[6:]}"
                    r.pop("payout", None)
                    fp.write(json.dumps(r, ensure_ascii=False) + "\n")
                    fp.flush()
                    n += 1
                    names.append(r["race_name"])
            print(f"{y}: 開催 {len(ds)} 日 / G1 {n} レース {' '.join(names)}", flush=True)


if __name__ == "__main__":
    main()
