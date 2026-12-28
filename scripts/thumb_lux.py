#!/usr/bin/env python3
"""凝ったサムネイル（切り抜き人物・金のグラデーション文字・放射光・斜めの写真パネル）を ffmpeg だけで作る部品。

1枚の透明な層（PNG）を部品ごとに作り、最後に重ねる。切り抜きは写真ごとの輪郭（多角形）を libass の図形で描いて使う。
"""
import subprocess
import tempfile
from pathlib import Path


def ff(*a):
    subprocess.run(["ffmpeg", "-y", "-loglevel", "error", *map(str, a)], check=True)


class Lux:
    def __init__(self, w, h, font, body):
        self.w, self.h, self.font, self.body = w, h, font, body
        self.d = Path(tempfile.mkdtemp())
        self.layers, self.n = [], 0

    def _p(self, ext="png"):
        self.n += 1
        return self.d / f"{self.n}.{ext}"

    @staticmethod
    def _bbox(png, pre, mn=60):
        t = subprocess.run(["ffmpeg", "-hide_banner", "-loop", "1", "-i", str(png), "-vf", f"{pre}bbox=min_val={mn}", "-frames:v", "1", "-f", "null", "-"], capture_output=True, text=True).stderr
        if "x1:" not in t:
            raise RuntimeError(f"{png} {t[-900:]}")
        return [int(t.split(k)[1].split()[0]) for k in ("x1:", "y1:", " w:", " h:")]

    def poly(self, pts, w, h, blur=0.0):
        """多角形を白く塗った w×h の白黒画像"""
        a, o = self._p("ass"), self._p()
        path = "m " + " l ".join(f"{int(x)} {int(y)}" for x, y in pts)
        a.write_text(f"[Script Info]\nPlayResX: {w}\nPlayResY: {h}\n[V4+ Styles]\nFormat: Name, Fontname, Fontsize, PrimaryColour, OutlineColour, BackColour, Outline, Shadow, Alignment, MarginL, MarginR, MarginV\n"
                     "Style: D,Arial,20,&H00FFFFFF,&H00FFFFFF,&H00FFFFFF,0,0,7,0,0,0\n[Events]\nFormat: Layer, Start, End, Style, Text\n"
                     f"Dialogue: 0,0:00:00.00,0:00:09.00,D,{{\\an7\\pos(0,0)\\bord0\\shad0\\p1}}{path}\n")
        ff("-f", "lavfi", "-i", f"color=black:s={w}x{h}:d=1", "-vf", f"ass={a}" + (f",gblur={blur}" if blur else "") + ",format=gray,lut=y='clip((val-16)*1.17,0,255)'", "-frames:v", 1, o)
        return o

    def add(self, png, x=0, y=0):
        self.layers.append((png, x, y))

    # ---- 背景
    def rays(self, dark, light, cx=0.5, cy=0.5, n=22, glow=1.0):
        """放射光。dark, light は (r,g,b)"""
        o, w, h = self._p(), self.w, self.h
        r = f"hypot(X-{w * cx},Y-{h * cy})/{max(w, h)}"
        k = f"clip((0.30+0.32*gt(sin(atan2(Y-{h * cy},X-{w * cx})*{n}),0))*({glow}*1.5-1.55*{r})+0.75*exp(-9*{r}*{r}*3),0,1)"
        e = ":".join(f"{c}='{a}+({b}-{a})*{k}'" for c, a, b in zip("rgb", dark, light))
        ff("-f", "lavfi", "-i", f"color=black:s={w}x{h}:d=1", "-vf", f"format=rgb24,geq={e},gblur=1.2", "-frames:v", 1, o)
        self.add(o)

    def photo(self, src, fx=0.5, fy=0.5, zoom=1.0, vf="", alpha=1.0, box=None):
        x, y, w, h = box or (0, 0, self.w, self.h)
        o = self._p()
        zw, zh = int(w * zoom), int(h * zoom)
        ff("-i", src, "-vf", f"scale={zw}:{zh}:force_original_aspect_ratio=increase,crop={w}:{h}:(iw-{w})*{fx}:(ih-{h})*{fy}{',' + vf if vf else ''},format=rgba,colorchannelmixer=aa={alpha}", "-frames:v", 1, o)
        self.add(o, x, y)

    def shade(self, expr, color="black"):
        """expr（0〜1、X Y W H が使える）の濃さで塗る"""
        o = self._p()
        r, g, b = (0, 0, 0) if color == "black" else color
        ff("-f", "lavfi", "-i", f"color=black:s={self.w}x{self.h}:d=1", "-vf", f"format=rgba,geq=r={r}:g={g}:b={b}:a='255*clip({expr},0,1)'", "-frames:v", 1, o)
        self.add(o)

    def panel(self, src, pts, fx=0.5, fy=0.5, zoom=1.0, vf="eq=contrast=1.12:saturation=1.25", edge="0xFFD54A", ew=7):
        """斜めの写真パネル（縁つき）"""
        x0, y0 = min(p[0] for p in pts), min(p[1] for p in pts)
        w, h = int(max(p[0] for p in pts) - x0), int(max(p[1] for p in pts) - y0)
        w, h = w + w % 2, h + h % 2
        m = self.poly([(x - x0, y - y0) for x, y in pts], w, h)
        o, e = self._p(), self._p()
        zw, zh = int(w * zoom), int(h * zoom)
        ff("-i", src, "-i", m, "-filter_complex", f"[0]scale={zw}:{zh}:force_original_aspect_ratio=increase,crop={w}:{h}:(iw-{w})*{fx}:(ih-{h})*{fy},{vf},format=rgb24[a];[1]format=gray[b];[a][b]alphamerge", "-frames:v", 1, o)
        if ew:
            m2 = self.poly(pts, self.w, self.h)
            ff("-f", "lavfi", "-i", f"color={edge}:s={self.w}x{self.h}:d=1", "-i", m2, "-filter_complex",
               f"[1]format=gray,gblur={ew},geq=lum='255*gt(lum(X,Y),12)',gblur=0.8[m];[0]format=rgb24[c];[c][m]alphamerge", "-frames:v", 1, e)
            self.add(e)
        self.add(o, int(x0), int(y0))

    def cut(self, src, pts, scale, x, y, vf="eq=contrast=1.10:saturation=1.2", glow="0xFFC933", line="white", lw=9):
        """人物の切り抜き。pts は元の写真の座標、scale は貼る倍率。白い縁と光をつける"""
        iw, ih = map(int, subprocess.run(["ffprobe", "-v", "error", "-show_entries", "stream=width,height", "-of", "csv=p=0", str(src)], capture_output=True, text=True).stdout.strip().split(","))
        m = self.poly(pts, iw, ih, 1.6)
        W, H = int(iw * scale) // 2 * 2, int(ih * scale) // 2 * 2
        pad = 120
        o = self._p()
        ff("-i", src, "-i", m, "-f", "lavfi", "-i", f"color={glow}:s={W + 2 * pad}x{H + 2 * pad}:d=1", "-f", "lavfi", "-i", f"color={line}:s={W + 2 * pad}x{H + 2 * pad}:d=1", "-filter_complex",
           f"[1]format=gray,scale={W}:{H},split=2[m0][m1];[0]scale={W}:{H},{vf},unsharp=5:5:0.6,format=rgb24[p];[p][m0]alphamerge,pad={W + 2 * pad}:{H + 2 * pad}:{pad}:{pad}:black@0[c];"
           f"[m1]pad={W + 2 * pad}:{H + 2 * pad}:{pad}:{pad}:black,split=2[a][b];[a]gblur=42,geq=lum='clip((lum(X,Y)-20)*1.7,0,235)'[g];[b]gblur={lw * 0.75},geq=lum='clip((lum(X,Y)-24)*14,0,255)'[l];"
           f"[2]format=rgb24[c2];[c2][g]alphamerge[G];[3]format=rgb24[c3];[c3][l]alphamerge[L];[G][L]overlay=format=auto[t];[t][c]overlay=format=auto", "-frames:v", 1, o)
        self.add(o, int(x - pad), int(y - pad))

    # ---- 文字
    GOLD = ((255, 252, 205), (255, 214, 40), (232, 130, 0))
    WHITE = ((255, 255, 255), (255, 255, 255), (205, 214, 228))
    RED = ((255, 120, 90), (240, 30, 25), (160, 0, 10))
    BLUE = ((235, 248, 255), (140, 195, 235), (60, 110, 165))

    def text(self, s, x, y, size, fill=GOLD, anchor="l", edge="0x1A0A00", ew=None, rim=None, rw=None, glow=None, skew=0.0, rot=0.0, maxw=None, font=None):
        """x,y は文字の左上（anchor c なら上辺の中央、r なら右上）。fill は上・中・下の色"""
        font = font or self.font
        t = self._p("txt")
        t.write_text(s, encoding="utf-8")
        ew = ew if ew is not None else max(8, size // 11)
        rw = rw if rw is not None else max(5, size // 26)
        pad = ew + rw + 60
        cw, ch = int(size * 1.15 * len(s) + 2 * pad) // 2 * 2, int(size * 1.35 + 2 * pad) // 2 * 2
        dt = lambda col, b, ox=0: (f"drawtext=expansion=none:fontfile={font}:textfile={t}:fontsize={size}:fontcolor={col}:x={pad}+{ox}:y={pad}+{ox}" + (f":borderw={b}:bordercolor={col}" if b else ""))
        o, tm = self._p(), self._p()
        ff("-f", "lavfi", "-i", f"color=black:s={cw}x{ch}:d=1", "-vf", "format=gray," + dt("white", 0) + ",lut=y='clip((val-16)*1.17,0,255)'", "-frames:v", 1, tm)
        _, ty, _, th = self._bbox(tm, "")
        f3 = []
        for c in range(3):
            a, m, b = (v[c] for v in fill)
            u = f"clip((Y-{ty})/{th},0,1)"
            f3.append(f"{'rgb'[c]}='if(lt({u},0.5),{a}+({m}-{a})*{u}*2,{m}+({b}-{m})*({u}-0.5)*2)'")
        base = f"color=black@0:s={cw}x{ch}:d=1,format=rgba"
        fc = [f"[0]format=rgba,{dt('black@0.75', ew + (rw if rim else 0), int(size * 0.045))},gblur=7[sh]",
              f"[1]format=rgba" + (f",{dt(rim, ew + rw)}" if rim else "") + f",{dt(edge, ew)}[ed]",
              f"[2]format=rgb24,geq={':'.join(f3)}[gr];[3]format=gray[tm];[gr][tm]alphamerge[fi]"]
        last = "[sh]"
        if glow:
            fc.append(f"[4]format=rgba,{dt(glow, ew + 14)},gblur=26[gl];[gl][sh]overlay=format=auto[s1]")
            last = "[s1]"
        fc.append(f"{last}[ed]overlay=format=auto[k];[k][fi]overlay=format=auto" + (f",shear=shx={-skew}:fillcolor=black@0" if skew else "") + (f",rotate={rot}*PI/180:c=black@0:ow=rotw({rot}*PI/180):oh=roth({rot}*PI/180)" if rot else "") + "[o]")
        ff("-f", "lavfi", "-i", base, "-f", "lavfi", "-i", base, "-f", "lavfi", "-i", f"color=black:s={cw}x{ch}:d=1", "-i", tm, "-f", "lavfi", "-i", base,
           "-filter_complex", ";".join(fc), "-map", "[o]", "-frames:v", 1, o)
        # 実際の文字の範囲に切り詰めて、位置を正確に合わせる
        x1, y1, bw, bh = self._bbox(o, "alphaextract,", 200)
        g = 50
        q = self._p()
        k = min(1.0, maxw / bw) if maxw else 1.0
        ff("-i", o, "-vf", f"pad=iw+{2 * g}:ih+{2 * g}:{g}:{g}:black@0,crop={bw + 2 * g}:{bh + 2 * g}:{x1}:{y1}" + (f",scale=iw*{k:.4f}:-1:flags=lanczos" if k < 1 else ""), "-frames:v", 1, q)
        bw, bh, g = bw * k, bh * k, g * k
        X = x - (bw / 2 if anchor == "c" else bw if anchor == "r" else 0)
        self.add(q, int(X - g), int(y - g))
        return int(bw), int(bh)

    def plate(self, pts, color, edge=None, ew=5):
        """斜めの帯など、色の図形"""
        for c, grow in (((edge, ew),) if edge else ()) + ((color, 0),):
            m, o = self.poly(pts, self.w, self.h), self._p()
            g = f",gblur={grow},geq=lum='255*gt(lum(X,Y),12)',gblur=0.8" if grow else ",gblur=0.7"
            ff("-f", "lavfi", "-i", f"color={c}:s={self.w}x{self.h}:d=1", "-i", m, "-filter_complex", f"[1]format=gray{g}[m];[0]format=rgb24[c];[c][m]alphamerge", "-frames:v", 1, o)
            self.add(o)

    def save(self, out):
        a, fc, last = ["-f", "lavfi", "-i", f"color=black:s={self.w}x{self.h}:d=1"], ["[0]format=rgb24[b0]"], "b0"
        for i, (p, x, y) in enumerate(self.layers, 1):
            a += ["-i", p]
            fc.append(f"[{last}][{i}]overlay={x}:{y}:format=rgb[b{i}]")
            last = f"b{i}"
        ff(*a, "-filter_complex", ";".join(fc) + f";[{last}]vignette=PI/11,format=yuvj420p[o]", "-map", "[o]", "-frames:v", 1, "-q:v", 2, out)
