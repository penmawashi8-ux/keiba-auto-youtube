#!/usr/bin/env python3
"""1年分の JRA 全レースの結果と払戻を netkeiba から集める（年末のまとめ動画用。投稿はしない）。

1. 開催日程（race.netkeiba.com/top/calendar.html）から開催日を集める
2. 開催日ごとのレース一覧（race_list_sub.html）からレースIDを集める
3. レースごとの結果ページ（race/result.html）から全出走馬と払戻を取る

取得済みのレースは出力ファイルに1行ずつ追記し、次の実行では取り直さない（途中で止まっても続きから）。
出力: <out>/races.jsonl  1行1レース
  {race_id, date, venue, race_no, race_name, surface, distance, going, n,
   runners: [{pos, waku, umaban, horse, horse_id, sexage, weight, jockey, jockey_id,
              trainer, trainer_id, odds, rank, last3f}],
   payout: {"単勝": [[組番, 円, 順番], ...], "複勝": [...], "枠連": ..., "3連単": ...}}
  ※ rank は単勝オッズの低い順の順番（netkeiba の列名は使わない）

使い方: python scripts/year_results_fetch.py <年> <出力フォルダ> [最大分]
"""

import json
import re
import sys
import time
from datetime import date
from pathlib import Path

import requests
from bs4 import BeautifulSoup

HEADERS = {
    "User-Agent": ("Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 "
                   "(KHTML, like Gecko) Chrome/124.0.0.0 Safari/537.36"),
    "Accept-Language": "ja,en-US;q=0.9",
}
WAIT = 1.0
CAL = "https://race.netkeiba.com/top/calendar.html?year={y}&month={m}"
LIST = "https://race.netkeiba.com/top/race_list_sub.html?kaisai_date={d}"
RESULT = "https://race.netkeiba.com/race/result.html?race_id={r}"
VENUES = {"01": "札幌", "02": "函館", "03": "福島", "04": "新潟", "05": "東京",
          "06": "中山", "07": "中京", "08": "京都", "09": "阪神", "10": "小倉"}


def get(s: requests.Session, url: str) -> str:
    for k in range(4):
        try:
            r = s.get(url, headers=HEADERS, timeout=30)
            if r.status_code == 200:
                r.encoding = r.apparent_encoding if "charset" not in r.headers.get("content-type", "") else r.encoding
                return r.text
            print(f"  HTTP {r.status_code}: {url}")
        except requests.RequestException as e:
            print(f"  通信エラー（{k + 1}回目）: {e}")
        time.sleep(5 * (k + 1))
    return ""


def num(x: str):
    x = x.replace(",", "").strip()
    try:
        return float(x) if "." in x else int(x)
    except ValueError:
        return None


def dates_of(s, year: int) -> list[str]:
    out = set()
    for m in range(1, 13):
        h = get(s, CAL.format(y=year, m=m))
        out |= {d for d in re.findall(r"kaisai_date=(\d{8})", h) if d.startswith(str(year))}
        time.sleep(WAIT)
    today = date.today().strftime("%Y%m%d")
    return sorted(d for d in out if d <= today)


def races_of(s, d: str) -> list[str]:
    h = get(s, LIST.format(d=d))
    return sorted(set(re.findall(r"race_id=(\d{12})", h)))


def grade_of(name_el) -> str:
    """レース名の横のアイコン（Icon_GradeType1=G1, 2=G2, 3=G3, 15=リステッド）"""
    for sp in (name_el.find_all("span") if name_el else []):
        for c in sp.get("class", []):
            m = re.fullmatch(r"Icon_GradeType(\d+)", c)
            if m and m.group(1) in ("1", "2", "3", "15"):
                return {"1": "G1", "2": "G2", "3": "G3", "15": "L"}[m.group(1)]
    return ""


