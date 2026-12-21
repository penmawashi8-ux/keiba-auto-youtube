#!/usr/bin/env python3
"""チャンネルの最近の投稿の再生数・高評価・コメント数を一覧にする（投稿はしない）。

使い方: python scripts/channel_stats.py <開始日 YYYY-MM-DD> <出力 json>
"""
import json
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).parent))
from googleapiclient.discovery import build  # noqa: E402

from upload_custom_youtube import load_all_credentials  # noqa: E402


def main():
    since, out = sys.argv[1], Path(sys.argv[2])
    yt = build("youtube", "v3", credentials=load_all_credentials()[0])
    ch = yt.channels().list(part="contentDetails,statistics", mine=True).execute()["items"][0]
    uploads = ch["contentDetails"]["relatedPlaylists"]["uploads"]
    ids, token = [], None
    while True:
        r = yt.playlistItems().list(part="contentDetails", playlistId=uploads, maxResults=50, pageToken=token).execute()
        stop = False
        for it in r["items"]:
            if it["contentDetails"].get("videoPublishedAt", "9999")[:10] < since:
                stop = True
                continue
            ids.append(it["contentDetails"]["videoId"])
        token = r.get("nextPageToken")
        if stop or not token:
            break
    rows = []
    for i in range(0, len(ids), 50):
        r = yt.videos().list(part="snippet,statistics,contentDetails,status", id=",".join(ids[i:i + 50])).execute()
        for v in r["items"]:
            if v["status"].get("privacyStatus") != "public":
                continue
            s = v["statistics"]
            rows.append({"id": v["id"], "title": v["snippet"]["title"], "published": v["snippet"]["publishedAt"],
                         "duration": v["contentDetails"]["duration"], "views": int(s.get("viewCount", 0)),
                         "likes": int(s.get("likeCount", 0)), "comments": int(s.get("commentCount", 0))})
    rows.sort(key=lambda x: x["published"])
    # 再生時間（YouTube Analytics）。認証の範囲が足りなければ飛ばす
    try:
        import datetime
        ya = build("youtubeAnalytics", "v2", credentials=load_all_credentials()[0])
        by = {x["id"]: x for x in rows}
        ids_ = list(by)
        for i in range(0, len(ids_), 200):
            r = ya.reports().query(ids="channel==MINE", startDate=since, endDate=datetime.date.today().isoformat(),
                                   metrics="views,estimatedMinutesWatched,averageViewDuration,averageViewPercentage",
                                   dimensions="video", filters="video==" + ",".join(ids_[i:i + 200]),
                                   maxResults=200).execute()
            for vid, v, m, avd, avp in r.get("rows", []):
                by[vid].update({"a_views": v, "minutes": m, "avg_sec": avd, "avg_pct": avp})
        print(f"再生時間: {sum('minutes' in x for x in rows)} 本分")
    except Exception as e:  # noqa: BLE001
        print(f"[警告] 再生時間が取れない: {type(e).__name__}: {str(e)[:300]}")
    out.write_text(json.dumps({"channel": ch["statistics"], "videos": rows}, ensure_ascii=False, indent=1))
    for x in sorted(rows, key=lambda x: -x["views"])[:30]:
        print(x["views"], x["published"][:16], x["duration"], x["title"])


if __name__ == "__main__":
    main()
