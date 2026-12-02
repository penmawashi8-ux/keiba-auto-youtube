#!/usr/bin/env python3
"""投稿済みのニュース横動画のサムネを実写で作り直し、概要欄に写真のクレジットを足して、公開設定を変える。

使い方: python scripts/news_long_rethumb.py data/news_long_rethumb/<名前>.json <フォントのディレクトリ>
  {"items": [{"video": "動画ID", "script": "research-output 上の台本 json", "subjects": ["馬名", "人名"],
              "privacy": "public"}]}
主役（subjects の順）の自由ライセンスの写真が見つからない動画は、何も変えない（非公開のまま）。
"""
import io
import json
import subprocess
import sys
from pathlib import Path

import requests

sys.path.insert(0, str(Path(__file__).parent))
sys.path.insert(0, str(Path(__file__).parent / "cg"))
import commons_search as cs   # noqa: E402
import news_long as nl        # noqa: E402
import photo_thumb as pt      # noqa: E402
import yt_thumb               # noqa: E402
from googleapiclient.discovery import build  # noqa: E402
from googleapiclient.http import MediaIoBaseUpload  # noqa: E402
from upload_custom_youtube import load_all_credentials  # noqa: E402


def find(subjects):
    for name in subjects:
        c = pt.horse_photo(name)
        if not c:               # 人（騎手など）の記事。競走馬の記事でなくても、その人の名前の記事なら使う
            files, _ = cs.wiki_page_images("ja", name)
            files = [x for x in files if x.lower().endswith((".jpg", ".jpeg"))]
            c = [x for x in cs.info(files[:15]) if pt.usable(x)] if files else []
        print(f"  {name}: 候補 {len(c)}")
        if c:
            return name, c[0]
    return None, None


def main():
    cfg = json.loads(Path(sys.argv[1]).read_text(encoding="utf-8"))
    fonts = Path(sys.argv[2])
    yt = build("youtube", "v3", credentials=load_all_credentials()[0])
    work = Path("rethumb")
    work.mkdir(exist_ok=True)
    for it in cfg["items"]:
        vid = it["video"].rstrip("/").split("/")[-1]
        sc = json.loads(subprocess.run(["git", "show", f"FETCH_HEAD:{it['script']}"], capture_output=True,
                                       check=True).stdout)
        who, pick = find(it["subjects"])
        if not pick:
            print(f"{vid}: 実写の写真が見つからないので、そのまま（非公開）")
            continue
        img = None
        for k in range(5):
            r = requests.get(pick["thumb"], headers=cs.UA, timeout=60)
            if r.status_code == 200 and r.headers.get("content-type", "").startswith("image/"):
                img = r.content
                break
            __import__("time").sleep(15 * (k + 1))
        if not img:
            print(f"{vid}: 画像を取得できない")
            continue
        src = work / f"{vid}_src.jpg"
        src.write_bytes(img)
        sc["thumb"]["photo"] = str(src.resolve())
        sc["thumb"]["crop"] = "iw:ih:0:0"
        out = work / f"{vid}.jpg"
        nl.thumbnail(sc, work, out, str(fonts / "DelaGothicOne-Regular.ttf"), sc.get("style", "A"))
        credit = (f"・サムネの写真：{who}　\"{pick['title'].replace('File:', '')}\" by {pick['author'] or '不明'}, "
                  f"{pick['license']}, Wikimedia Commons {pick['page']}")
        v = yt.videos().list(part="snippet,status", id=vid).execute()["items"][0]
        sn = v["snippet"]
        if "サムネの写真" not in sn["description"]:
            sn["description"] = sn["description"].replace("▼写真・素材\n", "▼写真・素材\n" + credit + "\n", 1)
            if credit not in sn["description"]:
                sn["description"] += "\n" + credit
        st = v["status"]
        st["privacyStatus"] = it.get("privacy", st["privacyStatus"])
        body = {"id": vid, "snippet": {k: sn[k] for k in ("title", "description", "categoryId", "tags") if k in sn},
                "status": st}
        yt.videos().update(part="snippet,status", body=body).execute()
        media = MediaIoBaseUpload(io.BytesIO(out.read_bytes()), mimetype="image/jpeg", resumable=False)
        yt_thumb.set_when_ready(yt, vid, media)
        print(f"{vid}: サムネを {who} の写真で作り直し、{st['privacyStatus']} に。{credit}")


if __name__ == "__main__":
    main()
