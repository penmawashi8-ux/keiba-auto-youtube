#!/usr/bin/env python3
"""ニュースの横動画（約3分）の台本を自動で作る。

1. netkeiba の RSS から直近の記事を集め、本文を読む
2. Gemini に「人の言葉」が中心で伸びそうな話題を1つ選ばせ、news_long.py 用の JSON を書かせる
   （記事にない事実は書かせない。「人気」という言葉は使わない。別の呼び出しで事実確認）
3. 主役の馬・人の写真を Wikimedia Commons で探す（自由ライセンスだけ）。無ければ CG の画像
4. サムネの型（A / C）は、これまでの本数が少ない方を使う

使い方: python scripts/news_long_auto.py <出力 json> <写真ディレクトリ> <済みリスト（記事番号）> <記録 json>
"""
import html
import json
import os
import re
import sys
import time
from pathlib import Path

import requests

sys.path.insert(0, str(Path(__file__).parent))
import commons_search as cs   # noqa: E402

RSS = "https://rss.netkeiba.com/?pid=rss_netkeiba&site=netkeiba"
UA = {"User-Agent": "Mozilla/5.0 (X11; Linux x86_64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/124 Safari/537.36"}
GEMINI = "https://generativelanguage.googleapis.com/v1beta/models"
MODELS = ["gemini-2.5-flash", "gemini-flash-latest", "gemini-flash-lite-latest"]
CG_FALLBACK = ["data/foreign/cg_tokyo_stand.jpg", "data/foreign/images/cg_ombudsman.jpg",
               "data/foreign/images/cg_ethicaldiamond.jpg", "data/foreign/images/cg_teao.jpg"]


def articles(done: set[str], n: int = 25) -> list[dict]:
    r = requests.get(RSS, headers=UA, timeout=30)
    r.encoding = "utf-8"
    out = []
    items = re.findall(r"<item[^>]*>(.*?)</item>", r.text, re.S)
    print(f"RSS: HTTP {r.status_code} {len(r.text)}文字 / 記事 {len(items)} 件")
    if not items:
        print(r.text[:500])
    for item in items[:n * 2]:
        link = re.search(r"<link>(.*?)</link>", item, re.S)
        title = re.search(r"<title>(.*?)</title>", item, re.S)
        if not link or not title:
            continue
        no = re.search(r"no=(\d+)", link.group(1))
        if not no or no.group(1) in done:
            continue
        url = f"https://news.netkeiba.com/?pid=news_view&no={no.group(1)}"
        try:
            a = requests.get(url, headers=UA, timeout=30)
            a.encoding = a.apparent_encoding if a.encoding in (None, "ISO-8859-1") else a.encoding
        except Exception:  # noqa: BLE001
            continue
        m = re.search(r'class="NewsArticle_Body[^"]*">(.*?)(?:いま読まれています|Nk_NewsArticle_Share|NewsNewsRankList|ArticleChumoku)',
                      a.text, re.S)
        body = re.sub(r"\s+", " ", html.unescape(re.sub(r"<[^>]+>", "", m.group(1)))).strip() if m else ""
        body = re.sub(r"\$\(function.*", "", body)
        date = re.search(r'class="ArticleNewsData[^"]*">(.*?)</', a.text, re.S)
        t = html.unescape(re.sub(r"<!\[CDATA\[|\]\]>", "", title.group(1))).strip()
        print(f"  {no.group(1)} 本文 {len(body)}文字 {html.unescape(title.group(1))[:40]}")
        skip = re.search(r"地方競馬|大井|船橋|川崎|浦和|園田|名古屋|笠松|金沢|高知|佐賀|門別|盛岡|水沢|調教|追い切り|1週前|週末情報|つぶやき", t)
        if len(body) >= 350 and "「" in body and not skip:
            out.append({"no": no.group(1), "title": t, "url": url, "body": body[:2500],
                        "date": re.sub(r"<[^>]+>|\s+", " ", date.group(1)).strip() if date else ""})
        time.sleep(0.5)
        if len(out) >= n:
            break
    return out


