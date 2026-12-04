#!/usr/bin/env python3
"""投稿済みの G1 シミュレーション動画（本編・ショート）に実写のサムネを付け、概要欄に写真のクレジットを足す。

使い方: python scripts/sim_rethumb.py <prefix> <フォント>
  research-output の sim/<prefix>_cg_plan.json・_cg_short_plan.json と sim/uploaded_<prefix>cg.txt・short.txt を使う
"""
import io
import subprocess
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).parent))
import yt_thumb  # noqa: E402
from googleapiclient.discovery import build  # noqa: E402
from googleapiclient.http import MediaIoBaseUpload  # noqa: E402
from upload_custom_youtube import load_all_credentials  # noqa: E402


def show(path):
    return subprocess.run(["git", "show", f"FETCH_HEAD:{path}"], capture_output=True, check=True).stdout


def main():
    prefix, font = sys.argv[1], sys.argv[2]
    yt = build("youtube", "v3", credentials=load_all_credentials()[0])
    work = Path("rethumb")
    work.mkdir(exist_ok=True)
    for kind, suffix, rec in (("本編", "_cg", "cg"), ("ショート", "_cg_short", "short")):
        vid = show(f"sim/uploaded_{prefix}{rec}.txt").decode().strip().rsplit("/", 1)[-1]
        plan = work / f"{prefix}{suffix}_plan.json"
        plan.write_bytes(show(f"sim/{prefix}{suffix}_plan.json"))
        out = work / f"{prefix}{suffix}_thumb.jpg"
        args = [sys.executable, "scripts/cg/photo_thumb.py", str(plan), str(out), font]
        if rec == "short":
            args.append("--vertical")
        if subprocess.run(args).returncode != 0:
            print(f"{kind} {vid}: 実写の写真が見つからない")
            continue
        credit = Path(str(out) + ".credit.txt").read_text(encoding="utf-8").strip()
        v = yt.videos().list(part="snippet", id=vid).execute()["items"][0]
        sn = v["snippet"]
        if "サムネの写真" not in sn["description"]:
            sn["description"] = sn["description"].replace("BGM：オリジナル", "BGM：オリジナル\n" + credit, 1)
            if credit not in sn["description"]:
                sn["description"] += "\n" + credit
            yt.videos().update(part="snippet", body={"id": vid, "snippet": {
                k: sn[k] for k in ("title", "description", "categoryId", "tags") if k in sn}}).execute()
        media = MediaIoBaseUpload(io.BytesIO(out.read_bytes()), mimetype="image/jpeg", resumable=False)
        yt_thumb.set_when_ready(yt, vid, media)
        print(f"{kind} {vid}: 実写サムネを設定。{credit}")


if __name__ == "__main__":
    main()
