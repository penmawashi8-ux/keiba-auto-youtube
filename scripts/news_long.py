"""競馬ニュースの横動画（約3分）。人の言葉を中心に、写真（自由ライセンス）や CG の上に
中継風の板（見出し・発言・表・棒グラフ）を出し、Keita の声で読み上げる。

使い方: python scripts/news_long.py data/news_long/<名前>.json <写真のディレクトリ> <出力ディレクトリ> <フォント> <太字フォント>
出力: <名前>.mp4, <名前>_thumb.jpg（1280×720）, <名前>_chapters.txt（概要欄の目次）

JSON:
  {"name", "title", "thumb": {"photo", "badge": [2行], "band": [黒の行, 赤の行]},
   "photo_note"（画面右上の写真の注記の既定値）,
   "segments": [{"chapter", "photo", "pan", "dark", "note", "narration", "card": {...}}]}
  card の type: headline（見出し）/ quote（発言）/ table（表）/ bars（棒グラフ）/ points（箇条書き）
"""
import json
import subprocess
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).parent))
sys.path.insert(0, str(Path(__file__).parent / "cg"))
import compose as cp                 # noqa: E402
import foreign_intro as fi           # noqa: E402  写真の動き・板の重ね方・読み上げ
import sim_bgm as sb                 # noqa: E402

W, H = 1920, 1080
GOLD, RED, YELLOW = "0xE8C547", "0xD7141A", "0xFFE14D"


def chapter_tag(c, label):
    w = cp.text_w(label, 30) + 44
    c.rect(48, 44, 8, 52, RED)
    c.rect(56, 44, w, 52, cp.PLATE)
    c.text(label, 78, 54, 30, cp.WHITE)


def draw_card(c, card: dict, chapter: str, note: str):
    chapter_tag(c, chapter)
    if note:
        c.text(note, W - 30, 54, 24, "0xFFFFFF@0.85", anchor="r", shadow=True)
    t = card.get("type")
    if t == "headline":
        lines = card["lines"]
        y0 = H - 150 - 112 * len(lines)
        if card.get("badge"):
            bw = cp.text_w(card["badge"], 40) + 50
            c.rect(80, y0 - 84, bw, 66, RED)
            c.text(card["badge"], 105, y0 - 74, 40, cp.WHITE)
        c.rect(80, y0 - 10, 10, 112 * len(lines), GOLD)
        for j, ln in enumerate(lines):
            c.text(ln, 116, y0 + j * 112, 88, YELLOW if j == len(lines) - 1 else cp.WHITE, shadow=True)
        if card.get("sub"):
            c.text(card["sub"], 118, y0 + 112 * len(lines) + 10, 36, cp.WHITE, shadow=True)
    elif t == "quote":
        lines = card["lines"]
        x0, y0, w = 100, H - 120 - (150 + 84 * len(lines)), W - 200
        c.rect(x0, y0, w, 150 + 84 * len(lines), cp.PLATE)
        c.rect(x0, y0, w, 8, GOLD)
        c.text(card["who"], x0 + 44, y0 + 34, 40, GOLD)
        for j, ln in enumerate(lines):
            c.text(("「" if j == 0 else "　") + ln + ("」" if j == len(lines) - 1 else ""),
                   x0 + 40, y0 + 108 + j * 84, 60, cp.WHITE)
    elif t == "table":
        rows, cols = card["rows"], card["cols"]
        x0, y0 = card.get("x", 160), card.get("y", 190)
        w = sum(cols) + 60
        c.rect(x0, y0, w, 120 + 86 * len(rows), cp.PLATE)
        c.rect(x0, y0, w, 8, GOLD)
        c.text(card["title"], x0 + 36, y0 + 30, 44, GOLD)
        for j, r in enumerate(rows):
            y = y0 + 110 + j * 86
            hi = j in card.get("highlight", [])
            if hi:
                c.rect(x0 + 16, y - 10, w - 32, 76, "0xD7141A@0.55")
            x = x0 + 36
            for k, cell in enumerate(r):
                c.text(cell, x, y, 44 if k == 0 else 42, cp.WHITE if k else (YELLOW if hi else cp.SUB))
                x += cols[k]
    elif t == "bars":
        rows = card["rows"]
        x0, y0, w = 180, 190, 1560
        top = max(v for _, v, _ in rows)
        c.rect(x0, y0, w, 130 + 96 * len(rows), cp.PLATE)
        c.rect(x0, y0, w, 8, GOLD)
        c.text(card["title"], x0 + 36, y0 + 30, 44, GOLD)
        for j, (name, v, label) in enumerate(rows):
            y = y0 + 120 + j * 96
            hi = j in card.get("highlight", [])
            c.text(name, x0 + 40, y + 6, 48, YELLOW if hi else cp.WHITE)
            bw = int(820 * v / top)
            c.rect(x0 + 520, y + 10, bw, 52, RED if hi else "0x9AA5B1")
            c.text(label, x0 + 540 + bw, y + 8, 46, cp.WHITE)
        if card.get("foot"):
            c.text(card["foot"], x0 + 36, y0 + 130 + 96 * len(rows) + 16, 30, cp.SUB, shadow=True)
    elif t == "points":
        lines = card["lines"]
        x0, y0, w = 160, 210, 1600
        c.rect(x0, y0, w, 130 + 96 * len(lines), cp.PLATE)
        c.rect(x0, y0, w, 8, GOLD)
        c.text(card["title"], x0 + 40, y0 + 32, 46, GOLD)
        for j, ln in enumerate(lines):
            c.text("・" + ln, x0 + 40, y0 + 120 + j * 96, 52, cp.WHITE)