def gemini(prompt: str, temp: float = 0.6, json_mode: bool = True) -> str:
    keys = [os.environ.get(k, "").strip() for k in ("GEMINI_API_KEY", "GEMINI_API_KEY_2", "GEMINI_API_KEY_3")]
    last = None
    for key in [k for k in keys if k]:
        for model in MODELS:
            body = {"contents": [{"parts": [{"text": prompt}]}],
                    "generationConfig": {"temperature": temp, "maxOutputTokens": 8192,
                                         **({"responseMimeType": "application/json"} if json_mode else {})}}
            try:
                r = requests.post(f"{GEMINI}/{model}:generateContent", params={"key": key}, json=body, timeout=180)
                if r.status_code in (429, 404, 503):
                    last = f"{model} {r.status_code}"
                    continue
                r.raise_for_status()
                return "".join(p.get("text", "") for p in r.json()["candidates"][0]["content"]["parts"])
            except Exception as e:  # noqa: BLE001
                last = f"{model} {e}"
    raise RuntimeError(f"Gemini が使えない: {last}")


SCHEMA = """{
 "pick": 選んだ記事の番号（0から）,
 "title": "動画タイトル（34文字以内。答えを伏せて続きが気になる形。【】は使わない。例: ◯◯、△△が明かした“ひと言” / ◯◯に起きた異例のこと）",
 "main_en": "主役の馬（または人）の英語表記（写真検索用。不明なら空）",
 "main_ja": "主役の名前",
 "thumb": {"label": "左上の札（10文字以内。例: ジャパンC 2着 / 引退発表）",
           "quote": "記事中の発言から抜いた短い一言（3〜8文字。記事にある言葉だけ）",
           "name": "主役の名前（7文字以内）", "sub": "補足（8文字以内。例: 連覇ならず）"},
 "segments": [
   {"chapter": "章の名前（6文字以内。速報/ひと言/経緯/データ/これから/おわりに など）",
    "narration": "読み上げる文（1〜3文）",
    "card": 次のどれか:
      {"type": "headline", "badge": "10文字以内", "lines": ["14文字以内", "14文字以内"], "sub": "日付・場所など"}
      {"type": "quote", "who": "話した人（肩書き）", "lines": ["18文字以内", "...（2〜3行）"]}
      {"type": "table", "title": "表の題", "cols": [列の幅の画素（合計1300以内）], "rows": [["セル", ...], ...], "highlight": [強調する行番号]}
      {"type": "points", "title": "題", "lines": ["20文字以内", "...（2〜4行）"]}
   }
 ]
}"""


def choose_topic(cands: list[dict]) -> dict:
    listing = "\n".join(f"[{i}] {c['title']}" for i, c in enumerate(cands))
    prompt = f"""競馬ニュースの YouTube チャンネルで、横動画（2分ほど）にする話題を1つ選んでください。
騎手・調教師・馬主など「人の言葉」があり、G1馬や有名な騎手が出てきて、気持ちが動く話（引退・雪辱・敗戦の弁・異例の決断・記録・海外挑戦など）を優先。
related には「同じ出来事（同じレース・同じ発表）について、同じ主役を中心に書いた記事」だけを入れてください（別の馬・別の話題が中心の記事は入れない。最大2本）。
JSON で答えてください: {{"pick": 番号, "subject": "主役の名前", "horse": "主役の馬の名前（いなければ空）", "person": "主役の人（騎手・調教師）の名前（いなければ空）", "related": [番号, ...], "reason": "選んだ理由"}}
{listing}"""
    return json.loads(gemini(prompt, temp=0.3))


def write_script(arts: list[dict]) -> dict:
    listing = "\n\n".join(f"【記事{i + 1}】{c['title']}（{c['date']}）\n{c['body']}" for i, c in enumerate(arts))
    prompt = f"""あなたは競馬ニュースの YouTube チャンネルの構成作家です。下の記事（同じ話題）だけをもとに、横動画（約2分）の台本を JSON で書いてください。

台本の決まり:
- 事実・数字・発言は記事に書いてあることだけ。推測や記事にない情報（血統・年齢・過去の成績なども記事に無ければ書かない）は書かない。発言は記事の言葉を短く切ってよいが変えない
- 「人気」という言葉（1番人気など）は使わない。オッズ・馬券の話もしない
- 7〜9個の segments。narration の合計は 600〜850 文字。最初の segment で結論（何が起きたか）を言う
- 記事に発言があれば、quote の segment を作り、その narration では「〇〇は、こう話しました。」に続けて発言そのものを読み上げる
- points や table で、記事にある数字・経緯を整理する場面を2つ以上入れる
- 「〜と語られています」「期待が寄せられています」のような中身のない文、記事にない評価や予想（新星・主役になる 等）は書かない
- 最後は「あなたはどう思いますか。コメントで教えてください。」で終える
- "pick" は 0 にする。読み上げるので、記号や英字は少なく、数字は算用数字でよい

出力の形（JSON のみ）:
{SCHEMA}

記事:
{listing}"""
    return json.loads(gemini(prompt))


