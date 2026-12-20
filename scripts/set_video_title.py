#!/usr/bin/env python3
"""アップロード済みの動画のタイトルだけを変える（説明・タグなどはそのまま）。

使い方: python scripts/set_video_title.py data/retitle/<名前>.json
  {"items": [{"video": "動画ID", "title": "新しいタイトル"}]}
"""
import json
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
from googleapiclient.discovery import build  # noqa: E402

from upload_custom_youtube import load_all_credentials  # noqa: E402


def main() -> None:
    items = json.loads(Path(sys.argv[1]).read_text(encoding="utf-8"))["items"]
    yt = build("youtube", "v3", credentials=load_all_credentials()[0])
    for it in items:
        vid, title = it["video"], it["title"]
        if not (1 <= len(title) <= 100) or "<" in title or ">" in title:
            raise SystemExit(f"タイトルが使えない（100文字以内・<>なし）: {title}")
        v = yt.videos().list(part="snippet", id=vid).execute()["items"]
        if not v:
            raise SystemExit(f"動画が見つからない: {vid}")
        sn = v[0]["snippet"]
        old = sn["title"]
        body = {"id": vid, "snippet": {"title": title, "categoryId": sn["categoryId"],
                                       "description": sn.get("description", ""), "tags": sn.get("tags", []),
                                       "defaultLanguage": sn.get("defaultLanguage", "ja")}}
        yt.videos().update(part="snippet", body=body).execute()
        now = yt.videos().list(part="snippet", id=vid).execute()["items"][0]["snippet"]["title"]
        print(f"{vid}: 「{old}」→「{now}」")
        if now != title:
            raise SystemExit("タイトルが変わっていない")


if __name__ == "__main__":
    main()
