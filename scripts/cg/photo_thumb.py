"""CG シミュレーション動画のサムネイルを実写で作る（CG のコマは使わない）。

1. 勝率上位の馬の写真を、日本語版ウィキペディアの記事画像・Wikidata から探す（自由ライセンスだけ）
2. 無ければ、その競馬場の写真を Wikimedia Commons から探す
3. 写真の上に、レース名を極太の縁取り文字で大きく＋「1万回シミュレーション」の帯＋「勝つのは…？」

使い方: python scripts/cg/photo_thumb.py <plan.json> <出力.jpg> <太字フォント> [--vertical]
出力: 出力.jpg と、出力.credit.txt（概要欄に載せるクレジット）。写真が見つからなければ終了コード 2
"""
import json
import re
import subprocess
import sys
import tempfile
from pathlib import Path

import requests

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))
import commons_search as cs   # noqa: E402
import race_names as rn       # noqa: E402

VENUE_EN = {"東京": "Tokyo", "京都": "Kyoto", "阪神": "Hanshin", "中山": "Nakayama", "中京": "Chukyo",
            "新潟": "Niigata", "福島": "Fukushima", "小倉": "Kokura", "札幌": "Sapporo", "函館": "Hakodate"}
NG_TITLE = re.compile(r"logo|map|silk|勝負服|flag|chart|diagram|pedigree|signature|\.svg|\.png$", re.I)


def usable(x, need: str | None = None) -> bool:
    if not cs.OK.match(x.get("license") or "") or x.get("mime") != "image/jpeg":
        return False
    if NG_TITLE.search(x["title"]) or (x.get("w") or 0) < 900:
        return False
    return not need or need.lower() in (x["title"] + x["desc"]).lower()


def horse_page(title: str):
    """日本語版ウィキペディアの記事が競走馬の記事なら (画像ファイル一覧, wikidata の ID)。違えば None"""
    try:
        r = requests.get("https://ja.wikipedia.org/w/api.php", params={
            "action": "query", "format": "json", "titles": title, "prop": "images|pageprops|categories",
            "imlimit": 50, "cllimit": 100, "redirects": 1}, headers=cs.UA, timeout=30)
        pages = r.json().get("query", {}).get("pages", {})
    except Exception as e:  # noqa: BLE001
        print("  wiki 失敗", title, e)
        return None
    for pg in pages.values():
        cats = " ".join(c["title"] for c in pg.get("categories", []))
        if "missing" in pg or not re.search(r"競走馬|サラブレッド", cats):
            return None
        files = [x["title"].replace("ファイル:", "File:") for x in pg.get("images", [])]
        return files, pg.get("pageprops", {}).get("wikibase_item")
    return None


def horse_photo(name: str):
    files = []
    for title in (f"{name} (競走馬)", name):      # 同じ名前の別の記事（例: オンブズマン）を避けるため、競走馬の記事だけ使う
        got = horse_page(title)
        if got:
            files, qid = got
            if qid:
                files += cs.wikidata_image(qid)
            break
    files = list(dict.fromkeys(x for x in files if x.lower().endswith((".jpg", ".jpeg"))))
    return [x for x in cs.info(files[:20]) if usable(x)] if files else []


def course_photo(venue: str):
    en = VENUE_EN.get(venue, venue)
    titles = cs.search(f"{en} Racecourse", 20) + cs.search(f"{en} Racecourse horse race", 20)
    return [x for x in cs.info(list(dict.fromkeys(titles))[:30]) if usable(x, en)] if titles else []


