#!/usr/bin/env python3
"""保存してある台本（research-output の sim/news_long_auto/<name>_script.json）から横動画を作り直して投稿し直す。
写真は台本のクレジットにある Commons のファイルを取り直す。
使い方: python scripts/news_long_rebuild.py <name> <写真ディレクトリ> <台本の出力先>"""
import json
import re
import subprocess
import sys
import time
from pathlib import Path

import requests

sys.path.insert(0, str(Path(__file__).parent))
import commons_search as cs   # noqa: E402


def main():
    name, photos, out = sys.argv[1], Path(sys.argv[2]), Path(sys.argv[3])
    photos.mkdir(parents=True, exist_ok=True)
    sc = json.loads(subprocess.run(["git", "show", f"FETCH_HEAD:sim/news_long_auto/{name}_script.json"],
                                   capture_output=True, check=True).stdout)
    title = re.match(r'"([^"]+)"', sc["photo_credit"]).group(1)
    x = cs.info([f"File:{title}"])[0]
    for k in range(5):
        r = requests.get(x["thumb"], headers=cs.UA, timeout=60)
        if r.status_code == 200 and r.headers.get("content-type", "").startswith("image/"):
            (photos / sc["thumb"]["photo"]).write_bytes(r.content)
            break
        time.sleep(15 * (k + 1))
    else:
        sys.exit("写真を取れない")
    out.write_text(json.dumps(sc, ensure_ascii=False, indent=1), encoding="utf-8")
    print("台本:", sc["title"])


if __name__ == "__main__":
    main()
