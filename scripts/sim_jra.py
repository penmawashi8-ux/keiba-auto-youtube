#!/usr/bin/env python3
"""JRA公式サイトの G1 出馬表から、出走馬（枠・馬番・騎手・毛色）と直近4走を取る。

netkeiba が 403 で取れないときの代わり。JRA のページには馬ID・レースIDと同じ番号が入っているので、
netkeiba から取ったときと同じ形の sim/entries.json と成績行（sim/horses_cache.json）を作れる。
netkeiba 版との違い: 騎手がフルネーム、毛色（coat）が入る。

使い方: python scripts/sim_jra.py レースID YYYYMMDD [保存済みのHTML]
"""
import json
import re
import sys
import time
from pathlib import Path

import requests
from bs4 import BeautifulSoup

sys.path.insert(0, str(Path(__file__).parent))
from sim_fetch import HEADERS, JRA_VENUES, parse_time, to_float  # noqa: E402

SIM_DIR = Path("sim")
BASE = "https://www.jra.go.jp"
PAGE = BASE + "/keiba/g1/{slug}/syutsuba.html"          # 本当の出馬表へ転送するページ
SHORT = {"中山大障害": "中山大障害", "中山グランドジャンプ": "中山グランドジャンプ", "ホープフルステークス": "ホープフルS", "フェブラリーステークス": "フェブラリーS", "ジャパンカップ": "ジャパンC",
         "スプリンターズステークス": "スプリンターズS", "マイルチャンピオンシップ": "マイルCS", "チャンピオンズカップ": "チャンピオンズC",
         "阪神ジュベナイルフィリーズ": "阪神JF", "朝日杯フューチュリティステークス": "朝日杯FS", "NHKマイルカップ": "NHKマイルC"}
VENUES = dict(zip(["01", "02", "03", "04", "05", "06", "07", "08", "09", "10"],
                  ["札幌", "函館", "福島", "新潟", "東京", "中山", "中京", "京都", "阪神", "小倉"]))
GRADE = {"GⅠ": "(GI)", "GⅡ": "(GII)", "GⅢ": "(GIII)", "L": "(L)", "リステッド": "(L)"}


def _get(url: str) -> str:
    r = requests.get(url, headers=HEADERS, timeout=30)
    r.raise_for_status()
    return r.content.decode("cp932", "replace")


MONTHS = {2: ["february"], 3: ["takamatsu", "osaka"], 4: ["osaka", "oka", "satsuki", "haruten"],
          5: ["haruten", "nhk", "victoria", "oaks", "derby"], 6: ["yasuda", "takara"], 9: ["sprinter"],
          10: ["sprinter", "shuka", "kikuka", "akiten"], 11: ["akiten", "elizabeth", "milecs", "jc"],
          12: ["champions", "hjf", "asahi", "hopeful", "arima"]}


def links(month: int) -> dict:
    """その月の G1 の {レースID: (日付, 出馬表のURL)}。出馬表がまだ無いレースは入らない"""
    out = {}
    for slug in MONTHS.get(month, []):
        try:
            head = _get(PAGE.format(slug=slug))
        except requests.RequestException as e:
            print(f"  JRA公式 {slug}: {e}")
            continue
        finally:
            time.sleep(1)
        m = re.search(r'(/JRADB/accessD\.html\?CNAME=pw01dde\d{2}(\d{2})(\d{4})(\d{6})(\d{8})/\w+)', head)
        if m:
            out[m.group(3) + m.group(2) + m.group(4)] = (m.group(5), BASE + m.group(1))
    return out


def fetch(race_id: str, date: str) -> str:
    """レースIDに合う G1 の出馬表ページを探して取る"""
    got = links(int(date[4:6])).get(race_id)
    if not got:
        raise RuntimeError(f"JRA公式に {race_id} の出馬表が見つからない")
    return _get(got[1])


def _t(node) -> str:
    return re.sub(r"\s+", " ", node.get_text(" ", strip=True)) if node else ""


