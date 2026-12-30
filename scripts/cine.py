#!/usr/bin/env python3
"""ドキュメンタリー風（シネマ風）の場面を ffmpeg だけで描く部品。

見た目の決まりごと（2026年12月に動画の作り方を調べてまとめたもの）:
- 画面は明るく（2026年12月30日、ユーザー指摘「全体的に暗い」）。写真は暗くせず、文字は濃紺のふちどりで読ませる。文字の下敷きは黒でなく紺を薄く敷く
- 背景は真っ黒や無地にしない。馬の写真をぼかした背景か、写真そのものをゆっくり寄せる（ケン・バーンズ）
- 色は白＋アクセント1色（金）。赤は「負け・警告」だけに使う
- 文字は2書体だけ: 見出し・数字は極太ゴシック、引用（人の言葉）は明朝。文字には薄い影
- 文字は下から少しだけ上がりながらフェードイン（0.45秒・最後にゆっくり止まる）。1行ずつ時間をずらす
- 見出しの前に「01」のような章番号と、伸びていく細い金の線（下三分の一の名前表示も同じ線）
- 周辺減光は使わない。場面の頭と終わりはごく短い暗転だけ（粒子ノイズは動画が重くなりすぎるので入れない）
- 1画面に言うことは1つ。読む時間は「1秒4文字」を目安に（ナレーションの長さで場面の長さが決まる）
Pillow / numpy / drawbox は使わない（板は color 入力の overlay、グラデーションは geq）。
"""

import glob
from pathlib import Path

from sire_ranking_video import run

FPS = 30
WHITE, SUB, ACC, RED = "0xFFFFFF", "0xF3F1EA", "0xFFD23C", "0xFF4B3A"
BASE = "0x1B3F86"
NAVY, NAVY_RGB = "0x0A1A3C", (10, 32, 84)
DIM = 0.15          # 呼び出し側の dim（減光の強さ）に掛ける。1 にすると以前の暗い見た目に戻る
SHADE = 0.72        # 呼び出し側のグラデーションの濃さに掛ける


def font_path(kind: str) -> str:
    """kind: black（極太ゴシック）/ bold / serif（明朝）"""
    cands = {
        "black": ["NotoSansCJK-Black.ttc", "NotoSansCJKjp-Black.otf", "NotoSansCJK-Bold.ttc", "NotoSansCJKjp-Bold.otf"],
        "bold": ["NotoSansCJK-Bold.ttc", "NotoSansCJKjp-Bold.otf"],
        "serif": ["NotoSerifCJK-Bold.ttc", "NotoSerifCJKjp-Bold.otf", "NotoSerifCJK-SemiBold.ttc", "NotoSerifCJK-Regular.ttc"],
    }[kind] + ["NotoSansCJK-Bold.ttc", "NotoSansCJK-Regular.ttc", "ipag.ttf"]
    dirs = ["/usr/share/fonts", str(Path.home() / ".fonts"), "fonts"]
    import os
    extra = os.environ.get("CINE_FONT_DIR")
    if extra:
        dirs.insert(0, extra)
    for name in cands:
        for d in dirs:
            hits = glob.glob(f"{d}/**/{name}", recursive=True)
            if hits:
                return hits[0]
    raise RuntimeError("日本語フォントが見つかりません")


FONTS = {}


def F(kind: str) -> str:
    if kind not in FONTS:
        FONTS[kind] = font_path(kind)
    return FONTS[kind]


def text_width(s: str, size: int) -> float:
    return sum(size * (0.55 if ord(c) < 0x2E80 else 1.0) for c in s)


def fit(s: str, max_w: int, size: int) -> int:
    w = text_width(s, size)
    return size if w <= max_w else max(int(size * max_w / w), 12)


