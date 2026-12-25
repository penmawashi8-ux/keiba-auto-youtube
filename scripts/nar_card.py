#!/usr/bin/env python3
"""地方競馬情報サイト（keiba.go.jp）の「出馬表」（DebaTable）のHTMLから枠順を読む。

使い方: python scripts/nar_card.py <HTML> > out.json
"""
import json
import re
import sys
from pathlib import Path

from bs4 import BeautifulSoup


def parse(html: str) -> dict:
    soup = BeautifulSoup(html, "html.parser")
    text = soup.get_text("\n", strip=True)
    m = re.search(r"(\d{4})年(\d+)月(\d+)日（.）\s*(.+?)\s*第(\d+)競走\s*(\d+:\d+)発走", text)
    rows, waku = [], None
    for a in soup.select("a.horseName"):
        tr = a.find_parent("tr")
        w = tr.select_one("td.courseNum")             # 同じ枠の2頭目には枠番の欄が無い
        waku = int(w.get_text(strip=True)) if w else waku
        j = tr.select_one("a.jockeyName")
        area = j.select_one(".jockeyarea")
        area = area.extract().get_text(strip=True).strip("（）") if area else ""
        rows.append({"waku": waku, "num": int(tr.select_one("td.horseNum").get_text(strip=True)), "name": a.get_text(strip=True),
                     "code": re.search(r"Code=(\d+)", a["href"])[1], "jockey": j.get_text(strip=True), "jockey_area": area})
    return {"date": f"{m[1]}-{int(m[2]):02d}-{int(m[3]):02d}", "venue": re.sub(r"\s", "", m[4]), "race_no": int(m[5]), "post": m[6], "rows": rows}


if __name__ == "__main__":
    print(json.dumps(parse(Path(sys.argv[1]).read_text(encoding="utf-8")), ensure_ascii=False, indent=1))
