#!/usr/bin/env python3
"""横動画3系統の伸びを比べる（投稿はしない）。

  ① 閲覧数の多いニュースの横型      … タイトルに「回閲覧・話題の競馬ニュース】」
  ② その日のいちばん見られたショートの横型 … タイトルが「12月15日 【…」のように月日で始まり、#Shorts なし
  ③ 写真入りのニュース横動画（1〜2分）… research-output の sim/news_long_auto/records.json などにある動画ID
     （記録に無くても、60秒以上で①②に当たらない横動画は③に入れる）
比べ方: ③が始まった日以降に公開された公開動画で、公開からの日数あたりの再生数・48時間時点に近い動画の再生数など。

使い方: python scripts/landscape_compare.py <③の動画IDを1行ずつ書いたファイル> <出力 md>
"""
import re
import statistics
import sys
from datetime import datetime, timezone
from pathlib import Path

sys.path.insert(0, str(Path(__file__).parent))
from googleapiclient.discovery import build  # noqa: E402

from upload_custom_youtube import load_all_credentials  # noqa: E402

SINCE = "2026-12-01"


def dur_sec(iso: str) -> int:
    m = re.fullmatch(r"P(?:\d+D)?T?(?:(\d+)H)?(?:(\d+)M)?(?:(\d+)S)?", iso or "")
    if not m:
        return 0
    h, mi, s = (int(x) if x else 0 for x in m.groups())
    return h * 3600 + mi * 60 + s


def main():
    long_ids = {l.strip() for l in Path(sys.argv[1]).read_text().split() if l.strip()}
    out = Path(sys.argv[2])
    yt = build("youtube", "v3", credentials=load_all_credentials()[0])
    ch = yt.channels().list(part="contentDetails", mine=True).execute()["items"][0]
    uploads = ch["contentDetails"]["relatedPlaylists"]["uploads"]
    ids, token = [], None
    while True:
        r = yt.playlistItems().list(part="contentDetails", playlistId=uploads, maxResults=50, pageToken=token).execute()
        stop = False
        for it in r["items"]:
            if it["contentDetails"].get("videoPublishedAt", "9999") < SINCE:
                stop = True
                continue
            ids.append(it["contentDetails"]["videoId"])
        token = r.get("nextPageToken")
        if stop or not token:
            break
    now = datetime.now(timezone.utc)
    rows = []
    for i in range(0, len(ids), 50):
        res = yt.videos().list(part="snippet,statistics,contentDetails,status", id=",".join(ids[i:i + 50])).execute()
        for x in res["items"]:
            if x["status"]["privacyStatus"] != "public":
                continue
            t = x["snippet"]["title"]
            d = dur_sec(x["contentDetails"]["duration"])
            if "回閲覧・話題の競馬ニュース】" in t:
                kind = "①閲覧数の多いニュース横型"
            elif x["id"] in long_ids:
                kind = "③写真入りニュース横動画"
            elif "#Shorts" in t or "#shorts" in t:
                continue
            elif re.match(r"\d{1,2}月\d{1,2}日\s", t):   # 長さに関係なく「月日 」で始まるのは②
                kind = "②その日のトップの横型"
            elif d > 70 and ("シミュレーション" not in t):
                kind = "③写真入りニュース横動画"
            else:
                continue
            pub = datetime.fromisoformat(x["snippet"]["publishedAt"].replace("Z", "+00:00"))
            if pub.isoformat() < SINCE:
                continue
            days = (now - pub).total_seconds() / 86400
            st = x["statistics"]
            rows.append({"kind": kind, "id": x["id"], "title": t, "pub": pub, "days": days, "dur": d,
                         "views": int(st.get("viewCount", 0)), "likes": int(st.get("likeCount", 0)),
                         "comments": int(st.get("commentCount", 0))})
    kinds = ["①閲覧数の多いニュース横型", "②その日のトップの横型", "③写真入りニュース横動画"]
    md = [f"# 横動画3系統の比較（{SINCE}以降に公開・公開中の動画、{now:%Y-%m-%d %H:%M} UTC 時点）", "",
          "| 系統 | 本数 | 再生数の合計 | 1本あたり（中央値） | 1本あたり（平均） | 最多 | 公開2日以上の動画の1日あたり再生（中央値） | 高評価の合計 |",
          "|---|---:|---:|---:|---:|---:|---:|---:|"]
    for k in kinds:
        rs = [r for r in rows if r["kind"] == k]
        if not rs:
            md.append(f"| {k} | 0 | − | − | − | − | − | − |")
            continue
        v = [r["views"] for r in rs]
        old = [r["views"] / r["days"] for r in rs if r["days"] >= 2]
        md.append(f"| {k} | {len(rs)} | {sum(v):,} | {statistics.median(v):,.0f} | {statistics.mean(v):,.0f} | {max(v):,} | "
                  f"{statistics.median(old):,.1f} | {sum(r['likes'] for r in rs)} |" if old else
                  f"| {k} | {len(rs)} | {sum(v):,} | {statistics.median(v):,.0f} | {statistics.mean(v):,.0f} | {max(v):,} | − | "
                  f"{sum(r['likes'] for r in rs)} |")
    for k in kinds:
        md += ["", f"## {k}", "", "| 公開日 | 再生 | 長さ | タイトル |", "|---|---:|---:|---|"]
        for r in sorted((r for r in rows if r["kind"] == k), key=lambda r: r["pub"], reverse=True):
            md.append(f"| {r['pub'] + __import__('datetime').timedelta(hours=9):%m-%d %H:%M} | {r['views']:,} | {r['dur']}秒 | "
                      f"[{r['title'][:50]}](https://youtu.be/{r['id']}) |")
    out.write_text("\n".join(md) + "\n", encoding="utf-8")
    print("\n".join(md))


if __name__ == "__main__":
    main()
