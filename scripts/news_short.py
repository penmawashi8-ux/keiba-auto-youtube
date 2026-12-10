"""ニュース横動画の宣伝用ショート（縦 1080×1920、40秒前後）。

使い方: python scripts/news_short.py data/news_short/<名前>.json <写真のディレクトリ> <出力ディレクトリ> <フォント> <太字フォント>
出力: <名前>.mp4, <名前>_thumb.jpg（1080×1920）
JSON: {"name", "thumb": {"photo", "crop", "label", "big", "name", "sub"},
       "segments": [{"photo", "crop", "note", "narration", "card": {...}}]}
  card の type: hook（大きな2行）/ quote（発言）/ bars（棒グラフ）/ points（箇条書き）/ cta（本編へ）
"""
import json
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).parent))
sys.path.insert(0, str(Path(__file__).parent / "cg"))
import compose as cp                 # noqa: E402
import foreign_intro as fi           # noqa: E402
import news_long as nl               # noqa: E402

W, H = 1080, 1920
GOLD, RED, YELLOW = "0xE8C547", "0xD7141A", "0xFFE14D"


def fit(t, size, maxw):
    return nl.fit(t, size, maxw)


def draw(c, card, note):
    if note:
        c.text(note, W - 24, 1210, 22, "0xFFFFFF@0.85", anchor="r", shadow=True)
    t = card["type"]
    y0 = 1260
    if t == "hook":
        if card.get("badge"):
            bw = cp.text_w(card["badge"], 44) + 50
            c.rect(60, 250, bw, 72, RED)
            c.text(card["badge"], 85, 260, 44, cp.WHITE)
        for j, ln in enumerate(card["lines"]):
            c.text(ln, W / 2, 360 + j * 150, fit(ln, 120, W - 100), YELLOW if j else cp.WHITE, anchor="c", shadow=True)
    elif t == "quote":
        lines = card["lines"]
        h = 140 + 86 * len(lines)
        c.rect(50, y0, W - 100, h, cp.PLATE)
        c.rect(50, y0, W - 100, 8, GOLD)
        c.text(card["who"], 90, y0 + 32, 42, GOLD)
        for j, ln in enumerate(lines):
            tx = ("「" if j == 0 else "　") + ln + ("」" if j == len(lines) - 1 else "")
            c.text(tx, 80, y0 + 100 + j * 86, fit(tx, 60, W - 160), cp.WHITE)
    elif t == "bars":
        rows = card["rows"]
        top = max(v for _, v, _ in rows)
        h = 150 + 150 * len(rows)
        c.rect(50, y0, W - 100, h, cp.PLATE)
        c.rect(50, y0, W - 100, 8, GOLD)
        c.text(card["title"], 90, y0 + 32, fit(card["title"], 46, W - 180), GOLD)
        for j, (name, v, label) in enumerate(rows):
            y = y0 + 110 + j * 150
            hi = j in card.get("highlight", [])
            c.text(name, 90, y, 48, YELLOW if hi else cp.WHITE)
            bw = int(640 * v / top)
            c.rect(90, y + 66, bw, 50, RED if hi else "0x9AA5B1")
            c.text(label, 110 + bw, y + 64, 50, cp.WHITE)
    elif t == "points":
        lines = card["lines"]
        h = 140 + 96 * len(lines)
        c.rect(50, y0, W - 100, h, cp.PLATE)
        c.rect(50, y0, W - 100, 8, GOLD)
        c.text(card["title"], 90, y0 + 32, fit(card["title"], 46, W - 180), GOLD)
        for j, ln in enumerate(lines):
            c.text("・" + ln, 80, y0 + 110 + j * 96, fit("・" + ln, 56, W - 160), cp.WHITE)
    elif t == "cta":
        c.rect(60, 1180, W - 120, 440, cp.PLATE)
        c.rect(60, 1180, W - 120, 8, GOLD)
        for j, ln in enumerate(card["lines"]):
            c.text(ln, W / 2, 1250 + j * 110, fit(ln, 76 if j == 0 else 64, W - 200), GOLD if j == 0 else cp.WHITE,
                   anchor="c")
        c.text("↓ 下の関連動画から", W / 2, 1530, 44, cp.SUB, anchor="c")