def past_row(td) -> dict | None:
    a = td.select_one(".race_line .name a[href]")
    m = re.search(r"pw01sde\d{2}(\d{2})(\d{4})(\d{6})(\d{4})(\d{2})(\d{2})", a["href"]) if a else None
    if not m or VENUES.get(m.group(1)) not in JRA_VENUES:
        return None                                     # 地方・海外は対象外（netkeiba 版と同じ）
    dm = re.match(r"(\d+)\s*(芝|ダ|障)?", _t(td.select_one(".dist")))
    if not dm:
        return None
    icon = td.select_one(".r_class img")
    grade = GRADE.get(icon.get("alt", ""), "") if icon else ""
    cls = _t(td.select_one(".r_class"))
    if not grade and re.match(r"[123１２３]勝", cls):
        grade = cls[0].translate(str.maketrans("１２３", "123")) + "勝クラス"
    elif not grade and cls == "L":
        grade = "(L)"
    pos = re.match(r"\d+", _t(td.select_one(".place_line .place")))
    num = {k: re.match(r"\d+", _t(td.select_one(f".num .{k}"))) for k in ("max", "pop")}
    pos = int(pos.group()) if pos else None
    mg = re.search(r"\(\s*(-?\d+\.\d)\s*\)", _t(td.select_one(".fin .time")))
    margin = float(mg.group(1)) if mg else None
    if margin is not None and pos == 1:
        margin = -abs(margin)                            # 勝った馬は2着との差（マイナス）で持つ
    f3 = re.search(r"(\d+\.\d)", _t(td.select_one(".f3")).replace("3F", ""))
    return {"race_id": m.group(2) + m.group(1) + m.group(3), "date": "-".join(m.group(4, 5, 6)), "venue": VENUES[m.group(1)],
            "race_name": _t(a) + grade, "field": int(num["max"].group()) if num["max"] else None, "pos": pos,
            "weight": to_float((re.search(r"\d+\.\d", _t(td.select_one(".info_line1 .weight"))) or [None])[0] or ""),
            "surface": dm.group(2) or "", "distance": int(dm.group(1)),
            "going": _t(td.select_one(".condition"))[:1] or "良", "time": parse_time(_t(td.select_one(".time"))) or None,
            "margin": margin, "passing": "-".join(_t(li) for li in td.select(".corner_list li")), "pace": "",
            "last3f": float(f3.group(1)) if f3 else None, "pop": int(num["pop"].group()) if num["pop"] else None}


def foreign_id(name: str) -> str:
    """外国馬は JRA のページに馬の番号が無いので、保存済みの年間結果（netkeiba の馬ID）から名前で探す"""
    for p in sorted(SIM_DIR.glob("year*_races.jsonl"), reverse=True):
        for line in p.read_text(encoding="utf-8").splitlines():
            if f'"{name}"' in line:
                for x in json.loads(line)["runners"]:
                    if x["horse"] == name:
                        return x["horse_id"]
    return "jra_" + name