def mix_audio(silent: Path, voices: list, total: float, out: Path, tmp: Path):
    """声＋BGM。BGM は声と重なる音域を下げ、声が出ている間はさらに下げる。最後に -14 LUFS にそろえる"""
    bgm = sb.make_bgm([("calm", total)], tmp / "bgm.m4a")
    inputs = ["-i", str(silent), "-i", str(bgm)]
    fc = []
    for j, (t0, clip) in enumerate(voices):
        inputs += ["-i", clip]
        ms = int(t0 * 1000)
        fc.append(f"[{j + 2}:a]aformat=sample_rates=44100:channel_layouts=stereo,adelay={ms}|{ms}[v{j}]")
    fc.append("".join(f"[v{j}]" for j in range(len(voices))) +
              f"amix=inputs={len(voices)}:normalize=0:duration=longest,apad=whole_dur={total:.2f},"
              "highpass=f=80,acompressor=threshold=-20dB:ratio=3:attack=5:release=80,asplit=2[nar][key]")
    fc.append("[1:a]equalizer=f=2500:t=q:w=1.0:g=-6,volume=0.14[b]")
    fc.append("[b][key]sidechaincompress=threshold=0.02:ratio=6:attack=20:release=350[bd]")
    fc.append("[nar][bd]amix=inputs=2:normalize=0:duration=first,loudnorm=I=-14:TP=-1.5:LRA=9[a]")
    fi.run(["ffmpeg", "-v", "error", "-y", *inputs, "-filter_complex", ";".join(fc), "-map", "0:v", "-map", "[a]",
            "-c:v", "copy", "-c:a", "aac", "-b:a", "192k", "-t", f"{total:.2f}", "-movflags", "+faststart", str(out)])


