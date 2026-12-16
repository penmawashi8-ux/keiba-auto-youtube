#!/usr/bin/env python3
"""G1の「過去10年の勝ち馬が全員満たした条件」を実データから数え、今年の登録馬に当てはめる。

入力: data/race_trend/<名前>.json
  {"prefix", "race_name", "year", "race_id"（今年）, "past_ids"（過去10年のレースID）,
   "conditions": [下の COND のキー, ...]}
使うデータ:
  - 過去5走ページ（race.netkeiba.com/race/shutuba_past.html）… 前走・枠・年齢など（race_trend_parse.py）
  - 過去レースの着順 … sim/races_cache.json（無ければ race.netkeiba.com の結果ページ）
出力: sim/<prefix>_trend.json（台本・動画はここに書かれた数字だけを使う。数字を手で書かない）

使い方: python scripts/race_trend.py data/race_trend/arima2026.json [保存済みHTMLのフォルダ]
"""

import json
import re
import sys
import time
from pathlib import Path

import requests

sys.path.insert(0, str(Path(__file__).parent))
import race_trend_parse as rp  # noqa: E402

SIM = Path("sim")
URL = "https://race.netkeiba.com/race/shutuba_past.html?race_id={}"
UA = {"User-Agent": "Mozilla/5.0 (X11; Linux x86_64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/124 Safari/537.36"}

# netkeiba の過去5走ページはレース名が5文字で切れるので、読み上げ・表示用に戻す
RACE_FULL = {
    "ジャパンC": "ジャパンカップ", "天皇賞(秋": "天皇賞・秋", "天皇賞(春": "天皇賞・春", "エリザベス": "エリザベス女王杯",
    "アルゼンチ": "アルゼンチン共和国杯", "チャンピオ": "チャンピオンズカップ", "コックスプ": "コックスプレート",
    "セントライ": "セントライト記念", "キングジョ": "キングジョージ", "オールカマ": "オールカマー",
    "ディープ記": "弥生賞", "京都大賞典": "京都大賞典", "中日新聞杯": "中日新聞杯", "凱旋門賞": "凱旋門賞",
    "メルボルン": "メルボルンカップ", "マイルCS": "マイルチャンピオンシップ", "東京優駿": "日本ダービー",
    "神戸新聞杯": "神戸新聞杯", "毎日王冠": "毎日王冠", "宝塚記念": "宝塚記念", "福島記念": "福島記念",
    "ステイヤー": "ステイヤーズステークス", "金鯱賞": "金鯱賞", "目黒記念": "目黒記念",
}


def full_race(name: str) -> str:
    return RACE_FULL.get(name, name)


def prev(h: dict) -> dict:
    return h["past"][0] if h["past"] else {}


def iv_weeks(h: dict) -> int:
    m = re.match(r"中(\d+)週", h.get("interval", ""))
    return int(m.group(1)) if m else (0 if h.get("interval") == "連闘" else 99)


def won(h: dict, f) -> bool:
    return any(x["pos"] == 1 and f(x) for x in h["past"])


# キー: (表示, 読み上げ, 判定, 枠が必要か)
COND = {
    "prev_g1": ("前走がGI", "前のレースがGIだったこと", lambda h: prev(h).get("grade") == "GI", False),
    "prev_top5": ("前走5着以内", "前のレースで5着以内だったこと", lambda h: (prev(h).get("pos") or 99) <= 5, False),
    "graded_win5": ("直近5走で重賞勝ち", "直近5走の中に、重賞の勝利があること",
                    lambda h: won(h, lambda x: x["grade"] in ("GI", "GII", "GIII")), False),
    "age3to5": ("3〜5歳", "年齢が3歳から5歳であること", lambda h: (h["age"] or 99) <= 5, False),
    "waku1to6": ("1〜6枠（7・8枠ではない）", "7枠と8枠ではないこと", lambda h: (h["waku"] or 99) <= 6, True),
    "interval9": ("前走から9週以内", "前のレースから9週以内であること", lambda h: iv_weeks(h) <= 9, False),
}


CACHE = "trend_html_{}.html"      # sim/ に保存して使い回す（netkeiba が 403 を返す日がある）


def load_pages(ids: list[str], html_dir: Path | None, current: str = "") -> dict:
    """過去レースのページは変わらないので保存済みを優先。今年のレースは取り直し、取れなければ保存済みを使う"""
    SIM.mkdir(exist_ok=True)
    out = {}
    for rid in ids:
        cands = [SIM / CACHE.format(rid)]
        if html_dir:
            cands.append(html_dir / f"race_netkeiba_com_race_shutuba_past_html_race_id_{rid}.html")
        saved = next((p for p in cands if p.exists()), None)
        html = saved.read_text(encoding="utf-8") if saved and rid != current else None
        if html is None:
            for attempt in range(3):
                try:
                    r = requests.get(URL.format(rid), headers=UA, timeout=30)
                    r.raise_for_status()
                    r.encoding = r.apparent_encoding if r.encoding in (None, "ISO-8859-1") else r.encoding
                    html = r.text
                    (SIM / CACHE.format(rid)).write_text(html, encoding="utf-8")
                    break
                except Exception as e:  # noqa: BLE001
                    print(f"  再試行 {rid}: {e}")
                    time.sleep(5 * (attempt + 1))
            time.sleep(1.5)
        if html is None and saved:
            print(f"  {rid}: 取れないので保存済みのページを使う（{saved}）")
            html = saved.read_text(encoding="utf-8")
        if html is None:
            raise SystemExit(f"過去5走ページが取れない: {rid}")
        (SIM / CACHE.format(rid)).write_text(html, encoding="utf-8")   # 次に取れないときのために残す
        out[rid] = rp.parse(html)
        print(f"  {rid}: {len(out[rid])}頭")
    return out


