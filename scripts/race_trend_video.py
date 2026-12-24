#!/usr/bin/env python3
"""「過去10年の勝ち馬が全員満たした条件」の動画（横 1920×1080 と ショート 1080×1920）を作る。

入力: sim/<prefix>_trend.json（race_trend.py が実データから数えたもの。ここに無い数字は使わない）
      data/race_trend/<名前>.json の photos（任意）: {"馬名": {"file": Commonsのファイル名, "x": 0〜1, "y": 0〜1}}
出力: sim/<prefix>_trend.mp4, sim/<prefix>_trend_short.mp4, sim/<prefix>_trend_thumb.jpg,
      sim/<prefix>_trend_short_thumb.jpg, sim/<prefix>_trend_meta.json（タイトル・概要欄）, 確認用フレーム

タイトルで「何頭？」と伏せたら、その答え（残った馬の名前）は必ず動画の中で発表する（ユーザーの指示）。
最後の発表場面が無い・残った馬が0頭のときは動画を作らずに止める。

使い方: python scripts/race_trend_video.py data/race_trend/arima2026.json [--no-voice]（--no-voice は映像の確認用）
Pillow / numpy / drawbox は使わない。描画は ffmpeg（色の板は lavfi の color を overlay）。
"""

import json
import subprocess
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).parent))
from sire_ranking_video import Text, duration, fit, run  # noqa: E402
from sim_dream_race import find_font  # noqa: E402

FPS = 30
SIM = Path("sim")
PAPER, INK, SUB, LINE = "0xF3EFE6", "0x1C1C1C", "0x6B6B6B", "0xD9D2C3"
GREEN, RED, WHITE = "0x1F6B4A", "0xB8322A", "0xFFFFFF"
READ = {"GIII": "ジースリー", "GII": "ジーツー", "GI": "ジーワン",      # 長いものを先に（逆だと GII が「ジーワンI」になる）
         "〜": "から", "・秋": "あき", "・春": "はる"}


class Scene:
    """色の板（overlay）と文字（drawtext）を重ねて1場面を描く"""

    def __init__(self, w: int, h: int, dur: float, T: Text, work: Path):
        self.w, self.h, self.dur, self.T, self.work = w, h, dur, T, work
        self.inputs = ["-f", "lavfi", "-i", f"color=c={PAPER}:s={w}x{h}:d={dur:.2f}:r={FPS}"]
        self.chains, self.cur, self.k, self.texts = [], "0:v", 1, []

    def rect(self, color: str, w: int, h: int, x, y, at: float | None = None, grow: bool = False) -> None:
        """色の板。at 秒から出す。grow なら左から伸びる"""
        w, h = max(int(w), 2), max(int(h), 2)
        self.inputs += ["-f", "lavfi", "-i", f"color=c={color}:s={w}x{h}:d={self.dur:.2f}:r={FPS}"]
        if grow and at is not None:
            xx = f"'{x}-{w}+{w}*clip((t-{at:.2f})/0.7,0,1)'"
        else:
            xx = str(x)
        en = f":enable='gte(t,{at:.2f})'" if at is not None and not grow else ""
        self.chains.append(f"[{self.cur}][{self.k}:v]overlay=x={xx}:y={y}{en}[r{self.k}]")
        self.cur, self.k = f"r{self.k}", self.k + 1

    def photo(self, path: Path, w: int, h: int, x: int, y: int, fx: float = 0.5, fy: float = 0.5) -> None:
        self.inputs += ["-loop", "1", "-framerate", str(FPS), "-i", str(path)]
        self.chains.append(f"[{self.k}:v]scale={w}:{h}:force_original_aspect_ratio=increase,"
                           f"crop={w}:{h}:x='(iw-{w})*{fx}':y='(ih-{h})*{fy}',setsar=1,format=yuv420p[p{self.k}];"
                           f"[{self.cur}][p{self.k}]overlay={x}:{y}:shortest=1[r{self.k}]")
        self.cur, self.k = f"r{self.k}", self.k + 1

    def text(self, s: str, x, y, size: int, color: str = INK, at: float | None = None, box: str | None = None,
             maxw: int | None = None) -> None:
        if maxw:
            size = fit(s, maxw, size)
        self.texts.append(self.T(s.replace("%", "％"), x, y, size, color, fade_at=at, box=box))

    def render(self, out: Path) -> None:
        last = self.cur
        chains = list(self.chains)
        tail = (",".join(self.texts) + "," if self.texts else "") + "fade=t=in:st=0:d=0.3,format=yuv420p"
        chains.append(f"[{last}]{tail}[out]")
        script = self.work / (out.stem + "_f.txt")
        script.write_text(";\n".join(chains), encoding="utf-8")
        run(["ffmpeg", "-y", "-loglevel", "error", *self.inputs, "-filter_complex_script", str(script),
             "-map", "[out]", "-t", f"{self.dur:.3f}", "-r", str(FPS), "-c:v", "libx264", "-preset", "veryfast",
             "-crf", "20", "-pix_fmt", "yuv420p", str(out)])


