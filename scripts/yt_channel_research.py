#!/usr/bin/env python3
"""他チャンネルの研究: 動画ごとの再生数・高評価・コメント・長さ・投稿時刻・タイトル・タグ・サムネイルを集める。

使い方: python scripts/yt_channel_research.py data/yt_channel_research.json out/yt_channel
  JSON: {"handles": ["baho-keiba"], "include_mine": true, "max_videos": 500}
出力: out/yt_channel/<handle>/videos.json, summary.json, thumbs/<順位>_<videoId>.jpg（再生数上位）
"""
import json
import re
import statistics
import sys
import urllib.request
from collections import Counter
from datetime import datetime, timedelta, timezone
from pathlib import Path

sys.path.insert(0, str(Path(__file__).parent))
from googleapiclient.discovery import build  # noqa: E402

from upload_custom_youtube import load_all_credentials  # noqa: E402

JST = timezone(timedelta(hours=9))


def iso_dur(s: str) -> int:
    m = re.fullmatch(r"P(?:(\d+)D)?T?(?:(\d+)H)?(?:(\d+)M)?(?:(\d+)S)?", s or "")
    if not m:
        return 0
    d, h, mi, se = (int(x or 0) for x in m.groups())
    return d * 86400 + h * 3600 + mi * 60 + se


def channel(yt, handle=None, mine=False):
    kw = {"mine": True} if mine else {"forHandle": handle}
    r = yt.channels().list(part="snippet,statistics,contentDetails,brandingSettings", **kw).execute()
    return r["items"][0] if r.get("items") else None


def videos_of(yt, uploads: str, limit: int):
    ids, tok = [], None
    while len(ids) < limit:
        r = yt.playlistItems().list(part="contentDetails", playlistId=uploads, maxResults=50, pageToken=tok).execute()
        ids += [x["contentDetails"]["videoId"] for x in r.get("items", [])]
        tok = r.get("nextPageToken")
        if not tok:
            break
    out = []
    for i in range(0, len(ids), 50):
        r = yt.videos().list(part="snippet,statistics,contentDetails", id=",".join(ids[i:i + 50])).execute()
        for v in r.get("items", []):
            st, sn = v.get("statistics", {}), v["snippet"]
            pub = datetime.fromisoformat(sn["publishedAt"].replace("Z", "+00:00")).astimezone(JST)
            th = sn.get("thumbnails", {})
            out.append({
                "id": v["id"], "title": sn["title"], "published": pub.isoformat(),
                "hour": pub.hour, "weekday": "月火水木金土日"[pub.weekday()],
                "duration": iso_dur(v["contentDetails"].get("duration")),
                "views": int(st.get("viewCount", 0)), "likes": int(st.get("likeCount", 0) or 0),
                "comments": int(st.get("commentCount", 0) or 0),
                "tags": sn.get("tags", []), "description": sn.get("description", "")[:600],
                "thumb": (th.get("maxres") or th.get("standard") or th.get("high") or {}).get("url"),
                "shorts_thumb": (th.get("shortsAspectRatio") or {}).get("url"),
            })
    return out


def summarize(ch, vids):
    now = datetime.now(JST)
    for v in vids:
        age = max(1.0, (now - datetime.fromisoformat(v["published"])).total_seconds() / 86400)
        v["age_days"] = round(age, 1)
        v["views_per_day"] = round(v["views"] / age, 1)
        v["short"] = v["duration"] <= 180
    views = [v["views"] for v in vids] or [0]
    subs = int(ch["statistics"].get("subscriberCount", 0))
    shorts = [v for v in vids if v["short"]]
    longs = [v for v in vids if not v["short"]]

    def stats(vs):
        if not vs:
            return {}
        vv = sorted(v["views"] for v in vs)
        return {"n": len(vs), "median": statistics.median(vv), "mean": round(statistics.mean(vv)),
                "p90": vv[int(len(vv) * 0.9) - 1] if len(vv) >= 10 else vv[-1], "max": vv[-1],
                "median_duration": statistics.median(v["duration"] for v in vs),
                "like_rate": round(sum(v["likes"] for v in vs) / max(1, sum(v["views"] for v in vs)), 4)}
    title_len = [len(v["title"]) for v in vids]
    words = Counter()
    for v in vids:
        for w in re.findall(r"【[^】]+】|[一-龥ァ-ヶー]{2,}|[A-Za-z0-9]+", v["title"]):
            words[w] += 1
    dates = sorted(v["published"][:10] for v in vids)
    return {
        "channel": ch["snippet"]["title"], "handle": ch["snippet"].get("customUrl"),
        "created": ch["snippet"]["publishedAt"], "description": ch["snippet"].get("description", "")[:800],
        "subscribers": subs, "total_views": int(ch["statistics"].get("viewCount", 0)),
        "video_count": int(ch["statistics"].get("videoCount", 0)), "fetched": len(vids),
        "first_upload": dates[0] if dates else None, "last_upload": dates[-1] if dates else None,
        "posts_per_day_last30": round(sum(1 for v in vids if v["age_days"] <= 30) / 30, 2),
        "all": stats(vids), "shorts": stats(shorts), "long": stats(longs),
        "views_over_subs_median": round(statistics.median(views) / max(1, subs), 2),
        "hours": Counter(v["hour"] for v in vids).most_common(),
        "weekdays": Counter(v["weekday"] for v in vids).most_common(),
        "title_len_median": statistics.median(title_len) if title_len else 0,
        "title_words": words.most_common(60),
        "top": [{k: v[k] for k in ("id", "title", "views", "views_per_day", "duration", "published", "likes", "comments")}
                for v in sorted(vids, key=lambda v: -v["views"])[:40]],
        "bottom": [{k: v[k] for k in ("id", "title", "views", "duration", "published")}
                   for v in sorted(vids, key=lambda v: v["views"])[:15]],
    }


def main():
    cfg = json.loads(Path(sys.argv[1]).read_text(encoding="utf-8"))
    out = Path(sys.argv[2])
    yt = build("youtube", "v3", credentials=load_all_credentials()[0])
    targets = [(h, channel(yt, handle=h)) for h in cfg["handles"]]
    if cfg.get("include_mine"):
        targets.append(("mine", channel(yt, mine=True)))
    for name, ch in targets:
        if not ch:
            print(f"見つからない: {name}")
            continue
        d = out / name
        (d / "thumbs").mkdir(parents=True, exist_ok=True)
        vids = videos_of(yt, ch["contentDetails"]["relatedPlaylists"]["uploads"], cfg.get("max_videos", 500))
        s = summarize(ch, vids)
        (d / "videos.json").write_text(json.dumps(vids, ensure_ascii=False, indent=1), encoding="utf-8")
        (d / "summary.json").write_text(json.dumps(s, ensure_ascii=False, indent=1), encoding="utf-8")
        for k, v in enumerate(sorted(vids, key=lambda v: -v["views"])[:cfg.get("thumbs", 24)], 1):
            url = v["shorts_thumb"] or v["thumb"]
            if url:
                try:
                    urllib.request.urlretrieve(url, d / "thumbs" / f"{k:02d}_{v['id']}.jpg")
                except Exception as e:  # noqa: BLE001
                    print(f"  サムネ取得失敗 {v['id']}: {e}")
        print(f"{s['channel']}: 登録者 {s['subscribers']:,} / 動画 {s['video_count']} / 取得 {len(vids)} / "
              f"再生中央値 {s['all'].get('median')}")


if __name__ == "__main__":
    main()
