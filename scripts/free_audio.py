#!/usr/bin/env python3
"""一般的なフリー音源（魔王魂の BGM・効果音ラボの効果音）を動画を作るときに取ってくる。

どちらも再配布禁止なので、音源ファイルはリポジトリに入れない（このリポジトリは公開）。
GitHub Actions の中で取得して動画に混ぜるだけにする。
  魔王魂   https://maou.audio/rule/            商用・収益化OK、表記任意（「音楽：魔王魂」）
  効果音ラボ https://soundeffect-lab.info/agreement/  商用・収益化OK、表記不要
"""
import subprocess
import time
from pathlib import Path

import requests

UA = {"User-Agent": "Mozilla/5.0 (X11; Linux x86_64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/124 Safari/537.36"}
CACHE = Path.home() / ".cache" / "free_audio"
CREDIT = "音楽：魔王魂／効果音：効果音ラボ"


def _get(url: str, out: Path, referer: str) -> Path:
    if out.exists() and out.stat().st_size > 1000:
        return out
    out.parent.mkdir(parents=True, exist_ok=True)
    for k in range(3):
        r = requests.get(url, headers={**UA, "Referer": referer}, timeout=60)
        if r.status_code == 200 and len(r.content) > 1000:
            out.write_bytes(r.content)
            return out
        print(f"  取得失敗 HTTP {r.status_code}: {url}")
        time.sleep(3 * (k + 1))
    raise RuntimeError(f"音源が取れない: {url}")


def maou(track: str) -> Path:
    """track は曲ページの名前（例 bgm_piano41）"""
    return _get(f"https://maou.audio/dl/{track}/maou_{track}.mp3", CACHE / f"maou_{track}.mp3",
                f"https://maou.audio/{track}/")


def selab(path: str) -> Path:
    """path は効果音ラボのパス（例 anime/mp3/sceneswitch1.mp3）"""
    return _get(f"https://soundeffect-lab.info/sound/{path}", CACHE / ("se_" + path.replace("/", "_")),
                "https://soundeffect-lab.info/sound/" + path.split("/")[0] + "/")


def bed(track_file: Path, total: float, out: Path) -> Path:
    """BGM を動画の長さに合わせる（足りなければループ）。音量をそろえ、頭と終わりはフェード"""
    ext = Path(out).suffix.lower()
    codec = ["-c:a", "pcm_s16le"] if ext == ".wav" else ["-c:a", "libmp3lame", "-q:a", "2"] if ext == ".mp3" \
        else ["-c:a", "aac", "-b:a", "192k"]
    subprocess.run(["ffmpeg", "-y", "-loglevel", "error", "-stream_loop", "-1", "-i", str(track_file),
                    "-t", f"{total:.2f}", "-af",
                    f"loudnorm=I=-20:TP=-2,afade=t=in:d=0.8,afade=t=out:st={max(total - 2.0, 0):.2f}:d=2.0",
                    "-ar", "48000", "-ac", "2", *codec, str(out)], check=True)
    return out