def thumbnail(data, photos, out, font_heavy):
    th = data["thumb"]
    tmp = out.parent / "work_sthumb"
    tmp.mkdir(parents=True, exist_ok=True)
    for k in ("label", "big", "name", "sub"):
        (tmp / f"{k}.txt").write_text(th[k], encoding="utf-8")

    def d(k, size, color, x, y, extra=""):
        return (f"drawtext=textfile='{tmp / (k + '.txt')}':fontfile='{font_heavy}':fontsize={size}:fontcolor={color}:"
                f"x={x}:y={y}:expansion=none{extra}")
    big = min(170, int((W - 80) / max(1, len(th["big"]))))
    name = min(110, int((W - 80) / max(1, len(th["name"]))))
    vf = ",".join([f"crop={th.get('crop', 'iw:ih:0:0')}", f"scale={W}:{H}:force_original_aspect_ratio=increase",
                   f"crop={W}:{H}", "eq=saturation=1.15:contrast=1.05",
                   d("label", 60, "white", 50, 180, ":box=1:boxcolor=0xC8102E:boxborderw=18"),
                   d("big", big, "white", "(w-text_w)/2", 1150, ":borderw=14:bordercolor=black"),
                   d("name", name, "0xFFE600", "(w-text_w)/2", 1150 + big + 40, ":borderw=11:bordercolor=black"),
                   d("sub", 70, "white", "(w-text_w)/2", 1150 + big + name + 90, ":borderw=9:bordercolor=black")])
    fi.run(["ffmpeg", "-v", "error", "-y", "-i", str(nl.pick(th["photo"], photos)), "-vf", vf, "-frames:v", "1",
            "-q:v", "2", str(out)])


def main():
    data = json.loads(Path(sys.argv[1]).read_text(encoding="utf-8"))
    photos, out, font, heavy = Path(sys.argv[2]), Path(sys.argv[3]), sys.argv[4], sys.argv[5]
    out.mkdir(parents=True, exist_ok=True)
    cp.W, cp.H = W, H
    tmp = out / f"work_{data['name']}"
    tmp.mkdir(parents=True, exist_ok=True)
    voice = fi.Voice(tmp / "voice")
    segs, voices, t = [], [], 0.0
    for i, s in enumerate(data["segments"]):
        clip, dur = voice(s["narration"])
        sec = max(3.0, dur + 0.6)
        src = nl.pick(s["photo"], photos)
        if s.get("crop"):
            cropped = tmp / f"crop{i}.jpg"
            fi.run(["ffmpeg", "-v", "error", "-y", "-i", str(src), "-vf", f"crop={s['crop']}", "-q:v", "2", str(cropped)])
            src = cropped
        bgv, segv = tmp / f"bg{i}.mp4", tmp / f"seg{i}.mp4"
        fi.background(src, bgv, W, H, sec, s.get("dark", 0.15), "up")
        png = fi.card(tmp, f"card{i}", font, lambda c, s=s: draw(c, s["card"], s.get("note", "")))
        fi.overlay_clip(bgv, [(png, 0.1, sec)], segv, sec)
        if clip:
            voices.append((t + 0.25, clip))
        segs.append(segv)
        t += sec
    lst = tmp / "segs.txt"
    lst.write_text("".join(f"file '{p.resolve()}'\n" for p in segs), encoding="utf-8")
    silent = tmp / "video.mp4"
    fi.run(["ffmpeg", "-v", "error", "-y", "-f", "concat", "-safe", "0", "-i", str(lst), "-c", "copy", str(silent)])
    total = fi.dur_of(silent)
    final = out / f"{data['name']}.mp4"
    nl.mix_audio(silent, voices, total, final, tmp) if voices else fi.run(["cp", str(silent), str(final)])
    thumbnail(data, photos, out / f"{data['name']}_thumb.jpg", heavy)
    print(f"{final}: {total:.1f}秒")


if __name__ == "__main__":
    main()