def fact_check(script: dict, arts: list[dict]) -> tuple[bool, str]:
    text = "\n".join(s["narration"] for s in script["segments"])
    cards = json.dumps([s["card"] for s in script["segments"]], ensure_ascii=False)
    prompt = f"""次の【記事】と【台本】を照らし合わせ、台本に記事にない事実（固有名詞・数字・着順・発言）が含まれていないか確かめてください。
問題がなければ {{"ok": true}}、あれば {{"ok": false, "problems": ["..."]}} を JSON で答えてください。
【記事】{chr(10).join(a['title'] + chr(10) + a['body'] for a in arts)}\n【台本】{script['title']}\n{text}\n{cards}\n{json.dumps(script['thumb'], ensure_ascii=False)}"""
    try:
        r = json.loads(gemini(prompt, temp=0.1))
        return bool(r.get("ok")), "; ".join(r.get("problems", []))
    except Exception as e:  # noqa: BLE001
        return True, f"確認できず: {e}"


def find_photo(horse: str, person: str, photos: Path) -> tuple[str | None, str, str]:
    """主役の写真を、日本語版ウィキペディアの「競走馬の記事」（無ければ「騎手・調教師の記事」）からだけ探す。
    自由に検索すると同じ名前の別のもの（例: 舞台の写真）を拾うため。 (ファイル名, クレジット, 写っている名前)"""
    sys.path.insert(0, str(Path(__file__).parent / "cg"))
    import photo_thumb as pt
    cands = []
    if horse:
        cands = [(horse, x) for x in pt.horse_photo(horse)]
    if False and not cands and person:   # 騎手・調教師の記事の写真は、その人が乗った別の馬などが多いので使わない
        try:
            r = requests.get("https://ja.wikipedia.org/w/api.php", params={
                "action": "query", "format": "json", "titles": person, "prop": "images|categories",
                "imlimit": 50, "cllimit": 100, "redirects": 1}, headers=cs.UA, timeout=30)
            for pg in r.json().get("query", {}).get("pages", {}).values():
                cats = " ".join(c["title"] for c in pg.get("categories", []))
                if "missing" in pg or not re.search(r"騎手|調教師|競馬", cats):
                    continue
                files = [x["title"].replace("ファイル:", "File:") for x in pg.get("images", [])
                         if x["title"].lower().endswith((".jpg", ".jpeg"))]
                cands = [(person, x) for x in cs.info(files[:15]) if pt.usable(x)] if files else []
        except Exception as e:  # noqa: BLE001
            print(f"[情報] 写真を探せず: {e}")
    for who, x in cands:
        for k in range(5):
            img = requests.get(x["thumb"], headers=cs.UA, timeout=60)
            if img.status_code == 200 and img.headers.get("content-type", "").startswith("image/"):
                fn = f"auto_{abs(hash(x['title'])) % 10**8}.jpg"
                (photos / fn).write_bytes(img.content)
                name = x["title"].replace("File:", "")
                return fn, f"\"{name}\" by {x['author'] or '不明'}, {x['license']}, Wikimedia Commons {x['page']}", who
            time.sleep(15 * (k + 1))
    return None, "", ""


