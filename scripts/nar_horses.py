#!/usr/bin/env python3
"""地方競馬情報サイト（keiba.go.jp）の「競走成績」（HorseMarkInfo）のHTMLを読む。JRA・海外の成績も載っている。

使い方: python scripts/nar_horses.py <HTML>... > out.json
"""
import json
import re
import sys
from pathlib import Path

from bs4 import BeautifulSoup

KEYS = ["date", "venue", "race_no", "race", "cls", "dist", "weather", "going", "night", "field", "waku", "num", "pop", "pos",
        "time", "diff", "last3f", "weight", "jockey", "carry", "trainer", "prize", "rival"]


def parse(html: str, code: str = "") -> dict:
    soup = BeautifulSoup(html, "html.parser")
    text = soup.get_text("\n", strip=True)
    m = re.search(r"競馬場ガイド\n(\S+)\n(\S+)\n(\d+)\n", text)
    runs = []
    for tr in soup.find_all("tr"):
        td = [re.sub(r"\s+", " ", t.get_text(" ", strip=True)) for t in tr.find_all("td")]
        if not td or not re.fullmatch(r"\d{4}/\d\d/\d\d", td[0]):
            continue
        if len(td) != len(KEYS):
            sys.exit(f"列の数が違う {len(td)}: {td}")
        r = dict(zip(KEYS, td))
        r["date"] = r["date"].replace("/", "-")
        for k in ("race_no", "field", "waku", "num", "pop", "pos", "weight"):
            r[k] = int(r[k]) if r[k].isdigit() else (r[k] or None)
        r["prize"] = int(r["prize"].replace(",", "") or 0) if re.fullmatch(r"[\d,]*", r["prize"]) else r["prize"]
        runs.append(r)
    return {"name": m[1] if m else "", "sex": m[2] if m else "", "age": int(m[3]) if m else None, "code": code, "runs": runs}


if __name__ == "__main__":
    print(json.dumps([parse(Path(p).read_text(encoding="utf-8"), re.search(r"Code_(\d+)", p)[1]) for p in sys.argv[1:]],
                     ensure_ascii=False, indent=0))
