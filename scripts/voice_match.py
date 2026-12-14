#!/usr/bin/env python3
"""YouTube の動画の声が、どの読み上げ音声（VOICEVOX・edge-tts）に近いかを調べる。

1. target.wav（動画の音声。BGM 入り）を Whisper で文字起こしし、話している区間だけを取り出す
2. 同じ文を候補の声で読み上げる（VOICEVOX は話者・スタイル全部、edge-tts は日本語の声全部）
3. 話者の特徴量（ECAPA-TDNN、speechbrain）のコサイン類似度で近い順に並べる
   ＋声の高さ（基本周波数の中央値）と話す速さ（1秒あたりの文字数）も出す

入力: work/target.wav, 環境変数 VOICEVOX_URL（例 http://127.0.0.1:50021）
出力: out/ranking.md, out/target_clip.wav, out/cand_*.wav（上位の候補の読み上げ）
"""

import asyncio
import json
import os
import subprocess
import urllib.parse
import urllib.request
from pathlib import Path

WORK, OUT = Path("work"), Path("out")
OUT.mkdir(exist_ok=True)


def sh(*a):
    subprocess.run(a, check=True, capture_output=True)


def transcribe():
    from faster_whisper import WhisperModel
    m = WhisperModel("small", device="cpu", compute_type="int8")
    segs, _ = m.transcribe(str(WORK / "target.wav"), language="ja", vad_filter=True)
    return [(s.start, s.end, s.text) for s in segs]


def f0_median(path: Path) -> float:
    import librosa
    import statistics
    y, sr = librosa.load(str(path), sr=16000)
    f0, vflag, _ = librosa.pyin(y, fmin=60, fmax=500, sr=sr)
    vals = [v for v, ok in zip(f0, vflag) if ok and v == v]
    return statistics.median(vals) if vals else 0.0


def voicevox_speakers(url):
    with urllib.request.urlopen(f"{url}/speakers", timeout=30) as r:
        sp = json.load(r)
    return [(f"VOICEVOX:{s['name']}（{st['name']}）", st["id"]) for s in sp for st in s["styles"]]


def voicevox_say(url, sid, text, out):
    q = urllib.request.Request(f"{url}/audio_query?speaker={sid}&text={urllib.parse.quote(text)}", method="POST")
    with urllib.request.urlopen(q, timeout=120) as r:
        query = r.read()
    s = urllib.request.Request(f"{url}/synthesis?speaker={sid}", data=query, method="POST",
                               headers={"Content-Type": "application/json"})
    with urllib.request.urlopen(s, timeout=300) as r:
        out.write_bytes(r.read())


async def edge_list():
    import edge_tts
    vs = await edge_tts.list_voices()
    return [v["ShortName"] for v in vs if v["Locale"] == "ja-JP"] + ["en-US-AndrewMultilingualNeural",
            "en-US-AvaMultilingualNeural", "en-US-BrianMultilingualNeural", "en-US-EmmaMultilingualNeural"]


def main():
    import urllib.parse  # noqa: F401
    segs = transcribe()
    text = "".join(t for *_, t in segs).strip()
    print("文字起こし:", text)
    dur = sum(e - s for s, e, _ in segs)
    # 話している区間だけをつなぐ
    parts = []
    for i, (s, e, _) in enumerate(segs):
        p = WORK / f"seg{i}.wav"
        sh("ffmpeg", "-y", "-v", "error", "-i", str(WORK / "target.wav"), "-ss", f"{s}", "-to", f"{e}",
           "-ac", "1", "-ar", "16000", str(p))
        parts.append(p)
    lst = WORK / "list.txt"
    lst.write_text("".join(f"file '{p.resolve()}'\n" for p in parts))
    clip = OUT / "target_clip.wav"
    sh("ffmpeg", "-y", "-v", "error", "-f", "concat", "-safe", "0", "-i", str(lst), str(clip))

    from speechbrain.inference.speaker import EncoderClassifier
    import torch
    import torchaudio
    enc = EncoderClassifier.from_hparams("speechbrain/spkrec-ecapa-voxceleb", savedir="work/ecapa")

    def emb(path):
        w, sr = torchaudio.load(str(path))
        if sr != 16000:
            w = torchaudio.functional.resample(w, sr, 16000)
        return enc.encode_batch(w.mean(0, keepdim=True)).squeeze()

    tgt = emb(clip)
    sample = text[:80] or "こんにちは。今日は日本の車の換気方法について紹介します。"
    cands = []
    url = os.environ.get("VOICEVOX_URL")
    if url:
        try:
            for name, sid in voicevox_speakers(url):
                p = WORK / f"vv_{sid}.wav"
                try:
                    voicevox_say(url, sid, sample, p)
                    cands.append((name, p))
                except Exception as e:  # noqa: BLE001
                    print("VOICEVOX 失敗", name, e)
        except Exception as e:  # noqa: BLE001
            print("VOICEVOX につながらない:", e)
    import edge_tts
    for v in asyncio.run(edge_list()):
        p = WORK / f"edge_{v}.mp3"
        try:
            asyncio.run(edge_tts.Communicate(sample, v).save(str(p)))
            w = WORK / f"edge_{v}.wav"
            sh("ffmpeg", "-y", "-v", "error", "-i", str(p), "-ac", "1", "-ar", "16000", str(w))
            cands.append((f"edge-tts:{v}", w))
        except Exception as e:  # noqa: BLE001
            print("edge 失敗", v, e)

    rows = []
    for name, p in cands:
        sim = torch.nn.functional.cosine_similarity(tgt, emb(p), dim=0).item()
        rows.append((sim, name, p))
    rows.sort(reverse=True)
    tf0 = f0_median(clip)
    md = [f"# 声の近さ（{len(rows)}候補）", "", f"文字起こし: {text}", "",
          f"元の声: 高さ {tf0:.0f}Hz / 速さ {len(text) / dur:.1f}文字/秒（話している時間 {dur:.1f}秒）", "",
          "| 順位 | 候補 | 近さ | 高さ(Hz) |", "|---:|---|---:|---:|"]
    for i, (sim, name, p) in enumerate(rows[:20], 1):
        md.append(f"| {i} | {name} | {sim:.3f} | {f0_median(p):.0f} |")
        if i <= 6:
            sh("ffmpeg", "-y", "-v", "error", "-i", str(p), str(OUT / f"cand_{i}.wav"))
    (OUT / "ranking.md").write_text("\n".join(md) + "\n", encoding="utf-8")
    print("\n".join(md))


if __name__ == "__main__":
    main()
