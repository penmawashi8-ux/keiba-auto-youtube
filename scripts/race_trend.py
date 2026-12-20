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
    "東スポ2歳": "東京スポーツ杯2歳ステークス", "京都2歳S": "京都2歳ステークス", "アイビーS": "アイビーステークス",
    "萩S": "萩ステークス", "芙蓉S": "芙蓉ステークス", "サウジRC": "サウジアラビアロイヤルカップ", "2歳新馬": "新馬戦",
    "2歳未勝利": "未勝利戦", "葉牡丹賞": "葉牡丹賞", "百日草特別": "百日草特別",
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
    # 2歳戦向け
    "career3": ("キャリア3戦以内", "これまでのレースが3戦以内であること", lambda h: len(h["past"]) <= 3, False),
    "career2": ("キャリア2戦以内", "これまでのレースが2戦以内であること", lambda h: len(h["past"]) <= 2, False),
    "prev_win": ("前走1着", "前のレースを勝っていること", lambda h: prev(h).get("pos") == 1, False),
    "prev_top2": ("前走2着以内", "前のレースで2着以内だったこと", lambda h: (prev(h).get("pos") or 99) <= 2, False),
    "prev_top3": ("前走3着以内", "前のレースで3着以内だったこと", lambda h: (prev(h).get("pos") or 99) <= 3, False),
    "prev_1800": ("前走1800m以上", "前のレースが1800メートル以上だったこと",
                  lambda h: (prev(h).get("distance") or 0) >= 1800, False),
    "prev_2000": ("前走2000m以上", "前のレースが2000メートル以上だったこと",
                  lambda h: (prev(h).get("distance") or 0) >= 2000, False),
    "prev_turf1800": ("前走が芝1800m以上", "前のレースが、芝の1800メートル以上だったこと",
                      lambda h: prev(h).get("surface") == "芝" and (prev(h).get("distance") or 0) >= 1800, False),
    "prev_close03": ("前走1着か、勝ち馬と0.3秒差以内", "前のレースで勝ったか、負けても勝ち馬との差が0.3秒以内だったこと",
                     lambda h: prev(h).get("pos") == 1 or (prev(h).get("margin") is not None and prev(h)["margin"] <= 0.3),
                     False),
    "won_1800": ("1800m以上で勝ったことがある", "1800メートル以上のレースで勝ったことがあること",
                 lambda h: won(h, lambda x: (x["distance"] or 0) >= 1800), False),
    "won_2000": ("2000mで勝ったことがある", "2000メートル以上のレースで勝ったことがあること",
                 lambda h: won(h, lambda x: (x["distance"] or 0) >= 2000), False),
    "turf_only": ("芝しか走っていない", "これまで芝のレースしか走っていないこと",
                  lambda h: all(x["surface"] == "芝" for x in h["past"]), False),
    "top5_all": ("全レース5着以内", "これまで一度も6着以下に負けていないこと",
                 lambda h: all((x["pos"] or 99) <= 5 for x in h["past"]), False),
    "top3_all": ("全レース3着以内", "これまで一度も4着以下に負けていないこと",
                 lambda h: all((x["pos"] or 99) <= 3 for x in h["past"]), False),
    "wins2": ("2勝以上", "2回以上勝っていること", lambda h: sum(x["pos"] == 1 for x in h["past"]) >= 2, False),
    "colt": ("牡馬", "牡馬であること", lambda h: h["sex"] == "牡", False),
    "interval3": ("前走から中3週以上", "前のレースから中3週以上あいていること", lambda h: 3 <= iv_weeks(h) < 99, False),
    "interval5": ("前走から中5週以上", "前のレースから中5週以上あいていること", lambda h: 5 <= iv_weeks(h) < 99, False),
    "prev_graded": ("前走が重賞", "前のレースが重賞だったこと", lambda h: prev(h).get("grade") in ("GI", "GII", "GIII"), False),
    "prev_tokyo_kyoto_nakayama": ("前走が東京・中山・京都・阪神", "前のレースが東京・中山・京都・阪神のどれかだったこと",
                                  lambda h: any(v in (prev(h).get("venue") or "") for v in ("東京", "中山", "京都", "阪神")), False),
    "kinryo_ok": ("馬体重460kg以上", "馬体重が460キロ以上であること", lambda h: (h.get("body") or prev(h).get("body") or 0) >= 460, False),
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

    if cfg.get("explore"):
        # 候補の条件ごとに、勝ち馬・3着内の何頭が満たすか、何頭まで絞れるかを出す（条件選び用）
        lines = []
        for k, (label, _n, f, need_waku) in COND.items():
            sat = [h for h in rows if f(h)]
            lines.append((sum(f(h) for h in winners), sum(f(h) for h in top3), len(sat), k, label,
                          "枠待ち" if need_waku and not waku_known else ",".join(h["horse"] for h in cur if f(h))))
        lines.sort(key=lambda x: (-x[0], x[2]))
        txt = [f"出走 {len(rows)}頭 / 勝ち馬 {len(winners)} / 3着内 {len(top3)} / 今年 {len(cur)}頭"]
        txt += [f"勝{a}/{len(winners)} 3着内{b}/{len(top3)} 満たす{c}頭  {k} {label}  今年→ {cur_s}" for a, b, c, k, label, cur_s in lines]
        # 勝ち馬全員が満たす条件を重ねて、どこまで絞れるか（貪欲法）
        full = [k for a, b, c, k, label, _ in lines if a == len(winners) and not COND[k][3]]
        alive, pick = list(rows), []
        while True:
            best = min(((len([h for h in alive if COND[k][2](h)]), k) for k in full if k not in pick), default=None)
            if not best or best[0] == len(alive):
                break
            pick.append(best[1])
            alive = [h for h in alive if COND[best[1]][2](h)]
            txt.append(f"  + {best[1]} → {len(alive)}頭（3着内 {sum(h['pos'] <= 3 for h in alive)}）"
                       f" 今年 {[h['horse'] for h in cur if all(COND[x][2](h) for x in pick)]}")
        for w in winners:
            txt.append(f"  {w['year']} {w['horse']} {w['sex']} 戦績{len(w['past'])} 前走 {prev(w).get('name')} "
                       f"{prev(w).get('surface')}{prev(w).get('distance')} {prev(w).get('pos')}着 間隔{w.get('interval')} 体重{w.get('body')}")
        (SIM / f"{cfg['prefix']}_explore.txt").write_text("\n".join(txt) + "\n", encoding="utf-8")
        print("\n".join(txt))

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
                       "runs": len(h["past"]), "wins": sum(x["pos"] == 1 for x in h["past"]),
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