def parse(html: str, rid: str) -> dict | None:
    soup = BeautifulSoup(html, "html.parser")
    t = soup.select_one("table#All_Result_Table")
    if not t:
        return None
    heads = [re.sub(r"\s+", "", c.get_text()) for c in t.find("tr").find_all(["th", "td"])]
    col = {h: i for i, h in enumerate(heads)}

    def cell(tds, name):
        i = col.get(name)
        return tds[i].get_text(" ", strip=True) if i is not None and i < len(tds) else ""

    def link_id(tds, name, pat):
        i = col.get(name)
        if i is None or i >= len(tds):
            return ""
        a = tds[i].find("a", href=re.compile(pat))
        m = re.search(pat, a["href"]) if a else None
        return m.group(1) if m else ""

    runners = []
    for tr in t.find_all("tr")[1:]:
        tds = tr.find_all("td")
        if len(tds) < 8:
            continue
        pos = cell(tds, "着順")
        runners.append({
            "pos": int(pos) if pos.isdigit() else None,        # 取消・除外・中止は None
            "status": "" if pos.isdigit() else pos,
            "waku": num(cell(tds, "枠")), "umaban": num(cell(tds, "馬番")),
            "horse": cell(tds, "馬名"), "horse_id": link_id(tds, "馬名", r"/horse/(\w+)"),
            "sexage": cell(tds, "性齢"), "weight": num(cell(tds, "斤量")),
            "jockey": cell(tds, "騎手"), "jockey_id": link_id(tds, "騎手", r"/jockey/(?:result/recent/)?(\w+)"),
            "trainer": cell(tds, "厩舎"), "trainer_id": link_id(tds, "厩舎", r"/trainer/(?:result/recent/)?(\w+)"),
            "odds": num(cell(tds, "単勝オッズ")), "rank": num(cell(tds, "人気")),
            "last3f": num(cell(tds, "後3F")),
        })
    payout = {}
    for tb in soup.select("table.Payout_Detail_Table"):
        for tr in tb.find_all("tr"):
            th = tr.find("th")
            tds = tr.find_all("td")
            if not th or len(tds) < 2:
                continue
            kind = th.get_text(strip=True)
            res = tds[0]
            # 組番: ul/li や span ごとに馬番が入る。単勝・複勝は1頭ずつ、馬連などは2〜3頭で1組
            nums = [x.get_text(strip=True) for x in res.find_all("span") if x.get_text(strip=True).isdigit()]
            yen = [num(x) for x in tds[1].get_text("|", strip=True).replace("円", "").split("|") if x]
            rk = [num(x) for x in tds[2].get_text("|", strip=True).replace("人気", "").split("|") if x] if len(tds) > 2 else []
            per = {"単勝": 1, "複勝": 1, "枠連": 2, "馬連": 2, "ワイド": 2, "馬単": 2, "3連複": 3, "3連単": 3}.get(kind, 1)
            combos = [nums[i:i + per] for i in range(0, len(nums), per)]
            payout[kind] = [[c, y, r] for c, y, r in zip(combos, yen, rk + [None] * len(yen))]
    title = soup.title.get_text() if soup.title else ""
    d1 = soup.select_one(".RaceData01")
    info = d1.get_text(" ", strip=True) if d1 else ""
    sm = re.search(r"(芝|ダ|障)(\d{3,4})m", info)
    gi = soup.select_one(".RaceData01 .Item03")
    going = re.search(r"(良|稍|重|不)", gi.get_text() if gi else "")
    dm = re.search(r"(\d{4})年(\d{1,2})月(\d{1,2})日", title)
    name = soup.select_one(".RaceName")
    return {
        "race_id": rid,
        "date": f"{dm.group(1)}-{int(dm.group(2)):02d}-{int(dm.group(3)):02d}" if dm else "",
        "venue": VENUES.get(rid[4:6], rid[4:6]), "race_no": int(rid[10:12]),
        "race_name": name.get_text(" ", strip=True) if name else "",
        "grade": grade_of(name),
        "surface": sm.group(1) if sm else "", "distance": int(sm.group(2)) if sm else None,
        "going": going.group(1) if going else "", "n": len(runners),
        "runners": runners, "payout": payout,
    }


def main() -> None:
    year, out = int(sys.argv[1]), Path(sys.argv[2])
    budget = float(sys.argv[3]) * 60 if len(sys.argv) > 3 else 330 * 60
    out.mkdir(parents=True, exist_ok=True)
    f = out / "races.jsonl"
    done = set()
    if f.exists():
        for line in f.read_text(encoding="utf-8").splitlines():
            try:
                done.add(json.loads(line)["race_id"])
            except (ValueError, KeyError):
                pass
    print(f"取得済み: {len(done)} レース")
    t0 = time.time()
    s = requests.Session()
    ds = dates_of(s, year)
    print(f"開催日: {len(ds)} 日（{ds[:1]}〜{ds[-1:]}）")
    new = bad = 0
    with f.open("a", encoding="utf-8") as fp:
        for d in ds:
            ids = races_of(s, d)
            time.sleep(WAIT)
            todo = [r for r in ids if r not in done]
            for rid in todo:
                if time.time() - t0 > budget:
                    print(f"時間切れ。今回 {new} レース取得（続きは次の実行で）")
                    return
                race = parse(get(s, RESULT.format(r=rid)), rid)
                time.sleep(WAIT)
                if not race or not race["runners"]:
                    bad += 1
                    print(f"  結果なし: {rid}")
                    continue
                fp.write(json.dumps(race, ensure_ascii=False) + "\n")
                fp.flush()
                done.add(rid)
                new += 1
            print(f"{d}: {len(ids)} レース（新規 {len(todo)}）累計 {len(done)}")
    print(f"完了。今回 {new} レース取得、結果なし {bad}。合計 {len(done)} レース")


if __name__ == "__main__":
    main()