class Cine:
    def __init__(self, w: int, h: int, dur: float, work: Path, name: str):
        self.w, self.h, self.dur, self.work, self.name = w, h, dur, work, name
        self.inputs = ["-f", "lavfi", "-i", f"color=c={BASE}:s={w}x{h}:d={dur:.2f}:r={FPS}"]
        self.chains, self.cur, self.k, self.texts, self.n = [], "0:v", 1, [], 0
        self.until: float | None = None      # 入れておくと、以後の文字と板はこの時刻で消える（1場面の中でページをめくる）

    def _add(self, args: list[str]) -> int:
        self.inputs += args
        i = self.k
        self.k += 1
        return i

    def _over(self, label: str, x="0", y="0", extra="") -> None:
        out = f"o{self.k}_{len(self.chains)}"
        self.chains.append(f"[{self.cur}][{label}]overlay=x={x}:y={y}{extra}:shortest=0:eof_action=repeat[{out}]")
        self.cur = out

    # ---------------------------------------------------------- 背景
    def bg(self, photo: Path | None, fx=0.5, fy=0.5, mode="blur", dim=0.42, zoom=0.07) -> None:
        """mode=blur: ぼかして暗くした写真（文字を読ませる場面）/ sharp: 写真をゆっくり寄せる（題名・締め）"""
        if not photo:
            return
        w, h = self.w, self.h
        n = max(int(round(self.dur * FPS)), 1)
        if mode == "blur":      # 動かない背景なので、ぼかしは1枚だけ計算しておく
            still = self.work / f"{self.name}_blur{self.k}.png"
            run(["ffmpeg", "-y", "-loglevel", "error", "-i", str(photo), "-vf",
                 f"scale={w // 2}:{h // 2}:force_original_aspect_ratio=increase,crop={w // 2}:{h // 2},"
                 f"boxblur=22:2,scale={w}:{h},eq=brightness=-{dim * DIM:.3f}:saturation=1.1,"
                 f"colorchannelmixer=rr=.42:gg=.5:bb=.62:ba=0,lutrgb=r=val+14:g=val+46:b=val+104,setsar=1", "-frames:v", "1", str(still)])
            i = self._add(["-loop", "1", "-framerate", str(FPS), "-t", f"{self.dur:.2f}", "-i", str(still)])
            self.chains.append(f"[{i}:v]format=yuv420p[bg{i}]")
        else:
            i = self._add(["-loop", "1", "-framerate", str(FPS), "-t", f"{self.dur:.2f}", "-i", str(photo)])
            zw, zh = w * 2, h * 2       # 2倍に広げてから寄せる（位置が1画素ずつ飛んで揺れるのを防ぐ）
            self.chains.append(
                f"[{i}:v]scale={zw}:{zh}:force_original_aspect_ratio=increase:flags=lanczos,"
                f"crop={zw}:{zh}:x='(iw-{zw})*{fx}':y='(ih-{zh})*{fy}',"
                f"zoompan=z='1+{zoom}*on/{n}':x='(iw-iw/zoom)*{fx}':y='(ih-ih/zoom)*{fy}':d={n}:s={w}x{h}:fps={FPS},"
                f"eq=brightness={0.03 - dim * DIM:.3f}:contrast=1.04:saturation=1.12,setsar=1,format=yuv420p[bg{i}]")
        self._over(f"bg{i}")

    def gradient(self, start=0.35, strength=0.9, top=False, left=False) -> None:
        """下（top なら上、left なら左）に向かって黒くなる帯（文字の下敷き）"""
        w, h = self.w, self.h
        n = max(1, round(self.dur * FPS))
        i = self._add(["-f", "lavfi", "-i", f"color=c=black:s={w}x{h}:d={1 / FPS:.4f}:r={FPS}"])
        pos = "(W-X)/W" if left else "(H-Y)/H" if top else "Y/H"
        a = f"255*{strength * SHADE:.3f}*clip(({pos}-{start})/(1-{start}),0,1)"
        self.chains.append(f"[{i}:v]format=rgba,geq=r={NAVY_RGB[0]}:g={NAVY_RGB[1]}:b={NAVY_RGB[2]}:a='{a}',"      # 毎フレーム同じ絵なので、1枚だけ計算して繰り返す
                           f"loop=loop={n}:size=1:start=0,setpts=N/{FPS}/TB[gr{i}]")
        self._over(f"gr{i}")

    def photo_card(self, photo: Path, x: int, y: int, pw: int, ph: int, fx=0.5, fy=0.5, at=0.2) -> None:
        """横に置く写真（ゆっくり寄る・ふわっと出る）"""
        n = max(int(round(self.dur * FPS)), 1)
        zw, zh = pw * 3, ph * 3
        i = self._add(["-loop", "1", "-framerate", str(FPS), "-t", f"{self.dur:.2f}", "-i", str(photo)])
        self.chains.append(
            f"[{i}:v]scale={zw}:{zh}:force_original_aspect_ratio=increase:flags=lanczos,"
            f"crop={zw}:{zh}:x='(iw-{zw})*{fx}':y='(ih-{zh})*{fy}',"
            f"zoompan=z='1+0.06*on/{n}':x='(iw-iw/zoom)*{fx}':y='(ih-ih/zoom)*{fy}':d={n}:s={pw}x{ph}:fps={FPS},"
            f"setsar=1,format=rgba,fade=t=in:st={at:.2f}:d=0.6:alpha=1[pc{i}]")
        self._over(f"pc{i}", str(x), str(y))

    def bar(self, color: str, w: int, h: int, x: int, y: int, at=0.0, grow=True, alpha=1.0) -> None:
        """細い線・板（左から伸びる）"""
        w, h = max(int(w), 2), max(int(h), 2)
        i = self._add(["-f", "lavfi", "-i", f"color=c={color}:s={w}x{h}:d={self.dur:.2f}:r={FPS}"])
        lab = f"{i}:v"
        on = f"gte(t,{at:.2f})" if self.until is None else f"between(t,{at:.2f},{self.until - 0.15:.2f})"
        if alpha < 1:
            self.chains.append(f"[{i}:v]format=rgba,colorchannelmixer=aa={alpha}[ba{i}]")
            lab = f"ba{i}"
        if grow:
            p = f"clip((t-{at:.2f})/0.6,0,1)"
            xx = f"'{x}-{w}+{w}*(1-pow(1-{p},3))'"
            # 伸びる前の部分は左側に隠す（板の左にある背景を上書きしないよう、x が左に出るだけ）
            self._over(lab, xx, str(y), f":enable='{on}'")
        else:
            self._over(lab, str(x), str(y), f":enable='{on}'")

    # ---------------------------------------------------------- 文字
    def text(self, s: str, x, y, size: int, color=WHITE, font="black", at: float | None = 0.0,
             maxw: int | None = None, shadow=True, rise=26, stroke=0, box: str | None = None, alpha=1.0) -> None:
        if maxw:
            size = fit(s, maxw, size)
        self.n += 1
        p = self.work / f"{self.name}_t{self.n}.txt"
        p.write_text(s.replace("%", "％"), encoding="utf-8")
        yy = str(y)
        a = f"{alpha}"
        if at is not None:
            e = f"clip((t-{at:.2f})/0.45,0,1)"
            yy = f"{y}+{rise}*pow(1-{e},3)"
            a = f"{alpha}*{e}"
        if self.until is not None:
            a += f"*clip(({self.until:.2f}-t)/0.25,0,1)"
        d = (f"drawtext=fontfile='{F(font)}':textfile='{p}':x='{x}':y='{yy}':fontsize={size}:fontcolor={color}"
             f":alpha='{a}'")
        if shadow:
            d += ":shadowx=0:shadowy=4:shadowcolor=black@0.55"
        if not box:         # 明るい写真の上でも読めるように、いつもふちどる
            d += f":borderw={stroke or max(2, round(size * 0.075))}:bordercolor={NAVY}"
        if box:
            d += f":box=1:boxcolor={box}:boxborderw=20"
        self.texts.append(d)

    def chapter(self, num: str, label: str, x: int, y: int, at=0.0, center=False) -> None:
        """「01 ─── 菊花賞」の章見出し"""
        if center:
            self.text(f"{num}　{label}", "(w-text_w)/2", y, 40, ACC, "bold", at)
            self.bar(ACC, 120, 4, (self.w - 120) // 2, y + 62, at + 0.1)
        else:
            self.text(num, x, y, 40, ACC, "bold", at)
            self.bar(ACC, 90, 4, x + 70, y + 24, at + 0.1)
            self.text(label, x + 180, y, 40, WHITE, "bold", at + 0.15)

    def lower_third(self, name: str, src: str, x: int, y: int, at=0.6) -> None:
        """話した人の名前（下三分の一）"""
        self.bar(ACC, 6, 70, x, y, at, grow=False)
        self.text(name, x + 28, y - 4, 44, WHITE, "bold", at)
        self.text(src, x + 28, y + 50, 22, SUB, "bold", at + 0.1, maxw=self.w - x - 80, shadow=False)

    def render(self, out: Path) -> None:
        chains = list(self.chains)
        end = max(self.dur - 0.15, 0)
        tail = ",".join(self.texts + [
            "fade=t=in:st=0:d=0.15", f"fade=t=out:st={end:.2f}:d=0.15", "format=yuv420p"])
        chains.append(f"[{self.cur}]{tail}[out]")
        script = self.work / f"{out.stem}_f.txt"
        script.write_text(";\n".join(chains), encoding="utf-8")
        run(["ffmpeg", "-y", "-loglevel", "error", *self.inputs, "-filter_complex_script", str(script),
             "-map", "[out]", "-t", f"{self.dur:.3f}", "-r", str(FPS), "-c:v", "libx264", "-preset", "veryfast",
             "-crf", "19", "-pix_fmt", "yuv420p", str(out)])