def thumbnail(data: dict, photos: Path, out: Path, font_heavy: str):
    """サムネ（1280×720）: 左6割に写真、右に紺のパネル（金の縦線）。発言を大きく白で、馬名を金で。
    th = {"photo", "crop", "label": 小見出し, "quote": 発言の一言, "lines": [[文字, 大きさ, 色], ...]}"""
    th = data["thumb"]
    tmp = out.parent / "work_thumb"
    tmp.mkdir(parents=True, exist_ok=True)
    src = pick(th["photo"], photos)
    px = 1280 - 500
    items = [("label", th["label"], 40, "0x0B1A2E", px + 50, 70, ":box=1:boxcolor=0xE8C547:boxborderw=14"),
             ("qm", "“", 150, "0xE8C547", px + 34, 150, ""),
             ("quote", th["quote"], th.get("quote_size", 84), "white", px + 50, 250, "")]
    y = 400
    for j, (txt, size, col) in enumerate(th["lines"]):
        items.append((f"l{j}", txt, size, {"gold": "0xE8C547", "white": "white", "sub": "0xC9D1D9"}.get(col, col),
                      px + 50, y, ""))
        y += int(size * 1.25)
    dt = []
    for k, txt, size, col, x, yy, extra in items:
        (tmp / f"{k}.txt").write_text(txt, encoding="utf-8")
        dt.append(f"drawtext=textfile='{tmp / (k + '.txt')}':fontfile='{font_heavy}':fontsize={size}:fontcolor={col}:"
                  f"x={x}:y={yy}:expansion=none{extra}")
    crop = th.get("crop", "iw:ih:0:0")
    fc = (f"[0]crop={crop},scale={px}:720:force_original_aspect_ratio=increase,crop={px}:720,"
          f"eq=saturation=1.25:contrast=1.08[p];"
          f"color=0x0B1A2E:s=1280x720[bg];[bg][p]overlay=0:0[a];"
          f"color=0xE8C547:s=10x720[g];[a][g]overlay={px}:0,format=yuv420p," + ",".join(dt))
    fi.run(["ffmpeg", "-v", "error", "-y", "-i", str(src), "-filter_complex", fc, "-frames:v", "1", "-q:v", "2", str(out)])


def pick(f, photos: Path) -> Path:
    p = Path(f)
    if p.exists():
        return p
    return photos / f


def main():
    data = json.loads(Path(sys.argv[1]).read_text(encoding="utf-8"))
    photos, out, font, heavy = Path(sys.argv[2]), Path(sys.argv[3]), sys.argv[4], sys.argv[5]
    out.mkdir(parents=True, exist_ok=True)
    cp.W, cp.H = W, H
    tmp = out / f"work_{data['name']}"
    tmp.mkdir(parents=True, exist_ok=True)
    voice = fi.Voice(tmp / "voice")
    segs, voices, chapters, t = [], [], [], 0.0
    for i, s in enumerate(data["segments"]):
        clip, d = voice(s["narration"])
        sec = max(4.0, d + 1.0)
        if s.get("chapter") and (not chapters or chapters[-1][1] != s["chapter"]):
            chapters.append((t, s["chapter"]))
        bgv, segv = tmp / f"bg{i}.mp4", tmp / f"seg{i}.mp4"
        fi.background(pick(s["photo"], photos), bgv, W, H, sec, s.get("dark", 0.15), s.get("pan", "right"))
        png = fi.card(tmp, f"card{i}", font,
                      lambda c, s=s: draw_card(c, s["card"], s.get("chapter", ""), s.get("note", data.get("photo_note", ""))))
        fi.overlay_clip(bgv, [(png, 0.2, sec)], segv, sec)
        if clip:
            voices.append((t + 0.4, clip))
        segs.append(segv)
        t += sec
        print(f"  {i}: {s.get('chapter')} {sec:.1f}秒")
    lst = tmp / "segs.txt"
    lst.write_text("".join(f"file '{p.resolve()}'\n" for p in segs), encoding="utf-8")
    silent = tmp / "video.mp4"
    fi.run(["ffmpeg", "-v", "error", "-y", "-f", "concat", "-safe", "0", "-i", str(lst), "-c", "copy", str(silent)])
    total = fi.dur_of(silent)
    final = out / f"{data['name']}.mp4"
    if voices:
        mix_audio(silent, voices, total, final, tmp)
    else:
        fi.run(["cp", str(silent), str(final)])
    thumbnail(data, photos, out / f"{data['name']}_thumb.jpg", heavy)
    (out / f"{data['name']}_chapters.txt").write_text(
        "\n".join(f"{int(a // 60)}:{int(a % 60):02d} {b}" for a, b in chapters) + "\n", encoding="utf-8")
    print(f"{final}: {total:.1f}秒")


if __name__ == "__main__":
    main()
