#!/usr/bin/env python3
"""news_long_auto.py の台本と news_long.py の動画を YouTube に投稿し、記録を更新する。
使い方: python scripts/news_long_publish.py <台本 json> <動画のディレクトリ> <済みリスト> <記録 json> <privacy>"""
import json
import subprocess
import sys
from datetime import datetime, timedelta, timezone
from pathlib import Path


def main():
    sc_f, d, done_f, rec_f, privacy = Path(sys.argv[1]), Path(sys.argv[2]), Path(sys.argv[3]), Path(sys.argv[4]), sys.argv[5]
    sc = json.loads(sc_f.read_text(encoding="utf-8"))
    name, style = sc["name"], sc["style"]
    chapters = (d / f"{name}_chapters.txt").read_text(encoding="utf-8").strip()
    src = sc["source"]
    lead = sc["segments"][0]["narration"]
    srcs = "\n".join(f"・netkeiba「{a['title']}」{a['date']} {a['url']}" for a in sc.get("sources", [src]))
    photo = (f"・{sc['photo_credit']}\n" if sc.get("photo_credit") else "") + "・CGの画像はイメージです（馬の3Dモデル：Quaternius, CC0）\n・BGM：オリジナル"
    desc = f"""{lead}
記事をもとに、関係者の言葉とデータで振り返ります。予想・買い目の動画ではありません。

▼この動画の内容
{chapters}

▼出典
{srcs}

▼写真・素材
{photo}

#競馬 #競馬ニュース #{sc['thumb']['name']}"""
    url_f = d / f"uploaded_{name}.txt"
    subprocess.run([sys.executable, "scripts/upload_custom_youtube.py", "--file", str(d / f"{name}.mp4"),
                    "--title", sc["title"], "--description", desc,
                    "--tags", f"競馬,競馬ニュース,{sc['thumb']['name']}", "--thumbnail", str(d / f"{name}_thumb_{style}.jpg"),
                    "--privacy", privacy, "--url-out", str(url_f)], check=True)
    url = url_f.read_text().strip()
    recs = json.loads(rec_f.read_text(encoding="utf-8")) if rec_f.exists() else []
    recs.append({"name": name, "style": style, "url": url, "title": sc["title"], "source": src["url"],
                 "posted": datetime.now(timezone(timedelta(hours=9))).isoformat(timespec="minutes")})
    rec_f.write_text(json.dumps(recs, ensure_ascii=False, indent=1), encoding="utf-8")
    done = set(done_f.read_text().split()) if done_f.exists() else set()
    done.update(a["url"].split("no=")[-1] for a in sc.get("sources", [src]))
    done_f.write_text("\n".join(sorted(done)) + "\n")
    print("投稿:", url, "型", style)


if __name__ == "__main__":
    main()