# ---------------------------------------------------------------- 台本（数字はすべて trend.json から）
def names_say(names: list[str], limit: int = 4) -> str:
    if len(names) <= limit:
        return "、".join(names)
    return "、".join(names[:2]) + f"など{len(names)}頭"


def cond_lines(d: dict, i: int, c: dict, short: bool) -> str:
    head = f"条件{i}、{c['narration']}。" if not short else f"条件{i}、{c['label'].split('（')[0]}。"
    if c["win_ok"] == c["win_n"]:
        stat = f"過去{d['n_years']}年の勝ち馬は、{c['win_n']}頭すべてが当てはまります。" if not short else \
            f"勝ち馬{c['win_n']}頭すべてが該当。"
    else:
        stat = f"過去{d['n_years']}年の勝ち馬{c['win_n']}頭のうち、{c['win_ok']}頭が当てはまります。" if not short else \
            f"勝ち馬{c['win_n']}頭中{c['win_ok']}頭が該当。"
    if not short:
        stat += f"当てはまらなかった{c['uns_n']}頭からは、" + (
            "勝ち馬が1頭も出ていません。" if c["uns_win"] == 0 else f"勝ち馬が{c['uns_win']}頭です。")
    if c["pending"]:
        now = "今年の枠順は未発表です。" if short else \
            "今年の枠は、まだ決まっていません。枠順の発表で、ここを確かめてください。"
    elif c["out_now"]:
        left = len(c["alive_now"])
        on = c["out_now"]
        now = (f"今年は{'、'.join(on) if len(on) <= 3 else f'{len(on)}頭'}が脱落、残り{left}頭。" if short else
               f"今年の登録馬では、{names_say(c['out_now'])}が外れます。残りは{left}頭です。")
    else:
        now = "今年は全頭クリア。" if short else "今年の登録馬は、ここで外れる馬はいません。"
    return head + stat + now


def say(text: str) -> str:
    for k, v in READ.items():
        text = text.replace(k, v)
    return text


# ---------------------------------------------------------------- 横動画の場面
def L_title(d, dur, out, T, work):
    s = Scene(1920, 1080, dur, T, work)
    s.rect(GREEN, 1920, 14, 0, 0)
    s.rect(GREEN, 1920, 14, 0, 1066)
    s.text(f"{d['race_name']}{d['year']}", "(w-text_w)/2", 170, 120, GREEN)
    s.text(f"過去{d['n_years']}年の勝ち馬が", "(w-text_w)/2", 360, 104, INK, at=0.3)
    s.text(f"全員満たした{len(d['conditions'])}つの条件", "(w-text_w)/2", 500, 120, INK, at=0.6)
    s.rect(RED, 1100, 8, 410, 660, at=0.9, grow=True)
    s.text(f"今年の登録{d['n_current']}頭で残るのは…？", "(w-text_w)/2", 720, 80, RED, at=1.2)
    s.text("データ：netkeiba（過去5走・レース結果）をもとに集計", "(w-text_w)/2", 980, 30, SUB)
    s.render(out)


def L_past(d, dur, out, T, work):
    s = Scene(1920, 1080, dur, T, work)
    s.text(f"過去{d['n_years']}年の{d['race_name']} 勝ち馬", 100, 60, 64, GREEN)
    x0, y0, rh = 160, 190, 80
    for j, p in enumerate(d["past"]):
        y = y0 + j * rh
        if j % 2 == 0:
            s.rect("0xE8E2D5", 1600, rh, x0 - 40, y - 14)
        at = 0.3 + 0.15 * j
        s.text(f"{p['year']}年", x0, y, 44, SUB, at=at)
        s.text(p["horse"], x0 + 230, y, 48, INK, at=at, maxw=620)
        s.text(f"{p['sex']}{p['age']}", x0 + 900, y, 44, SUB, at=at)
        s.text(f"前走 {p['prev']} {p['prev_pos']}着", x0 + 1060, y, 44, INK, at=at, maxw=520)
    s.render(out)


