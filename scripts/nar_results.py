#!/usr/bin/env python3
"""地方競馬情報サイト（keiba.go.jp）の「レース成績表」のHTMLを読む。

使い方: python scripts/nar_results.py <HTML>... > out.json
"""
import json
import re
import sys
from pathlib import Path

from bs4 import BeautifulSoup


def _t(el) -> str:
    return re.sub(r"\s+", " ", el.get_text(" ", strip=True)) if el else ""


def _f(s):
    try:
        return float(str(s).replace(",", ""))
    except ValueError:
        return None


def parse(html: str) -> dict | None:
    soup = BeautifulSoup(html, "html.parser")
    text = soup.get_text("\n", strip=True)
    m = re.search(r"(\d{4})年(\d+)月(\d+)日（.）\s*(.+?)\s*第(\d+)競走", text)
    if not m:
        return None
    c = re.search(r"(ダート|芝)\s*(\d+)ｍ（(.+?)）\s*天候：(\S+)\s*馬場：(\S+)", text)
    head = next((th for th in soup.find_all("th") if _t(th).startswith("着順")), None)
    if not head:
        return None
    # 列は年によって違う（馬齢・Rt の有無）ので、見出しから位置を決める
    cols = [re.sub(r"\s", "", _t(th)) for th in head.find_parent("tr").find_all("th")]
    rows = []
    for tr in soup.select("tr.tBorder"):
        td = tr.find_all("td")
        if len(td) != len(cols) or not tr.select_one(".horseName"):
            continue
        g = {k: v for k, v in zip(cols, td)}

        def col(p):
            return _t(next((v for k, v in g.items() if k.startswith(p)), None))
        a = tr.select_one(".horseName a")
        code = re.search(r"k_lineageLoginCode=(\d+)", a["href"]) if a else None
        w = re.match(r"(\d+)\s*\(([-+±]?\d+)\)", col("馬体重"))
        pos = col("着順")
        rows.append({"pos": int(pos) if pos.isdigit() else pos, "waku": int(_f(col("枠")) or 0), "num": int(_f(col("馬番")) or 0),
                     "name": col("馬名"), "belong": col("所属"), "sexage": col("性齢").replace(" ", ""),
                     "carry": _f(col("負担")), "jockey": re.sub(r"\s*（.*", "", col("騎手")), "trainer": col("調教師"),
                     "weight": int(w[1]) if w else None, "weight_diff": int(w[2]) if w else None,
                     "time": col("タイム"), "margin": col("着差"), "last3f": _f(col("上がり")), "corners": col("コーナー"),
                     "pop": int(_f(col("人気")) or 0) or None, "odds": _f(col("単勝")), "code": code[1] if code else None})
    title = next((_t(h) for h in soup.find_all(["h3", "h4", "p", "span", "div"]) if "第" in _t(h) and "回" in _t(h) and len(_t(h)) < 60), "")
    return {"date": f"{m[1]}-{int(m[2]):02d}-{int(m[3]):02d}", "venue": m[4].replace("　", "").replace(" ", ""), "race_no": int(m[5]), "title": title,
            "surface": c[1] if c else "", "dist": int(c[2]) if c else None, "course": c[3] if c else "",
            "weather": c[4] if c else "", "going": c[5] if c else "", "rows": rows}


if __name__ == "__main__":
    print(json.dumps([r for p in sys.argv[1:] if (r := parse(Path(p).read_text(encoding="utf-8")))], ensure_ascii=False, indent=1))