def main():
    plan = json.loads(Path(sys.argv[1]).read_text(encoding="utf-8"))
    out, font, vertical = Path(sys.argv[2]), sys.argv[3], "--vertical" in sys.argv
    race = plan["race"]
    hs = sorted(plan["horses"], key=lambda h: h["rank"])
    pick, who = None, None
    spot = plan.get("spot") or {}
    if not spot:                             # 描画を始めたあとに写真を指定した場合も拾う
        f = Path(__file__).resolve().parents[2] / "data" / "cg" / "spotlight.json"
        if f.exists():
            spot = json.loads(f.read_text(encoding="utf-8")).get(str(race.get("race_id")), {})
    if spot.get("photo"):                    # 話題の人・馬の写真（data/cg/spotlight.json）を最優先
        c = [x for x in cs.info([spot["photo"]]) if cs.OK.match(x.get("license") or "")]
        if c:
            pick, who = c[0], spot.get("who", "")
        else:
            print("  話題の写真が使えない:", spot["photo"])
            spot = {}
    else:
        spot = {}
    for h in ([] if pick else hs[:6]):
        c = horse_photo(h["name"])
        print(f"  {h['name']}: 候補 {len(c)}")
        if c:
            pick, who = c[0], h["name"]
            break
    if not pick:
        c = course_photo(race["venue"])
        print(f"  {race['venue']}競馬場: 候補 {len(c)}")
        if c:
            pick, who = c[0], f"{race['venue']}競馬場"
    if not pick:
        print("実写の写真が見つからない")
        sys.exit(2)
    name = rn.short_name(race["race_name"])
    year = race["date"][:4]
    W, H = (1080, 1920) if vertical else (1280, 720)
    with tempfile.TemporaryDirectory() as tmp:
        tmp = Path(tmp)
        src = tmp / "src.jpg"
        for k in range(5):                     # 画像サーバーが混んでいると画像以外が返るので、待って取り直す
            r = requests.get(pick["thumb"], headers=cs.UA, timeout=60)
            if r.status_code == 200 and r.headers.get("content-type", "").startswith("image/"):
                src.write_bytes(r.content)
                break
            print(f"  画像の取得に失敗（HTTP {r.status_code}）。待って再試行")
            import time
            time.sleep(15 * (k + 1))
        else:
            sys.exit("画像を取得できない")
        texts = {"banner": "1万回シミュレーション", "name": name, "year": year, "q": "勝つのは…？",
                 "who": f"写真：{who}"}
        for k, v in texts.items():
            (tmp / f"{k}.txt").write_text(v, encoding="utf-8")

        def d(k, size, color, x, y, extra=""):
            return (f"drawtext=textfile='{tmp / (k + '.txt')}':fontfile='{font}':fontsize={size}:fontcolor={color}:"
                    f"x={x}:y={y}:expansion=none{extra}")
        size = min(200 if not vertical else 230, int((W - 120) / max(len(name), 1) * 1.1))
        ny = 100 if not vertical else 300
        qy = H - 140 if not vertical else H - 420
        vf = ",".join([
            f"scale={W}:{H}:force_original_aspect_ratio=increase", f"crop={W}:{H}", "eq=saturation=1.2:contrast=1.06",
            "vignette=PI/5",
            d("banner", 40 if not vertical else 54, "white", 40, 32 if not vertical else 160,
              ":box=1:boxcolor=0xD7141A:boxborderw=12"),
            d("name", size, "white", 34, ny, f":borderw={size // 9}:bordercolor=white"),
            d("name", size, "0xFFE14D", 34, ny, f":borderw={size // 18}:bordercolor=0x111111"),
            d("year", 44 if not vertical else 60, "white", 40, ny + size + 10, ":borderw=6:bordercolor=0x111111"),
            d("q", 84 if not vertical else 110, "white", 40, qy, ":borderw=9:bordercolor=0xD7141A"),
        ])
        if spot and vertical and spot.get("short_main"):      # ショートは中で答えない問いかけをサムネに書かない
            spot = {**spot, "thumb_top": spot["short_top"], "thumb_main": spot["short_main"]}
        if spot:                             # 黒い背景に人物写真、画面の半分を超える大きな文字
            for k, v in (("top", spot["thumb_top"]), ("main", spot["thumb_main"]), ("race", f"{name} {year}")):
                (tmp / f"{k}.txt").write_text(v, encoding="utf-8")
            py = spot.get("photo_y", 0.25)
            nm = max(len(spot["thumb_main"]), 1)
            if vertical:
                ms, pos = min(300, int((W - 60) / nm * 1.08)), "0:270"
                ph = f"scale={W}:1240:force_original_aspect_ratio=increase,crop={W}:1240:(iw-ow)/2:(ih-oh)*{py}"
                ys = (160, 1040, 1230, 1230 + ms + 40)
            else:
                ms, pos = min(250, int((W - 330) / nm * 1.02)), f"{W - 640}:0"
                ph = f"scale=640:{H}:force_original_aspect_ratio=increase,crop=640:{H}:(iw-ow)/2:(ih-oh)*{py}"
                ys = (34, 130, 285, 590)
            ts = int(ms * 0.62)

            def st(k, size, color, x, y):           # 白フチ＋黒フチの極太文字
                return ",".join([d(k, size, color, x, y, f":borderw={size // 7}:bordercolor=white"),
                                 d(k, size, color, x, y, f":borderw={size // 13}:bordercolor=0x111111")])
            graph = (f"color=c=0x0A0A0A:s={W}x{H}:d=1[bg];[0:v]{ph},eq=saturation=1.15:contrast=1.08[ph];[bg][ph]overlay={pos},"
                     + d("banner", 46 if not vertical else 60, "white", 36, ys[0], ":box=1:boxcolor=0xD7141A:boxborderw=14") + ","
                     + st("top", ts, "white", 34, ys[1]) + "," + st("main", ms, "0xFFE14D", 30, ys[2]) + ","
                     + st("race", 84 if not vertical else 100, "0xFF4B3E", 38, ys[3]) + "[v]")
            subprocess.run(["ffmpeg", "-v", "error", "-y", "-i", str(src), "-filter_complex", graph, "-map", "[v]",
                            "-frames:v", "1", "-q:v", "2", str(out)], check=True)
        else:
            subprocess.run(["ffmpeg", "-v", "error", "-y", "-i", str(src), "-vf", vf, "-q:v", "2", str(out)], check=True)
    credit = f"サムネの写真：\"{pick['title'].replace('File:', '')}\" by {pick['author'] or '不明'}, {pick['license']}, Wikimedia Commons {pick['page']}"
    Path(str(out) + ".credit.txt").write_text(credit, encoding="utf-8")
    print(f"サムネイル: {out}（{who}）\n{credit}")


if __name__ == "__main__":
    main()