def L_cond(d, i, c, dur, out, T, work):
    s = Scene(1920, 1080, dur, T, work)
    n = len(d["conditions"])
    s.text(f" 条件 {i} / {n} ", 100, 60, 46, WHITE, box=GREEN)
    s.text(c["label"], 100, 150, 96, INK, maxw=1700)
    # 左: 過去の数字
    s.text(f"過去{d['n_years']}年の勝ち馬", 110, 330, 44, SUB, at=0.3)
    s.text(f"{c['win_ok']} / {c['win_n']}頭", 110, 390, 150, GREEN, at=0.5)
    s.text(f"当てはまらなかった{c['uns_n']}頭の勝利数", 110, 620, 40, SUB, at=1.0)
    s.text(f"{c['uns_win']}勝", 110, 680, 140, RED, at=1.2)
    # 右: 今年の脱落
    px, py, pw, ph = 1000, 320, 820, 640
    s.rect(WHITE, pw, ph, px, py)
    s.rect(LINE, pw, 4, px, py + 100)
    if c["pending"]:
        s.text("今年の枠順は未発表", px + 40, py + 30, 46, INK)
        s.text("枠順の発表後に", px + 40, py + 200, 56, INK, at=1.6)
        s.text("ここを確かめてください", px + 40, py + 290, 56, INK, at=1.8)
        s.text(f"現在 残り{len(c['alive_now'])}頭", px + 40, py + ph - 120, 72, GREEN, at=2.2)
    else:
        s.text("今年の登録馬で外れる馬", px + 40, py + 30, 46, INK)
        out_n = c["out_now"]
        if not out_n:
            s.text("なし（全頭クリア）", px + 40, py + 160, 60, GREEN, at=1.6)
        cols = 2 if len(out_n) > 5 else 1
        for j, nm in enumerate(out_n[:12]):
            col, row = (j % cols, j // cols) if cols == 2 else (0, j)
            s.text(f"× {nm}", px + 40 + col * 390, py + 140 + row * 72, 44, RED, at=1.6 + 0.12 * j,
                   maxw=360 if cols == 2 else 740)
        s.text(f"残り {len(c['alive_now'])}頭", px + 40, py + ph - 120, 80, GREEN, at=2.0 + 0.12 * len(out_n))
    s.text(f"※{d['race_name']} {d['past'][0]['year']}〜{d['past'][-1]['year']}年の出走{d['n_runners']}頭で集計",
           100, 1010, 28, SUB)
    s.render(out)


def L_funnel(d, dur, out, T, work):
    s = Scene(1920, 1080, dur, T, work)
    s.text(f"{len(d['conditions'])}つの条件で 過去{d['n_years']}年の出走馬をしぼると", 100, 60, 60, INK, maxw=1720)
    steps = [("全出走馬", d["n_runners"])] + [(c["label"].split("（")[0], c["past_after"]) for c in d["conditions"]]
    x0, y0, rh, maxw = 560, 200, 105, 1150
    for j, (lab, v) in enumerate(steps):
        y = y0 + j * rh
        at = 0.4 + 0.45 * j
        w = max(int(maxw * v / d["n_runners"]), 10)
        s.rect(GREEN if j == len(steps) - 1 else "0x9DB8A8", w, 70, x0, y, at=at, grow=True)
        s.text(lab, 100, y + 12, 40, INK, at=at, maxw=430)
        s.text(f"{v}頭", x0 + w + 24, y + 10, 46, INK, at=at + 0.7)
    s.text(f"残った{d['past_alive']}頭から 勝ち馬{d['past_alive_win']}頭・3着以内{d['past_alive_top3']}頭",
           100, 960, 54, RED, at=0.4 + 0.45 * len(steps) + 0.5, maxw=1720)
    s.render(out)


def L_reveal(d, j, h, dur, out, T, work, photo=None):
    s = Scene(1920, 1080, dur, T, work)
    n = len(d["survivors"])
    if photo:
        s.photo(photo[0], 900, 700, 960, 190, photo[1].get("x", 0.5), photo[1].get("y", 0.5))
    s.text(f" 条件をすべて満たした馬 {j}/{n} ", 100, 70, 44, WHITE, box=GREEN)
    s.text(h["horse"], 100, 200, 120, INK, maxw=820 if photo else 1700)
    lines = [f"{h['sex']}{h['age']}歳" + (f"　{h['waku']}枠{h['umaban']}番" if h.get("waku") else ""),
             f"前走 {h['prev']} {h['prev_pos']}着",
             ("直近の重賞勝ち " + "、".join(w.split(' ', 1)[1] for w in h["graded_wins"][:3])) if h["graded_wins"]
             else f"戦績 {h.get('runs', 0)}戦{h.get('wins', 0)}勝"]
    for k, ln in enumerate(lines):
        s.text(ln, 110, 420 + k * 100, 54, INK, at=0.5 + 0.3 * k, maxw=800 if photo else 1700)
    s.rect(GREEN, 700, 8, 110, 760, at=1.4, grow=True)
    if photo:
        c = photo[2]
        s.text(f"Photo: {c['author'][:50]} / {c['license']}（Wikimedia Commons）", 960, 905, 22, SUB)
    s.render(out)


def L_summary(d, dur, out, T, work):
    s = Scene(1920, 1080, dur, T, work)
    n = len(d["survivors"])
    s.text(f"{d['race_name']}{d['year']}  条件をすべて満たしたのは{n}頭", 100, 70, 64, INK, maxw=1720)
    cols = 2 if n > 5 else 1
    rows = -(-n // cols)
    rh = 120 if cols == 1 else 118
    for j, h in enumerate(d["survivors"]):
        col, row = (j // rows, j % rows)
        y = 200 + row * rh
        s.text(f" {h['horse']} ", 120 + col * 860, y, 70 if cols == 1 else 62, WHITE, at=0.3 + 0.25 * j, box=GREEN,
               maxw=1680 if cols == 1 else 800)
    pend = [c for c in d["conditions"] if c["pending"]]
    y = 220 + rows * rh
    if pend:
        s.text(f"※「{pend[0]['label']}」は枠順の発表後に確定", 120, y, 44, RED, maxw=1680)
        y += 80
    s.text("過去の傾向をまとめたもので、結果を約束するものではありません", 120, y, 38, SUB, maxw=1680)
    s.render(out)


# ---------------------------------------------------------------- ショートの場面（1080×1920）
def S_title(d, dur, out, T, work):
    s = Scene(1080, 1920, dur, T, work)
    s.rect(GREEN, 1080, 16, 0, 0)
    s.text(f"{d['race_name']}{d['year']}", "(w-text_w)/2", 420, 110, GREEN, maxw=980)
    s.text(f"過去{d['n_years']}年の勝ち馬が", "(w-text_w)/2", 640, 84, INK, at=0.2)
    s.text("全員満たした", "(w-text_w)/2", 760, 96, INK, at=0.4)
    s.text(f"{len(d['conditions'])}つの条件", "(w-text_w)/2", 880, 130, INK, at=0.6)
    s.rect(RED, 860, 8, 110, 1070, at=0.8, grow=True)
    s.text("今年残るのは…？", "(w-text_w)/2", 1120, 96, RED, at=1.0)
    s.render(out)


def S_cond(d, i, c, dur, out, T, work):
    s = Scene(1080, 1920, dur, T, work)
    n = len(d["conditions"])
    s.text(f" 条件 {i} / {n} ", 80, 260, 50, WHITE, box=GREEN)
    s.text(c["label"].split("（")[0], 80, 370, 96, INK, maxw=920)
    s.text("過去の勝ち馬", 90, 560, 44, SUB, at=0.2)
    s.text(f"{c['win_ok']} / {c['win_n']}頭", 90, 620, 130, GREEN, at=0.3)
    s.rect(WHITE, 920, 760, 80, 860)
    if c["pending"]:
        s.text("今年の枠順は未発表", 120, 900, 52, INK)
        s.text(f"現在 残り{len(c['alive_now'])}頭", 120, 1480, 76, GREEN, at=0.8)
    else:
        out_n = c["out_now"]
        s.text("今年外れる馬", 120, 900, 50, INK)
        if not out_n:
            s.text("なし（全頭クリア）", 120, 1010, 62, GREEN, at=0.6)
        cols = 2 if len(out_n) > 5 else 1
        for j, nm in enumerate(out_n[:12]):
            col, row = (j % cols, j // cols) if cols == 2 else (0, j)
            s.text(f"×{nm}", 120 + col * 440, 1000 + row * 70, 44, RED, at=0.6 + 0.08 * j,
                   maxw=420 if cols == 2 else 840)
        s.text(f"残り {len(c['alive_now'])}頭", 120, 1500, 86, GREEN, at=1.0 + 0.08 * len(out_n))
    s.render(out)


def S_reveal(d, dur, out, T, work):
    s = Scene(1080, 1920, dur, T, work)
    n = len(d["survivors"])
    s.text("全部満たしたのは", "(w-text_w)/2", 300, 80, INK)
    s.text(f"{n}頭", "(w-text_w)/2", 410, 150, RED, at=0.3)
    if n <= 5:
        for j, h in enumerate(d["survivors"]):
            y = 680 + j * 190
            s.text(f" {h['horse']} ", 100, y, 84, WHITE, at=0.9 + 0.7 * j, box=GREEN, maxw=860)
            s.text(f"前走 {h['prev']} {h['prev_pos']}着", 110, y + 112, 40, INK, at=1.1 + 0.7 * j, maxw=860)
        bottom = 680 + n * 190
    else:
        rows = -(-n // 2)
        for j, h in enumerate(d["survivors"]):
            col, row = j // rows, j % rows
            s.text(f" {h['horse']} ", 60 + col * 490, 680 + row * 150, 56, WHITE, at=0.7 + 0.45 * j, box=GREEN, maxw=450)
        bottom = 680 + rows * 150
    pend = [c for c in d["conditions"] if c["pending"]]
    if pend:
        s.text("※枠の条件は枠順発表後に確定", 100, bottom + 20, 42, RED, maxw=880)
    s.render(out)


# ---------------------------------------------------------------- 組み立て
def speaker(work: Path, no_voice: bool, rate: str = "+6%"):
    """読み上げ（ニュースと同じ男性の声）。ショートは少し速く読む"""
    if no_voice:
        def fake(text, key):
            return None, len(text) * (0.10 if rate != "+6%" else 0.12) + 0.5
        return fake
    import asyncio
    import time
    import edge_tts
    vdir = work / "voice"
    vdir.mkdir(parents=True, exist_ok=True)

    from reading_utils import apply_readings  # 人名の読み辞書（武豊→たけゆたか など）。ニュースと同じもの

    def speak(text, key):
        out = vdir / f"{key}.mp3"
        text = apply_readings(text)
        for attempt in range(4):
            try:
                asyncio.run(edge_tts.Communicate(text, "ja-JP-KeitaNeural", rate=rate).save(str(out)))
                return out, duration(out)
            except Exception as e:  # noqa: BLE001
                print(f"  読み上げ再試行（{key}）: {e}")
                time.sleep(5 * (attempt + 1))
        raise SystemExit(f"読み上げに失敗: {key}")
    return speak


def build(d, plan_fn, size, name, work, T, speak, photos):
    plan = plan_fn(d)
    lead, tail = (0.3, 0.4) if name == "short" else (0.5, 0.8)
    segs, timed = [], []
    for k, (kind, arg, text, minimum) in enumerate(plan):
        v, vd = speak(say(text), f"{name}_{k:02d}")
        dur = max(vd + lead + tail, minimum)
        timed.append((kind, arg, v, dur))
        print(f"  {name} 場面{k:02d} {kind:<8}{dur:5.1f}秒  {text[:50]}")
    for k, (kind, arg, _v, dur) in enumerate(timed):
        out = work / f"{name}_{k:02d}.mp4"
        draw = arg[0]
        draw(*arg[1:], dur, out, T, work) if not (draw is L_reveal) else \
            draw(*arg[1:], dur, out, T, work, photos.get(arg[3]["horse"]))
        segs.append(out)
    lst = work / f"{name}_concat.txt"
    lst.write_text("".join(f"file '{p.resolve()}'\n" for p in segs), encoding="utf-8")
    silent = work / f"{name}_silent.mp4"
    run(["ffmpeg", "-y", "-loglevel", "error", "-f", "concat", "-safe", "0", "-i", str(lst), "-c", "copy", str(silent)])
    starts, t = [], 0.0
    for *_x, dur in timed:
        starts.append(t)
        t += dur
    total = t
    final = SIM / f"{d['prefix']}_{name}.mp4"
    voices = [(k, v) for k, (_a, _b, v, _d) in enumerate(timed) if v]
    import sim_bgm as sb
    i_rev = next(k for k, x in enumerate(timed) if x[0] == "reveal")
    bgm = sb.make_bgm([("calm", starts[i_rev]), ("fanfare", 3.5), ("result", total - starts[i_rev] - 3.5)],
                      work / f"{name}_bgm.m4a")
    inputs = ["-i", str(silent), "-i", str(bgm)]
    chains, labels = [], []
    for j, (k, v) in enumerate(voices):
        inputs += ["-i", str(v)]
        ms = int((starts[k] + lead) * 1000)
        chains.append(f"[{j + 2}:a]adelay={ms}|{ms},apad=whole_dur={total:.2f}[n{j}]")
        labels.append(f"[n{j}]")
    if labels:
        chains.append("".join(labels) + f"amix=inputs={len(labels)}:normalize=0[nar]")
        chains.append("[1:a]volume=0.22[bgm]")
        chains.append("[nar][bgm]amix=inputs=2:normalize=0,loudnorm=I=-15:TP=-1.5:LRA=11[aout]")
    else:
        chains.append("[1:a]volume=0.3[aout]")
    script = work / f"{name}_mix.txt"
    script.write_text(";".join(chains), encoding="utf-8")
    run(["ffmpeg", "-y", "-loglevel", "error", *inputs, "-filter_complex_script", str(script), "-map", "0:v",
         "-map", "[aout]", "-c:v", "copy", "-c:a", "aac", "-b:a", "192k", "-t", f"{total:.2f}", str(final)])
    print(f"保存: {final}（{total:.1f}秒）")
    for k, (kind, _arg, _v, dur) in enumerate(timed):
        run(["ffmpeg", "-y", "-loglevel", "error", "-ss", f"{starts[k] + min(dur - 0.3, 3.5):.2f}", "-i", str(final),
             "-vframes", "1", "-q:v", "3", str(SIM / f"{d['prefix']}_{name}_frame_{k:02d}_{kind}.jpg")])
    return final, timed


def plan_long(d):
    n, nc = len(d["survivors"]), len(d["conditions"])
    p = [("title", (L_title, d),
          f"{d['race_name']}。過去{d['n_years']}年の勝ち馬{d['n_years']}頭が、全員そろって満たしていた条件が、{nc}つあります。"
          f"今年の登録馬{d['n_current']}頭に当てはめると、残るのは何頭なのか。最後に、馬の名前まで発表します。", 6.0),
         ("past", (L_past, d),
          f"まずは過去{d['n_years']}年の勝ち馬です。{d['past'][0]['year']}年の{d['past'][0]['horse']}から、"
          f"{d['past'][-1]['year']}年の{d['past'][-1]['horse']}まで。この{d['n_years']}頭と、"
          f"負けた{d['n_runners'] - d['n_years']}頭を、同じものさしで比べました。", 8.0)]
    for i, c in enumerate(d["conditions"], 1):
        p.append(("cond", (L_cond, d, i, c), cond_lines(d, i, c, False), 8.0))
    p.append(("funnel", (L_funnel, d),
              f"{nc}つの条件をすべて満たした馬は、過去{d['n_years']}年で{d['past_alive']}頭だけ。"
              f"その{d['past_alive']}頭から、勝ち馬が{d['past_alive_win']}頭、3着以内の馬が{d['past_alive_top3']}頭出ています。"
              f"では、今年の登録馬で、すべての条件を満たしたのは。", 0.4 + 0.45 * (nc + 1) + 3.5))
    for j, h in enumerate(d["survivors"], 1):
        gw = "と".join(w.split(" ", 1)[1] for w in h["graded_wins"][:2])
        p.append(("reveal", (L_reveal, d, j, h),
                  f"{'1頭目' if j == 1 else f'{j}頭目'}は、{h['horse']}。{h['age']}歳の{'牝馬' if h['sex'] == '牝' else '牡馬' if h['sex'] == '牡' else 'セン馬'}で、"
                  f"前走は{h['prev']}{h['prev_pos']}着。"
                  + (f"直近では{gw}を勝っています。" if gw else f"ここまで{h.get('runs', 0)}戦{h.get('wins', 0)}勝です。"),
                  6.0 if n > 5 else 7.0))
    pend = [c for c in d["conditions"] if c["pending"]]
    names = "、".join(h["horse"] for h in d["survivors"])
    p.append(("summary", (L_summary, d),
              f"条件をすべて満たしたのは、{names}の{n}頭でした。"
              + (f"ただし、{pend[0]['narration']}は、枠順が決まってから確かめる必要があります。" if pend else "")
              + "あくまで過去の傾向ですが、予想の参考にしてみてください。", 8.0))
    return p


def plan_short(d):
    n, nc = len(d["survivors"]), len(d["conditions"])
    p = [("title", (S_title, d),
          f"{d['race_name']}、過去{d['n_years']}年の勝ち馬が全員満たした{nc}つの条件。今年残るのは何頭？", 3.5)]
    for i, c in enumerate(d["conditions"], 1):
        p.append(("cond", (S_cond, d, i, c), cond_lines(d, i, c, True), 4.5))
    names = "、".join(h["horse"] for h in d["survivors"])
    pend = [c for c in d["conditions"] if c["pending"]]
    p.append(("reveal", (S_reveal, d),
              f"全部満たしたのは、{names}の{n}頭。" + ("枠の条件は枠順発表後に確定します。" if pend else ""),
              (1.0 + 0.7 * n if n <= 5 else 0.7 + 0.45 * n) + 2.0))
    return p


def thumb(d, size, photos, out, T, work, hero_name=None, align_right=False):
    """写真を全面に敷き、太い縁取りの文字を重ねる（左右に分けた整いすぎの配置は AI っぽく見えるので使わない）"""
    w, h = size
    s = Scene(w, h, 1.0, T, work)
    hero = photos.get(hero_name) or next((photos[x["horse"]] for x in d["survivors"] if x["horse"] in photos), None)
    n = len(d["survivors"])
    YEL = "0xFFE400"

    def big(txt, x, y, size, color=WHITE, stroke=12, maxw=None):
        if maxw:
            size = fit(txt, maxw, size)
        s.texts.append(T(txt, x, y, size, color) + f":borderw={stroke}:bordercolor=black"
                       f":shadowx={stroke // 2}:shadowy={stroke // 2}:shadowcolor=black@0.6")

    if hero:
        hx = hero[1].get("thumb_x", hero[1].get("x", 0.5))
        s.photo(hero[0], w, h, 0, 0, hx, hero[1].get("thumb_y", hero[1].get("y", 0.5)))
    few = n <= 5
    lead, punch = ("当てはまるのは", f"たった{n}頭") if few else (f"登録{d['n_current']}頭のうち", f"{d['n_current'] - n}頭が消える")
    if w > h:
        X = "w-text_w-60" if align_right else 60
        rn = f" {d['race_name']}{d['year']} "
        s.texts.append(T(rn, "w-text_w-40" if align_right else 40, 36, fit(rn, 1300, 84), WHITE, box="0xD7261E"))
        big(f"過去{d['n_years']}年の勝ち馬が", X, 210, 110, maxw=1100)
        big("全員満たす条件", X, 350, 150, maxw=1100)
        big(lead, X, 620, 90, maxw=900)
        big(punch, X, 730, 260, YEL, stroke=16, maxw=1150 if few else 1200)
    else:
        rn = f" {d['race_name']}{d['year']} "
        s.texts.append(T(rn, "(w-text_w)/2", 250, fit(rn, 980, 92), WHITE, box="0xD7261E"))
        big(f"過去{d['n_years']}年の勝ち馬が", "(w-text_w)/2", 430, 96, maxw=1000)
        big("全員満たす条件", "(w-text_w)/2", 560, 124, maxw=1000)
        big("残るのは" if few else lead, "(w-text_w)/2", 1330, 100, maxw=1000)
        big(punch, "(w-text_w)/2", 1450, 230 if few else 170, YEL, stroke=16, maxw=1000)
    vid = work / f"thumb_{w}.mp4"
    s.render(vid)
    run(["ffmpeg", "-y", "-loglevel", "error", "-ss", "0.5", "-i", str(vid), "-vframes", "1", "-q:v", "2", str(out)])
    print(f"保存: {out}")


def fetch_photos(cfg, work):
    got = {}
    for horse, ph in cfg.get("photos", {}).items():
        import sim_thumbnail as st
        t = ph["file"] if ph["file"].startswith("File:") else "File:" + ph["file"]
        info = st.file_infos([t])
        if not info:
            print(f"[警告] 写真が使えない（ライセンス外か削除）: {t}")
            continue
        p = work / f"photo_{len(got)}.jpg"
        if st.download(info[0]["url"], p):
            got[horse] = (p, ph, info[0])
    return got


def meta(d, photos, note=""):
    n = len(d["survivors"])
    pend = [c for c in d["conditions"] if c["pending"]]
    conds = "\n".join(f"条件{i}：{c['label']}（勝ち馬 {c['win_ok']}/{c['win_n']}頭）" for i, c in enumerate(d["conditions"], 1))
    desc = (f"{d['race_name']}の過去{d['n_years']}年（{d['past'][0]['year']}〜{d['past'][-1]['year']}年）の出走{d['n_runners']}頭を集計し、"
            f"勝ち馬が全員満たしていた条件を、今年の登録馬{d['n_current']}頭に当てはめました。\n\n{conds}\n\n"
            + ("※枠の条件は枠順の発表後に確定します。\n" if pend else "")
            + (f"※{note}\n" if note else "")
            + "※過去の傾向をまとめたもので、結果を約束するものではありません。\n"
            "データ：netkeiba（出馬表の過去5走・レース結果）をもとに集計\n")
    cr = [f"{h}: \"{c[2]['title'].removeprefix('File:')}\" by {c[2]['author']}, {c[2]['license']} {c[2]['license_url']}"
          for h, c in photos.items()]
    if cr:
        desc += "\n写真出典（Wikimedia Commons）※切り抜き・文字入れなどの加工をしています\n" + "\n".join(cr) + "\n"
    desc += f"\n#{d['race_name']} #競馬 #競馬予想 #データ分析"
    return {
        "title": f"{d['race_name']}{d['year']} 過去{d['n_years']}年の勝ち馬が全員満たした{len(d['conditions'])}つの条件…"
                 + (f"今年当てはまるのはたった{n}頭" if n <= 5 else f"登録{d['n_current']}頭のうち{d['n_current'] - n}頭が消える"),
        "short_title": f"{d['race_name']}{d['year']} 勝ち馬が全員満たす条件…今年残るのは何頭？ #shorts",
        "description": desc,
        "answer_in_video": [h["horse"] for h in d["survivors"]],
    }


def main() -> None:
    cfg = json.loads(Path(sys.argv[1]).read_text(encoding="utf-8"))
    no_voice = "--no-voice" in sys.argv
    d = json.loads((SIM / f"{cfg['prefix']}_trend.json").read_text(encoding="utf-8"))
    if not d["survivors"]:
        raise SystemExit("条件をすべて満たす馬が0頭（タイトルの答えを出せないので作らない）")
    pre = d["prefix"]
    d["prefix"] = f"{pre}_trend"
    work = SIM / f"work_{pre}_trend"
    work.mkdir(parents=True, exist_ok=True)
    T = Text(work, find_font())
    photos = {} if no_voice else fetch_photos(cfg, work)
    _f, tl = build(d, plan_long, (1920, 1080), "long", work, T, speaker(work, no_voice), photos)
    _f, ts = build(d, plan_short, (1080, 1920), "short", work, T, speaker(work, no_voice, "+22%"), photos)
    # タイトルの答え（残った馬）が発表場面と読み上げに入っているかを確かめる
    for timed, plan in ((tl, plan_long(d)), (ts, plan_short(d))):
        said = "".join(x[2] for x in plan if x[0] in ("reveal", "summary"))
        miss = [h["horse"] for h in d["survivors"] if h["horse"] not in said]
        if miss:
            raise SystemExit(f"答えの馬が動画で発表されていない: {miss}")
    thumb(d, (1920, 1080), photos, SIM / f"{d['prefix']}_thumb.jpg", T, work, cfg.get("thumb_hero_wide", cfg.get("thumb_hero")),
          cfg.get("thumb_text_right", False))
    thumb(d, (1080, 1920), photos, SIM / f"{d['prefix']}_short_thumb.jpg", T, work, cfg.get("thumb_hero"))
    m = meta(d, photos, cfg.get("note", ""))
    for t in (m["title"], m["short_title"], m["description"]):
        if "人気" in t:
            raise SystemExit("タイトル・概要欄に使わない言葉が入っている")
    (SIM / f"{d['prefix']}_meta.json").write_text(json.dumps(m, ensure_ascii=False, indent=1), encoding="utf-8")
    print(json.dumps(m, ensure_ascii=False, indent=1))


if __name__ == "__main__":
    main()