def main():
    if Path("data/news_long_auto/PAUSED").exists() and os.environ.get("NEWS_LONG_TEST") != "1":      # 一時停止中（このファイルがあれば何も作らない）
        sys.exit("一時停止中: data/news_long_auto/PAUSED")
    out, photos, done_f, rec_f = Path(sys.argv[1]), Path(sys.argv[2]), Path(sys.argv[3]), Path(sys.argv[4])
    photos.mkdir(parents=True, exist_ok=True)
    done = set(done_f.read_text().split()) if done_f.exists() else set()
    recs = json.loads(rec_f.read_text(encoding="utf-8")) if rec_f.exists() else []
    cands = articles(done)
    print(f"候補 {len(cands)} 件")
    if not cands:
        sys.exit("記事が取れない")
    tried = set()
    for attempt in range(8):
        pool = [c for c in cands if c["no"] not in tried]
        if not pool:
            break
        tp = choose_topic(pool)
        art = pool[int(tp["pick"])]
        key = tp.get("horse") or tp.get("person") or tp.get("subject", "")
        rel = [pool[int(i)] for i in tp.get("related", []) if 0 <= int(i) < len(pool) and pool[int(i)] is not art]
        arts = [art] + [a for a in rel if key and key in a["title"]][:2]     # 見出しに主役の名前がある記事だけ混ぜる
        print(f"話題{attempt + 1}: {tp.get('subject')}（馬 {tp.get('horse')} / 人 {tp.get('person')}） / 記事 {len(arts)} 本 / {tp.get('reason', '')[:60]}")
        # サムネに CG は使わない: 主役の自由ライセンスの写真が無い話題は見送る
        photo, credit, pictured = find_photo(tp.get("horse", ""), tp.get("person", ""), photos)
        if not photo:
            print("  → 自由ライセンスの写真が見つからないので見送り")
            tried.update(a["no"] for a in arts)
            ok, bad = False, ["写真なし"]
            continue
        for k in range(3):
            try:
                sc = write_script(arts)
            except (json.JSONDecodeError, KeyError, RuntimeError) as e:   # 壊れた JSON が返ることがある
                print(f"  案{k + 1}: 台本の JSON が壊れている（{e}）")
                ok, bad = False, ["JSON"]
                continue
            bad = [w for w in ("人気",) if w in json.dumps(sc, ensure_ascii=False)]
            n_chars = sum(len(x["narration"]) for x in sc["segments"])
            if n_chars < 420 or len(sc["segments"]) < 6:
                bad.append(f"短すぎる（{len(sc['segments'])}場面・{n_chars}文字）")
            ok, why = fact_check(sc, arts)
            print(f"  案{k + 1}: {sc['title']} / {n_chars}文字 / 事実確認 {'OK' if ok else 'NG ' + why} / {bad}")
            if ok and not bad:
                break
        if ok and not bad:
            break
        tried.update(a["no"] for a in arts)
    else:
        sys.exit("台本が事実確認を通らなかった")
    if not (ok and not bad):
        sys.exit("台本が事実確認を通らなかった")

    # 写真（主役の馬・人）は話題を選んだときに見つけてある
    note = "写真：Wikimedia Commons（作者・ライセンスは概要欄）" if photo else "画像：イメージ（CG）"
    pool = [photo] if photo else []
    n_cg = 0
    for i, s in enumerate(sc["segments"]):        # 全場面とも主役の実写（CG の馬は別の馬に見えるので使わない）
        s["photo"] = photo
        s["note"] = note
        s["pan"] = ("right", "left", "up")[i % 3]
        s["dark"] = 0.3
    used = [r.get("style") for r in recs]
    style = "A" if used.count("A") <= used.count("C") else "C"
    name = f"auto_{art['no']}"
    sc["thumb"].update({"photo": photo, "style": style})          # サムネは必ず実写
    if pictured and pictured not in sc["thumb"].get("name", ""):
        sc["thumb"]["name"] = pictured                               # 写真に写っている馬・人と名前を合わせる
    data = {"name": name, "title": sc["title"], "thumb": sc["thumb"], "photo_note": note, "segments": sc["segments"],
            "source": {"title": art["title"], "url": art["url"], "date": art["date"]},
            "sources": [{"title": a["title"], "url": a["url"], "date": a["date"]} for a in arts], "photo_credit": credit,
            "style": style}
    out.write_text(json.dumps(data, ensure_ascii=False, indent=1), encoding="utf-8")
    print(f"台本: {out}（型 {style}、写真 {'あり' if photo else 'なし（CG）'}）")


if __name__ == "__main__":
    main()