def parse(html: str, race_id: str, date: str) -> tuple[dict, dict]:
    soup = BeautifulSoup(html, "html.parser")
    text = _t(soup)
    head = text[:text.find("負担重量")] if "負担重量" in text else text
    full = next((n for n in SHORT if n in head), None)
    if not full:
        m = re.search(r"第\d+回\s*(\S+)", head)
        full = m.group(1) if m else ""
    cm = re.search(r"コース：\s*([\d,]+)\s*メートル\s*（(芝|ダート)[^）]*?(右|左)?[^）]*）", text)
    post = re.search(r"発走時刻：\s*(\d+)時(\d+)分", text)
    jump = "障害" in head                               # 障害戦もコース欄は「芝」と書かれる
    horses, careers = [], {}
    for tr in soup.select("tr"):
        a = tr.select_one("td.horse .name")
        if not a or not _t(a) or not tr.select_one("td.num"):
            continue
        link = a.select_one("a[href]")
        m = re.search(r"pw01dud\d{2}(\w{10})", link["href"]) if link else None
        hid = m.group(1) if m else foreign_id(_t(a))
        w = re.search(r"(\d)", (tr.select_one("td.waku img") or {}).get("alt", "") if tr.select_one("td.waku img") else "")
        num = _t(tr.select_one("td.num"))
        age = re.match(r"(牡|牝|セン|せん|セ)(\d+)/(\S+)", _t(tr.select_one("td.jockey p.age")))
        div = {"栗東": "栗東", "美浦": "美浦"}.get(_t(tr.select_one(".trainer .division")).strip("()"), "")
        horses.append({"horse_id": hid, "horse": _t(a), "sex": age.group(1)[0].replace("せ", "セ") if age else "",
                       "age": int(age.group(2)) if age else None, "coat": age.group(3) if age else "",
                       "weight": float(re.search(r"\d+\.\d", _t(tr.select_one("td.jockey p.weight"))).group()),
                       "jockey": _t(tr.select_one("td.jockey p.jockey")).replace(" ", ""),
                       "trainer": f"{div} {_t(tr.select_one('.trainer a')).replace(' ', '')}".strip(),
                       "sire": _t(tr.select_one(".sire")).split("：")[-1].strip(),
                       "waku": int(w.group(1)) if w else None, "umaban": int(num) if num.isdigit() else None})
        careers[hid] = [r for r in (past_row(td) for td in tr.select("td.past")) if r]
    if not horses or not cm:
        raise RuntimeError("JRA公式の出馬表を読めない（ページの形が変わった可能性）")
    ent = {"race_id": race_id, "date": f"{date[:4]}-{date[4:6]}-{date[6:]}", "race_name": SHORT.get(full, full),
           "venue": VENUES[race_id[4:6]], "surface": "障" if jump else cm.group(2)[0],
           "distance": int(cm.group(1).replace(",", "")), "direction": cm.group(3) or "", "course": cm.group(3) or "",
           "post_time": f"{post.group(1)}:{post.group(2)}" if post else "", "source": "JRA",
           "drawn": all(h["umaban"] for h in horses), "horses": horses}
    return ent, careers


def merge(cache: dict, careers: dict) -> int:
    """成績キャッシュに足す（同じレースは JRA の行にそろえず、既にある行を残す。無いレースだけ足す）"""
    n = 0
    for hid, rows in careers.items():
        have = {r["race_id"] for r in cache.get(hid, [])}
        new = [r for r in rows if r["race_id"] not in have]
        n += len(new)
        cache[hid] = sorted(cache.get(hid, []) + new, key=lambda r: r["date"], reverse=True)
    return n


def main() -> None:
    race_id, date = sys.argv[1], sys.argv[2]
    html = Path(sys.argv[3]).read_text(encoding="utf-8") if len(sys.argv) > 3 else fetch(race_id, date)
    ent, careers = parse(html, race_id, date)
    SIM_DIR.mkdir(exist_ok=True)
    (SIM_DIR / "entries.json").write_text(json.dumps(ent, ensure_ascii=False, indent=1), encoding="utf-8")
    path = SIM_DIR / "horses_cache.json"
    cache = json.loads(path.read_text(encoding="utf-8")) if path.exists() else {}
    n = merge(cache, careers)
    path.write_text(json.dumps(cache, ensure_ascii=False), encoding="utf-8")
    print(f"JRA公式: {ent['race_name']} {ent['venue']}{ent['surface']}{ent['distance']}m {len(ent['horses'])}頭"
          f"（枠順{'確定' if ent['drawn'] else '未確定'}）・成績 {n}走を追加")
    for h in ent["horses"]:
        print(f"  {h['waku']} {h['umaban']:>2} {h['horse']}（{h['sex']}{h['age']}・{h['coat']}）{h['jockey']} {h['weight']}kg {len(cache[h['horse_id']])}走")


if __name__ == "__main__":
    main()
