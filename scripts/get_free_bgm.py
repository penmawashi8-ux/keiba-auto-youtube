#!/usr/bin/env python3
"""ニュース動画のBGMに、魔王魂の明るい曲を1曲取ってきて assets/bgm に置く（取れなければ終了コード1）。

音源はリポジトリに入れない（再配布禁止・リポジトリは公開）。ランナーの上で取って使うだけ。
  python scripts/get_free_bgm.py assets/bgm
"""
import random
import subprocess
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).parent))
import free_audio as fa  # noqa: E402

# 明るい・ニュース向き（魔王魂の曲ページ名）
NEWS_TRACKS = ["bgm_acoustic10", "bgm_acoustic27", "bgm_acoustic41", "bgm_neorock57", "bgm_piano30"]


def main() -> None:
    out_dir = Path(sys.argv[1] if len(sys.argv) > 1 else "assets/bgm")
    out_dir.mkdir(parents=True, exist_ok=True)
    tracks = NEWS_TRACKS[:]
    random.shuffle(tracks)
    for t in tracks:
        try:
            src = fa.maou(t)
        except Exception as e:  # noqa: BLE001
            print(f"取れない: {t} {e}")
            continue
        out = out_dir / f"maou_{t}.mp3"
        subprocess.run(["ffmpeg", "-y", "-loglevel", "error", "-i", str(src), "-af", "loudnorm=I=-20:TP=-2",
                        "-ar", "44100", "-c:a", "libmp3lame", "-q:a", "2", str(out)], check=True)
        print(f"BGM: 魔王魂 {t} → {out}（{fa.CREDIT}）")
        return
    sys.exit(1)


if __name__ == "__main__":
    main()
