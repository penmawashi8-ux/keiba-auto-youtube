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


def fit(text: str, size: int, maxw: float) -> int:
    """横幅に収まる文字の大きさ（収まらなければ小さくする）"""
    w = cp.text_w(text, size)
    return size if w <= maxw else max(24, int(size * maxw / w))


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
            c.text(ln, 116, y0 + j * 112, fit(ln, 88, W - 220), YELLOW if j == len(lines) - 1 else cp.WHITE, shadow=True)
        if card.get("sub"):
            c.text(card["sub"], 118, y0 + 112 * len(lines) + 10, 36, cp.WHITE, shadow=True)
    elif t == "quote":
        lines = card["lines"]
        x0, y0, w = 100, H - 120 - (150 + 84 * len(lines)), W - 200
        c.rect(x0, y0, w, 150 + 84 * len(lines), cp.PLATE)
        c.rect(x0, y0, w, 8, GOLD)
        c.text(card["who"], x0 + 44, y0 + 34, 40, GOLD)
        for j, ln in enumerate(lines):
            t2 = ("「" if j == 0 else "　") + ln + ("」" if j == len(lines) - 1 else "")
            c.text(t2, x0 + 40, y0 + 108 + j * 84, fit(t2, 60, w - 80), cp.WHITE)
    elif t == "table":
        rows = [[str(x) for x in r] for r in card["rows"]]
        n = max(len(r) for r in rows)
        rows = [r + [""] * (n - len(r)) for r in rows]
        fs = 44
        while True:                     # 列の幅は中身の文字幅から決める（重ならないように）。入らなければ文字を小さく
            cols = [max(cp.text_w(r[k], fs) for r in rows) + 60 for k in range(n)]
            if sum(cols) + 60 <= W - 200 or fs <= 26:
                break
            fs -= 2
        x0, y0 = card.get("x", 100), card.get("y", 190)
        w = max(sum(cols) + 60, cp.text_w(card["title"], 44) + 80)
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
                c.text(cell, x, y, fs, cp.WHITE if k else (YELLOW if hi else cp.SUB))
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
            c.text("・" + ln, x0 + 40, y0 + 120 + j * 96, fit("・" + ln, 52, w - 80), cp.WHITE)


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


def thumbnail(data: dict, photos: Path, out: Path, font_heavy: str, style: str | None = None):
    """サムネ（1280×720）。写真は全面。型は2つ（再生数を比べるため）:
      A … スポーツ新聞風: 白い極太文字＋黒い太縁、馬名は黄、左上に赤い札
      C … 新聞の見出しの切り抜き風: 白い紙の帯に黒い太字（少し傾ける）、馬名は赤、左上に黒い札
    th = {"photo", "crop", "label": 札, "quote": 発言の一言, "name": 馬名など, "sub": 補足}"""
    th = data["thumb"]
    style = style or th.get("style", "A")
    tmp = out.parent / f"work_thumb_{style}"
    tmp.mkdir(parents=True, exist_ok=True)
    src = pick(th["photo"], photos)
    fonts = Path(font_heavy).parent
    black = fonts / "ZenKakuGothicNew-Black.ttf"
    black = black if black.exists() else Path(font_heavy)
    for k in ("label", "quote", "name", "sub"):
        (tmp / f"{k}.txt").write_text(("「" + th[k] + "」") if (k == "quote" and style == "A") else
                                      (f"{th['name']} {th['sub']}" if k == "name" and style == "C" else th[k]),
                                      encoding="utf-8")

    def d(k, font, size, color, x, y, extra=""):
        return (f"drawtext=textfile='{tmp / (k + '.txt')}':fontfile='{font}':fontsize={size}:fontcolor={color}:"
                f"x={x}:y={y}:expansion=none{extra}")
    base = (f"[0]crop={th.get('crop', 'iw:ih:0:0')},scale=1280:720:force_original_aspect_ratio=increase,"
            f"crop=1280:720,eq=saturation=1.15:contrast=1.05")
    qsize = min(118, int(1150 / max(1, len(th["quote"]) + 2)))
    if style == "A":
        fc = base + "," + ",".join([
            d("label", font_heavy, 46, "white", 40, 40, ":box=1:boxcolor=0xC8102E:boxborderw=14"),
            d("quote", font_heavy, qsize, "white", 30, 330, ":borderw=12:bordercolor=black"),
            d("name", font_heavy, min(96, int(1180 / max(1, len(th["name"])))), "0xFFE600", 40, 500,
              ":borderw=10:bordercolor=black"),
            d("sub", font_heavy, 56, "white", 46, 620, ":borderw=8:bordercolor=black")])
        args = ["-i", str(src)]
    else:
        def est(t, size):                      # 文字の横幅の見積もり（全角は1文字ぶん、半角は0.6）
            return sum(size if ord(ch) > 0x2000 else size * 0.6 for ch in t)
        qt = (tmp / "quote.txt").read_text(encoding="utf-8")
        nt = (tmp / "name.txt").read_text(encoding="utf-8")
        qsize = 118
        while est(qt, qsize) > 1080 and qsize > 56:
            qsize -= 4
        nsize = 56
        while est(nt, nsize) > 1080 and nsize > 32:
            nsize -= 2
        qw = int(est(qt, qsize) + 90) // 2 * 2       # 紙の帯は文字に合わせた幅にする（文字がはみ出さないように）
        nw = int(est(nt, nsize) + 70) // 2 * 2
        fc = (base + "[p];"
              f"[1]format=rgba,{d('quote', black, qsize, 'black', '(w-text_w)/2', '(h-text_h)/2-6')},"
              "rotate=-0.04:c=none:ow=rotw(-0.04):oh=roth(-0.04)[s1];"
              f"[2]format=rgba,{d('name', black, nsize, '0xC8102E', '(w-text_w)/2', '(h-text_h)/2-4')},"
              "rotate=0.03:c=none:ow=rotw(0.03):oh=roth(0.03)[s2];"
              "[p][s1]overlay=40:420[q];[q][s2]overlay=60:585," +
              d("label", black, 40, "white", 44, 40, ":box=1:boxcolor=black:boxborderw=12"))
        args = ["-i", str(src), "-f", "lavfi", "-i", f"color=white:s={qw}x{int(qsize * 1.3) // 2 * 2}",
                "-f", "lavfi", "-i", f"color=white:s={nw}x{int(nsize * 1.6) // 2 * 2}"]
    fi.run(["ffmpeg", "-v", "error", "-y", *args, "-filter_complex", fc, "-frames:v", "1", "-q:v", "2", str(out)])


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
    for st in ("A", "C"):                  # 2つの型を両方作る（どちらを使うかは投稿のときに選ぶ）
        thumbnail(data, photos, out / f"{data['name']}_thumb_{st}.jpg", heavy, st)
    (out / f"{data['name']}_chapters.txt").write_text(
        "\n".join(f"{int(a // 60)}:{int(a % 60):02d} {b}" for a, b in chapters) + "\n", encoding="utf-8")
    print(f"{final}: {total:.1f}秒")


if __name__ == "__main__":
    main()