def results(rid: str, cache: dict) -> dict:
    """{horse_id: 着順}"""
    if rid in cache:
        return {r["horse_id"]: (r["pos"] or 99) for r in cache[rid]["runners"]}
    import sim_fetch
    race = sim_fetch.fetch_race_alt(requests.Session(), rid)
    if not race:
        raise SystemExit(f"結果が取れない: {rid}")
    return {r["horse_id"]: (r["pos"] or 99) for r in race["runners"]}


def main() -> None:
    cfg = json.loads(Path(sys.argv[1]).read_text(encoding="utf-8"))
    html_dir = Path(sys.argv[2]) if len(sys.argv) > 2 else None
    cache_p = SIM / "races_cache.json"
    cache = json.loads(cache_p.read_text(encoding="utf-8")) if cache_p.exists() else {}
    pages = load_pages(cfg["past_ids"] + [cfg["race_id"]], html_dir, cfg["race_id"])

    rows, past = [], []
    for rid in cfg["past_ids"]:
        res = results(rid, cache)
        for h in pages[rid]:
            if h["horse_id"] not in res:
                continue      # 登録だけで出なかった馬
            h["pos"], h["year"] = res[h["horse_id"]], int(rid[:4])
            rows.append(h)
        w = [h for h in rows if h["year"] == int(rid[:4]) and h["pos"] == 1]
        if len(w) != 1:
            raise SystemExit(f"{rid} の勝ち馬が特定できない")
        w = w[0]
        past.append({"year": w["year"], "horse": w["horse"], "age": w["age"], "sex": w["sex"], "waku": w["waku"],
                     "prev": full_race(prev(w).get("name", "")), "prev_pos": prev(w).get("pos")})
    winners = [h for h in rows if h["pos"] == 1]
    top3 = [h for h in rows if h["pos"] <= 3]
    cur = pages[cfg["race_id"]]
    waku_known = all(h["waku"] for h in cur)

    conds, alive_past, alive_now = [], list(rows), list(cur)
    for k in cfg["conditions"]:
        label, narr, f, need_waku = COND[k]
        sat = [h for h in rows if f(h)]
        uns = [h for h in rows if not f(h)]
        pending = need_waku and not waku_known
        before = len(alive_past)
        alive_past = [h for h in alive_past if f(h)]
        out_now = [] if pending else [h["horse"] for h in alive_now if not f(h)]
        if not pending:
            alive_now = [h for h in alive_now if f(h)]
        conds.append({
            "key": k, "label": label, "narration": narr, "pending": pending,
            "win_ok": sum(f(h) for h in winners), "win_n": len(winners),
            "top3_ok": sum(f(h) for h in top3), "top3_n": len(top3),
            "sat_n": len(sat), "sat_win": sum(h["pos"] == 1 for h in sat),
            "uns_n": len(uns), "uns_win": sum(h["pos"] == 1 for h in uns),
            "past_before": before, "past_after": len(alive_past),
            "out_now": out_now, "alive_now": [h["horse"] for h in alive_now],
        })
        print(f"{label}: 勝ち馬{conds[-1]['win_ok']}/{len(winners)}  満たさない馬 {conds[-1]['uns_win']}勝/{len(uns)}頭"
              f"  今年の脱落 {out_now}{'（枠順待ち）' if pending else ''}")
    surv = [h for h in cur if h["horse"] in conds[-1]["alive_now"]]
    out = {
        "prefix": cfg["prefix"], "race_name": cfg["race_name"], "year": cfg["year"],
        "n_years": len(cfg["past_ids"]), "n_runners": len(rows), "past": past, "conditions": conds,
        "waku_known": waku_known, "n_current": len(cur),
        "past_alive": len(alive_past), "past_alive_win": sum(h["pos"] == 1 for h in alive_past),
        "past_alive_top3": sum(h["pos"] <= 3 for h in alive_past),
        "survivors": [{"horse": h["horse"], "age": h["age"], "sex": h["sex"], "waku": h["waku"], "umaban": h["umaban"],
                       "jockey": h["jockey"], "sire": h["sire"], "trainer": h["trainer"],
                       "prev": full_race(prev(h).get("name", "")), "prev_pos": prev(h).get("pos"),
                       "graded_wins": [f"{x['date'][:4]}年 {full_race(x['name'])}" for x in h["past"]
                                       if x["pos"] == 1 and x["grade"] in ("GI", "GII", "GIII")]} for h in surv],
        "current": [{"horse": h["horse"], "prev": full_race(prev(h).get("name", "")), "prev_pos": prev(h).get("pos"),
                     "age": h["age"], "waku": h["waku"]} for h in cur],
    }
    for k in ("unknown",):
        out.pop(k, None)
    SIM.mkdir(exist_ok=True)
    p = SIM / f"{cfg['prefix']}_trend.json"
    p.write_text(json.dumps(out, ensure_ascii=False, indent=1), encoding="utf-8")
    print(f"保存: {p}  残った馬: {[h['horse'] for h in surv]}")


if __name__ == "__main__":
    main()
