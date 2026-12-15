#!/usr/bin/env python3
"""競馬の動画で最近よく見られているものを YouTube 検索で集める（他チャンネルの研究の入口）。

キーワードごとに「再生数の多い順」で直近の動画を集め、長さ・再生数・チャンネル登録者数・
登録者あたりの再生数（小さいチャンネルで伸びた動画ほど大きい）を並べる。サムネも保存する。

使い方: python scripts/yt_search_research.py data/yt_search_research.json out/yt_search
  JSON: {"queries": ["競馬 ニュース", ...], "days": 30, "pages": 1}
出力: out/yt_search/report.md, videos.json, thumbs/<区分>_<順位>_<videoId>.jpg
"""
import json
import re
import sys
import urllib.request
from collections import Counter, defaultdict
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


def main():
    cfg = json.loads(Path(sys.argv[1]).read_text(encoding="utf-8"))
    out = Path(sys.argv[2])
    (out / "thumbs").mkdir(parents=True, exist_ok=True)
    creds = load_all_credentials()
    yt = build("youtube", "v3", credentials=creds[0])
    mine = yt.channels().list(part="id", mine=True).execute()["items"][0]["id"]
    after = (datetime.now(timezone.utc) - timedelta(days=cfg.get("days", 30))).strftime("%Y-%m-%dT%H:%M:%SZ")
    hits = defaultdict(set)
    for q in cfg["queries"]:
        token = None
        for _ in range(cfg.get("pages", 1)):
            try:
                r = yt.search().list(part="id", q=q, type="video", order="viewCount", publishedAfter=after,
                                     regionCode="JP", relevanceLanguage="ja", maxResults=50, pageToken=token).execute()
            except Exception as e:  # noqa: BLE001  クォータ切れなど
                print("検索失敗", q, e)
                if len(creds) > 1:      # 別のプロジェクトの認証に切り替える（クォータは別）
                    creds.pop(0)
                    yt = build("youtube", "v3", credentials=creds[0])
                break
            for it in r["items"]:
                hits[it["id"]["videoId"]].add(q)
            token = r.get("nextPageToken")
            if not token:
                break
    ids = list(hits)
    print(f"候補 {len(ids)}本")
    vids = []
    for i in range(0, len(ids), 50):
        res = yt.videos().list(part="snippet,statistics,contentDetails", id=",".join(ids[i:i + 50])).execute()
        for x in res["items"]:
            sn, st = x["snippet"], x["statistics"]
            vids.append({"id": x["id"], "title": sn["title"], "channel": sn["channelTitle"], "channel_id": sn["channelId"],
                         "published": sn["publishedAt"], "dur": iso_dur(x["contentDetails"]["duration"]),
                         "views": int(st.get("viewCount", 0)), "likes": int(st.get("likeCount", 0)),
                         "comments": int(st.get("commentCount", 0)), "tags": sn.get("tags", [])[:15],
                         "desc": sn.get("description", "")[:300], "queries": sorted(hits[x["id"]]),
                         "thumb": (sn["thumbnails"].get("maxres") or sn["thumbnails"].get("high") or {}).get("url"),
                         "mine": sn["channelId"] == mine})
    chs = list({v["channel_id"] for v in vids})
    subs = {}
    for i in range(0, len(chs), 50):
        res = yt.channels().list(part="statistics,snippet", id=",".join(chs[i:i + 50])).execute()
        for c in res["items"]:
            subs[c["id"]] = (int(c["statistics"].get("subscriberCount", 0) or 0), c["snippet"].get("customUrl", ""),
                             int(c["statistics"].get("videoCount", 0) or 0))
    now = datetime.now(timezone.utc)
    for v in vids:
        s, handle, nvid = subs.get(v["channel_id"], (0, "", 0))
        v["subs"], v["handle"], v["channel_videos"] = s, handle, nvid
        v["ratio"] = v["views"] / max(s, 100)
        pub = datetime.fromisoformat(v["published"].replace("Z", "+00:00"))
        v["days"] = (now - pub).total_seconds() / 86400
        v["per_day"] = v["views"] / max(v["days"], 0.5)
        v["pub_jst"] = pub.astimezone(JST).strftime("%m-%d %a %H:%M")
        v["kind"] = "ショート" if v["dur"] <= 180 and ("#shorts" in (v["title"] + v["desc"]).lower() or v["dur"] <= 60) else "横動画"
    (out / "videos.json").write_text(json.dumps(vids, ensure_ascii=False, indent=1), encoding="utf-8")

    md = [f"# 競馬の動画 検索研究（直近{cfg.get('days', 30)}日・{len(vids)}本・{now.astimezone(JST):%Y-%m-%d}）", ""]
    for kind in ("横動画", "ショート"):
        vs = [v for v in vids if v["kind"] == kind]
        md += [f"## {kind}: 再生数の多い順（上位40）", "",
               "| # | 再生 | 登録者 | 再生/登録者 | 長さ | 公開(JST) | チャンネル | タイトル |", "|---:|---:|---:|---:|---:|---|---|---|"]
        for i, v in enumerate(sorted(vs, key=lambda v: -v["views"])[:40], 1):
            md.append(f"| {i} | {v['views']:,} | {v['subs']:,} | {v['ratio']:.1f} | {v['dur'] // 60}:{v['dur'] % 60:02d} | {v['pub_jst']} | "
                      f"{v['channel'][:16]}{'（自分）' if v['mine'] else ''} | [{v['title'][:60]}](https://youtu.be/{v['id']}) |")
            if i <= 25 and v["thumb"]:
                try:
                    urllib.request.urlretrieve(v["thumb"], out / "thumbs" / f"{'L' if kind == '横動画' else 'S'}_{i:02d}_{v['id']}.jpg")
                except Exception:  # noqa: BLE001
                    pass
        md += ["", f"### {kind}: 小さいチャンネル（登録者1万人未満）で伸びた動画（再生/登録者の大きい順）", "",
               "| 再生 | 登録者 | 再生/登録者 | 長さ | チャンネル | タイトル |", "|---:|---:|---:|---:|---|---|"]
        small = [v for v in vs if v["subs"] < 10000 and v["views"] >= 3000]
        for v in sorted(small, key=lambda v: -v["ratio"])[:25]:
            md.append(f"| {v['views']:,} | {v['subs']:,} | {v['ratio']:.1f} | {v['dur'] // 60}:{v['dur'] % 60:02d} | "
                      f"{v['channel'][:16]}（@{v['handle'].lstrip('@')}） | [{v['title'][:60]}](https://youtu.be/{v['id']}) |")
        # チャンネルごと: 検索に出た本数と再生の合計
        by = defaultdict(list)
        for v in vs:
            by[v["channel_id"]].append(v)
        md += ["", f"### {kind}: よく出てくるチャンネル（検索に出た動画の再生合計の多い順）", "",
               "| チャンネル | 登録者 | 本数 | 再生合計 | 1本あたり |", "|---|---:|---:|---:|---:|"]
        for cid, l in sorted(by.items(), key=lambda t: -sum(v["views"] for v in t[1]))[:20]:
            md.append(f"| {l[0]['channel'][:20]}（@{l[0]['handle'].lstrip('@')}） | {l[0]['subs']:,} | {len(l)} | "
                      f"{sum(v['views'] for v in l):,} | {sum(v['views'] for v in l) // len(l):,} |")
        # タイトルの特徴
        top = sorted(vs, key=lambda v: -v["views"])[:60]
        words = Counter()
        for v in top:
            for w in re.findall(r"【[^】]{1,12}】|「|！|？|\?|!|…|衝撃|まさか|引退|本音|激白|号泣|理由|真相|ヤバ|異例|史上初|速報|結果|予想|想定|最強|伝説", v["title"]):
                words[w] += 1
        md += ["", f"### {kind}: 上位60本のタイトルによく出る言葉", "", ", ".join(f"{w} {c}" for w, c in words.most_common(30)), ""]
        lens = sorted(v["dur"] for v in top)
        if lens:
            md.append(f"上位60本の長さ: 中央値 {lens[len(lens) // 2] // 60}分{lens[len(lens) // 2] % 60}秒")
        hours = Counter(int(v["pub_jst"].split()[-1][:2]) for v in top)
        md += [f"上位60本の公開時刻（JST）: " + ", ".join(f"{h}時 {c}" for h, c in sorted(hours.items())), ""]
    (out / "report.md").write_text("\n".join(md) + "\n", encoding="utf-8")
    print("\n".join(md))


if __name__ == "__main__":
    main()
