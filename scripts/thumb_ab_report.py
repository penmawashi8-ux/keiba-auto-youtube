#!/usr/bin/env python3
"""サムネの型ごとの再生数を比べる。data/upload/newslong_*.json の "thumb_style"（A / C）と
research-output の投稿記録（sim/uploaded_<prefix>.txt）から動画を集め、YouTube の数字を取る。

使い方: python scripts/thumb_ab_report.py <投稿記録のディレクトリ> <出力 md>
"""
import json
import statistics
import sys
from datetime import datetime, timezone
from pathlib import Path

sys.path.insert(0, str(Path(__file__).parent))
from googleapiclient.discovery import build  # noqa: E402

from upload_custom_youtube import load_all_credentials  # noqa: E402


def main():
    rec, out = Path(sys.argv[1]), Path(sys.argv[2])
    items = []
    for f in sorted(Path("data/upload").glob("newslong_*.json")):
        u = json.loads(f.read_text(encoding="utf-8"))
        r = rec / f"uploaded_{u['prefix']}.txt"
        if r.exists() and u.get("thumb_style"):
            items.append((u, r.read_text().strip().rsplit("/", 1)[-1]))
    yt = build("youtube", "v3", credentials=load_all_credentials()[0])
    rows, by = [], {}
    for i in range(0, len(items), 50):
        chunk = items[i:i + 50]
        res = yt.videos().list(part="statistics,snippet,status", id=",".join(v for _, v in chunk)).execute()
        got = {x["id"]: x for x in res.get("items", [])}
        for u, vid in chunk:
            x = got.get(vid)
            if not x or x["status"]["privacyStatus"] != "public":
                continue
            pub = datetime.fromisoformat(x["snippet"]["publishedAt"].replace("Z", "+00:00"))
            days = max(1.0, (datetime.now(timezone.utc) - pub).total_seconds() / 86400)
            views = int(x["statistics"].get("viewCount", 0))
            rows.append((u["thumb_style"], views, round(views / days, 1), u["title"], vid))
            by.setdefault(u["thumb_style"], []).append(views)
    md = ["# サムネの型ごとの再生数", "", "| 型 | 本数 | 再生数の中央値 | 平均 |", "|---|---:|---:|---:|"]
    for st, vs in sorted(by.items()):
        md.append(f"| {st} | {len(vs)} | {statistics.median(vs):,.0f} | {statistics.mean(vs):,.0f} |")
    md += ["", "| 型 | 再生数 | 1日あたり | タイトル |", "|---|---:|---:|---|"]
    md += [f"| {a} | {b:,} | {c} | [{d}](https://youtu.be/{e}) |" for a, b, c, d, e in sorted(rows, key=lambda r: -r[1])]
    out.write_text("\n".join(md) + "\n", encoding="utf-8")
    print("\n".join(md))


if __name__ == "__main__":
    main()
