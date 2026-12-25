"""障害レース（中山の大障害コース 4100m）の CG の台本。出力は sim_cg.py と同じ spec.json / plan.json / voice。

使い方: python scripts/sim_cg_jump.py <prefix> <出力先> [--short]
レースは4分47秒と長いので、障害と坂路を中心に見せ、間は飛ばす（残りの距離を出し続けるので、飛んだことは分かる）。
"""
import json
import math
import os
import re
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).parent))
sys.path.insert(0, str(Path(__file__).parent / "cg"))
import jump_course as jc         # noqa: E402
import race_names as rn          # noqa: E402
import sim_cg as sc              # noqa: E402
import sim_dream_race as sd      # noqa: E402
import sim_render as sr          # noqa: E402
from sim_cg import FPS, ease, lerp       # noqa: E402

READ = {"J・GI": "ジェイ・ジーワン", "大竹柵": "おおちくさく", "竹柵": "ちくさく", "大いけ垣": "おおいけがき", "いけ垣": "いけがき", "襷": "たすき", "坂路": "はんろ", "水ごう": "すいごう"}
W = jc.WIDTH


def main() -> None:
    prefix, out = sys.argv[1], Path(sys.argv[2])
    short = sc.SHORT = "--short" in sys.argv
    out.mkdir(parents=True, exist_ok=True)
    inp = json.loads((sc.SIM / f"{prefix}_cg_input.json").read_text(encoding="utf-8"))
    race = inp["race"]
    dist, venue = race["distance"], race["venue"]
    if dist != jc.DIST or venue != "中山":
        sys.exit("中山の障害4100mだけに対応")
    if not race["drawn"] and "--allow-undrawn" not in sys.argv:
        sys.exit("枠順がまだ確定していない")
    sr.set_course(sr.course_key(venue, 2000, "芝"))              # 内回りの長円（スタンド・ゴールの位置）
    hs = sorted(inp["horses"], key=lambda h: h["num"])
    names = [h["name"] for h in hs]
    n = len(hs)
    fin = dict(inp["shown"])
    finish = [fin[m] for m in names]
    win_t, t_end = min(finish), max(finish)
    step = 0.05
    taus = [k * step for k in range(int((t_end + 14) / step) + 1)]
    D, LAT = sc.formation3d(finish, [h["style"] for h in hs], dist, taus, W, spread=1.7)
    lead_d = [max(D[i][k] for i in range(n)) for k in range(len(taus))]

    def at(tau):
        x = min(max(tau / step, 0.0), len(taus) - 1.001)
        k = int(x)
        u = x - k
        return ([D[i][k] + (D[i][k + 1] - D[i][k]) * u for i in range(n)],
                [LAT[i][k] + (LAT[i][k + 1] - LAT[i][k]) * u for i in range(n)])

    def tau_at(u):                                        # 先頭が u[m] に来る時刻
        return taus[next((k for k, d in enumerate(lead_d) if d >= u), len(taus) - 1)]

    P = jc.P
    CP = lambda u, off, z: P(u, off, z, floor=False)     # noqa: E731  カメラ（谷の底に沈めない）
    ST, TW, LAP = sr.STRAIGHT_M, sr.TRACK_W_M, sr.LAP_M
    G = ST / 2 - jc.GOAL_X                                # ゴール板の位置（長円の座標）

    def O(s, off=0.0, z=0.0):
        """長円（芝コース）の座標。ゴール前とスタンドの映像用"""
        R = sr.CURVE_R_M
        if 0 <= s < ST:
            x, y = -ST / 2 + s, -(R + off)
        else:
            x, y = -ST / 2 + s, -(R + off)
        return [-x, y, z]

    frames, plan = [], {"fps": FPS, "segments": [], "overlays": [], "voice": [], "order_strip": [], "remaining": [], "horses": hs, "race": race}

    def add(tau, cam, run=True, shot=None):
        d, la = at(tau)
        frames.append({"tau": round(tau, 3), "s": [round(x, 3) for x in d], "lat": [round(x, 3) for x in la],
                       "dist": [round(x * jc.K, 3) for x in d], "run": [1 if run else 0] * n, "shot": shot,
                       "cam": {"loc": [round(v, 3) for v in cam[0]], "look": [round(v, 3) for v in cam[1]], "lens": round(cam[2], 2)}})

    now = lambda: len(frames) / FPS                       # noqa: E731
    tts = sd.make_tts(out / "voice")

    def say(text, t0, kind="narr"):
        spoken = sc.speech(text)
        for a, b in READ.items():
            spoken = spoken.replace(a, b)
        clip = tts(spoken)
        if not clip and os.environ.get("GITHUB_ACTIONS"):
            sys.exit(f"読み上げを作れなかったので中止: {text[:40]}")
        dur = clip[1] if clip else len(text) * 0.14
        if clip:
            plan["voice"].append({"t": round(t0, 3), "file": Path(clip[0]).name, "dur": round(dur, 3), "kind": kind, "text": text})
        return dur

    def segment(name, t0, t1, **kw):
        plan["segments"].append({"name": name, "t0": round(t0, 3), "t1": round(t1, 3), **kw})

    def overlay(ty, t0, t1, **kw):
        plan["overlays"].append({"type": ty, "t0": round(t0, 3), "t1": round(t1, 3), **kw})

    by_rank = sorted(hs, key=lambda h: h["rank"])
    fav = by_rank[0]
    JS = jc.jumps()
    nj = len(JS)
    JF = {k + 1: f["u"] for k, f in enumerate(JS)}       # 何回目の障害 → スタートからの距離
    V = [955, 1235, 2030, 2235, 2995, 3415]              # 坂路の底

    # ---- カメラ（mid: 前の馬たちの真ん中、lead: 先頭）
    def side_pan(u, side=1, back=0.0, h=2.2, lens=34, far=9.0):
        """障害の真横に置いたカメラ。馬群を追って首を振る"""
        off = W + far if side > 0 else -far
        c = CP(u + 7 + back, off, h)
        return lambda lead, mid: (c, P(u + max(min(mid - u, 36), -14) * 0.55 + 1, W / 2, 1.5), lens)

    def front(u, ahead=26, off=W + 3.5, h=5.6, lens=42):
        """障害の先に置いたカメラ。飛んでこちらへ向かってくる"""
        c = CP(u + ahead, off, h)
        return lambda lead, mid: (c, P(u + max(min(mid - u, 8), -4), W / 2, 1.5), lens)

    def crane(ahead=24, off=W + 16, h=9.0, lens=40):
        return lambda lead, mid: (CP(mid + ahead, off, h), P(mid - 2, W / 2, 0.6), lens)

    def valley(u, off=W + 25, h=2.6, lens=32):
        """谷のふちの真横から。下っていって、上がってくるところを追う"""
        c = CP(u + 4, off, h)
        return lambda lead, mid: (c, P(u + max(min(mid - u, 45), -45) * 0.8, W / 2, 1.2), lens)

    st0 = CP(62, W + 6, 3.0)

    def ahead2(lead):
        """先頭と、画面に入る範囲（30m以内）の次の馬の位置 (距離, 横)。直線で先頭が画面から切れないように、ここへカメラを向ける"""
        d, la = at(tau_at(lead))
        o = sorted(range(n), key=lambda i: -d[i])
        b = o[1] if d[o[0]] - d[o[1]] < 30 else o[0]
        return (d[o[0]], la[o[0]]), (d[b], la[b])

    def home(lead, mid):
        """最後の直線を斜め前から。先頭の先を同じ速さで下がっていく"""
        (d1, l1), (d2, l2) = ahead2(lead)
        c = O(G - (dist - lead) * jc.K + (34 if short else 30), 10.0, 2.8)
        return c, P(d1 * 0.7 + d2 * 0.3, l1 * 0.7 + l2 * 0.3, 1.3), 68 if short else 64

    def fin_(lead, mid):
        """ゴール前を真横から。先頭と2番手の真ん中を映し、離れているほど引く"""
        (d1, _), (d2, _) = ahead2(lead)
        gap = (d1 - d2) * jc.K
        x = G - (dist - lead) * jc.K - gap / 2
        wide = max(0.0, gap - (7 if short else 22)) * (1.5 if short else 0.8)      # 縦は横幅が狭いので早めに引く
        return O(x + 1, TW + 24 + wide, 7.5 + wide * 0.15), O(x, 9, 1.0), 52 if short else 66
    hf = {k + 1: f for k, f in enumerate(JS)}

    def cap(k, extra=""):
        f = hf[k]
        return (f"{f['name']}", f"{k}回目の障害・高さ{f['h']}m 幅{f['w']}m" + extra)

    # (先頭の位置の範囲, カメラ, 速さ, 名前, 字幕, [(その距離, 実況)])。範囲が続いていればカットしても時間は飛ばない
    o_at = lambda u: sorted(range(n), key=lambda i: -at(tau_at(u))[0][i])       # noqa: E731
    a = lambda u, k: names[o_at(u)[k]]                    # noqa: E731
    late = o_at(3800)
    top3 = sorted(range(n), key=lambda i: finish[i])
    gain = next((i for i in top3[:3] if i != late[0]), top3[0])
    SHOTS = [
        ((0, 100), lambda ld, md: (st0, P(md + 4, W / 2, 1.2), 40 + ld * 0.12), 1.2, "start", None, [(1, "スタートしました！まずは最初のいけ垣へ！")]),
        ((100, 190), front(JF[1]), 1.0, "f1", cap(1), []),
        ((445, 540), side_pan(JF[2], -1), 1.0, "f2", cap(2), [(450, f"スタンド前、水ごうを越えて、先頭は{a(460, 0)}、2番手に{a(460, 1)}")]),
        ((540, 632), crane(), 1.1, "f3", cap(3), []),
        ((742, 826), side_pan(JF[4], 1, lens=36), 1.0, "f4", cap(4), [(744, f"最後方に{a(780, n - 1)}、じっくり進みます")]),
        ((900, 1016), valley(V[0]), 1.2, "v1", ("坂路", "谷のような坂を下って上る・全部で6回"), [(902, "坂路です。谷のような坂を、下って、上る！")]),
        ((1170, 1300), valley(V[1], off=-25), 1.2, "v2", ("襷コースの坂路", "高低差5.3m"), [(1172, "ここから襷コースへ。高低差は5.3メートル！")]),
        ((1395, 1437), front(JF[5], 28), 1.0, "f5a", cap(5, "・最大級の障害"), [(1396, "さあ、大竹柵！高さ1.6メートル！")]),
        ((1437, 1494), side_pan(JF[5], -1, lens=32), 0.62, "f5b", cap(5, "・最大級の障害"), []),
        ((1778, 1876), crane(ahead=26), 1.1, "f6", cap(6, "・ここは左回り"), [(1780, f"ここからは左回り。先頭は{a(1800, 0)}です")]),
        ((2386, 2427), front(JF[7], 28), 1.0, "f7a", cap(7, "・最大級の障害"), [(2387, "2度目の襷コース。大いけ垣！")]),
        ((2427, 2482), side_pan(JF[7], -1, lens=32), 0.62, "f7b", cap(7, "・最大級の障害"), []),
        ((2572, 2664), side_pan(JF[8], 1, lens=36), 1.0, "f8", cap(8), [(2574, "右回りに戻って、残りおよそ1500メートル")]),
        ((2772, 2850), front(JF[9]), 1.1, "f9", cap(9), []),
        ((3184, 3276), side_pan(JF[10], -1), 1.0, "f10", cap(10), [(3186, f"向正面の竹柵を越える！先頭は{a(3200, 0)}！")]),
        ((3368, 3466), valley(V[5]), 1.3, "v6", ("最後の坂路", "これで6回目"), [(3370, "最後の坂路！後ろも差を詰めてきた！")]),
        ((3570, 3610), front(JF[nj], 28), 1.0, "f11a", cap(nj, "・最後の障害"), [(3571, f"最後の障害！先頭は{a(3590, 0)}！")]),
        ((3610, 3662), side_pan(JF[nj], 1, lens=32), 0.8, "f11b", cap(nj, "・最後の障害"), []),
        ((3662, 3868), lambda ld, md: jc.corner_cam(ld, short), 1.35, "corner34", None, [(3690, "ダートコースを横切って、芝の直線へ！")]),
        ((3868, 3985), home, 1.1, "headon", None, [(3872, f"最後の直線！先頭は{a(3890, 0)}！{names[gain]}も伸びてくる！")]),
        ((3985, 4100), fin_, 1.0, "finish", None, []),
    ]
    if short:
        keep = ("start", "f1", "v2", "f5a", "f5b", "f7a", "f7b", "f10", "f11a", "f11b", "corner34", "headon", "finish")
        SHOTS = [s for s in SHOTS if s[3] in keep]

    # ---- オープニング
    if not short:
        t0 = now()
        dur = say(f"{rn.spoken(race['race_name'])}。4100メートルで、障害を{nj}回飛び越える、J・GIです。"
                  f"出走{n}頭を1万回走らせました。勝率1位の馬は、レースのあとで発表します。まずは、代表的な1回です。", t0 + 0.4)
        intro_len = max(11.0, dur + 0.9)
        cut = 3.8                                         # つかみ: 大竹柵の飛越
        tau, cf = tau_at(JF[5] - 6), side_pan(JF[5], -1, lens=36)
        for _ in range(int(cut * FPS)):
            d, _la = at(tau)
            od = sorted(d, reverse=True)
            add(tau, cf(od[0], sum(od[:5]) / 5))
            tau += 0.7 / FPS
        rest = intro_len - cut
        for f in range(int(rest * FPS)):
            u = f / (rest * FPS)
            if u < 0.6:                                   # 上空: コース全体の形を見せる
                e = ease(u / 0.6)
                add(0.0, (lerp([-60, -330, 300], [120, -150, 210], e), lerp([0, 60, 0], [40, 90, 0], e), 24 + 3 * e), run=False)
            else:
                e = ease((u - 0.6) / 0.4)
                add(0.0, (lerp(CP(48, W + 6, 5.5), CP(30, W / 2 + 6, 2.6), e), P(0, W / 2, 1.4), 32 + 6 * e), run=False)
        segment("intro", t0, now())
        overlay("title", t0 + 0.8, now() - 0.4)
    else:
        t0 = now()
        dur = say(f"{rn.spoken(race['race_name'])}を1万回シミュレーション。その代表的な1回がこちら！", t0 + 0.2)
        L = max(3.5, dur + 0.4)
        tau, cf = tau_at(JF[5] - 8), side_pan(JF[5], -1, lens=26)
        for _ in range(int(L * FPS)):
            od = sorted(at(tau)[0], reverse=True)
            add(tau, cf(od[0], sum(od[:4]) / 4))
            tau += 0.6 / FPS
        segment("intro", t0, now())
        overlay("short_title", t0, now())

    # ---- レース
    race_t0 = now()
    shot_log, cuts, texts = [], [], []
    tag_on = [0] * n
    for (u0, u1), cf, sp, name, capn, lines in SHOTS:
        if short:
            sp *= 1.15
        t0 = now()
        k0 = len(frames)
        shot_log.append((name, t0))
        tau, end = tau_at(u0) if u0 else 0.0, tau_at(u1)
        if name == "finish":
            end = win_t + 3.4
        pend = list(lines)
        while tau < end:
            d, _ = at(tau)
            od = sorted(d, reverse=True)
            while pend and od[0] >= pend[0][0] - 1:
                texts.append((now(), pend.pop(0)[1]))
            add(tau, cf(od[0], sum(od[:5]) / 5), shot=name)
            tau += sp / FPS
        # カメラをならす
        src = [dict(fr["cam"]) for fr in frames[k0:]]
        for q in range(len(src)):
            lo, hi = max(0, q - 14), min(len(src), q + 15)
            for key in ("loc", "look"):
                frames[k0 + q]["cam"][key] = [round(sum(src[r][key][c] for r in range(lo, hi)) / (hi - lo), 3) for c in range(3)]
        for q in range(k0, len(frames)):                 # 名札（1秒ごとに選び直す）
            fr = frames[q]
            if (q - k0) % FPS == 0:
                order = sorted(range(n), key=lambda i: -fr["s"][i])
                ok = [0] * n if name == "start" else [1] * n
                tag_on = sc.pick_tags((fr["cam"]["loc"], fr["cam"]["look"], fr["cam"]["lens"]), list(zip(fr["s"], fr["lat"])), order, ok, P,
                                      tag_on if q > k0 else [0] * n)
            fr["tags"] = tag_on
        if capn:
            last = plan["overlays"][-1]
            if last["type"] == "caption" and (last["label"], last["sub"]) == capn and abs(last["t1"] - t0) < 0.2:
                last["t1"] = round(now(), 3)
            else:
                overlay("caption", t0 + 0.05, now(), label=capn[0], sub=capn[1])
    race_t1 = now()
    segment("race", race_t0, race_t1, shots=[(s, round(t, 3)) for s, t in shot_log])
    overlay("race_tag", race_t0, race_t1)
    cur = race_t0 + 0.1
    w = names[top3[0]]
    fin_f = next(k for k, fr in enumerate(frames) if k / FPS >= race_t0 and fr["tau"] >= win_t - 1.5)
    texts.append((fin_f / FPS, f"{w}、先頭でゴールイン！"))
    texts.append((fin_f / FPS + 3.2, f"2着は{names[top3[1]]}、3着は{names[top3[2]]}"))
    texts.sort()
    for j, (want, txt) in enumerate(texts):
        if cur - want > 2.5 and j < len(texts) - 2:
            print("  実況を省略:", txt)
            continue
        s0 = max(want, cur)
        cur = s0 + say(txt, s0, "call") + 0.25

    for k in range(int(race_t0 * FPS), len(frames), FPS):
        order = sorted(range(n), key=lambda i: -frames[k]["s"][i])
        plan["order_strip"].append({"t0": round(k / FPS, 3), "t1": round(min((k + FPS) / FPS, race_t1), 3), "order": [hs[i]["num"] for i in order]})
    for k in range(int(race_t0 * FPS), len(frames)):
        rem = dist - max(frames[k]["s"])
        m = math.ceil(rem / 100) * 100 if rem > 0 else 0
        rl, t = plan["remaining"], k / FPS
        if not rl or rl[-1]["m"] != m:
            if rl:
                rl[-1]["t1"] = round(t, 3)
            rl.append({"m": int(m), "t0": round(t, 3), "t1": round(t, 3)})
    plan["remaining"][-1]["t1"] = round(race_t1, 3)

    def tags_for(k0, allow=None):
        """k0 以降のコマに名札を付ける"""
        on = [0] * n
        for q in range(k0, len(frames)):
            fr = frames[q]
            if (q - k0) % FPS == 0:
                order = sorted(range(n), key=lambda i: -fr["s"][i])
                on = sc.pick_tags((fr["cam"]["loc"], fr["cam"]["look"], fr["cam"]["lens"]), list(zip(fr["s"], fr["lat"])), order, [1] * n, P, on)
            fr["tags"] = on

    if not short:
        t0, k0 = now(), len(frames)                       # ゴール前のリプレイ
        tau = win_t - 2.2
        while tau < win_t + 0.7:
            ld = max(at(tau)[0])
            s = G - (dist - ld) * jc.K
            add(tau, (O(s - 2, TW + 12, 2.6), O(s - 6, 8, 1.3), 52))
            tau += 0.34 / FPS
        tags_for(k0)
        segment("replay", t0, now())
        overlay("replay", t0, now())

        t0, k0 = now(), len(frames)                       # 着順
        dur = say("ゴール。" + "、".join(f"{k + 1}着は{hs[i]['num']}番{names[i]}" for k, i in enumerate(top3[:3])) + "。", t0 + 0.4)
        L = max(6.5, dur + 1.2)
        tau = win_t + 1.0
        for f in range(int(L * FPS)):
            u = f / (L * FPS)
            c = sum(sorted(at(tau)[0], reverse=True)[:3]) / 3
            add(tau, (CP(c - 30 + 10 * u, W + 42, 20 - 5 * u), P(c, W / 2, 0.8), 40))
            tau += 0.9 / FPS
        segment("result", t0, now())
        overlay("result", t0 + 0.6, now() - 0.2, top=[{"num": hs[i]["num"], "waku": hs[i]["waku"], "name": names[i], "time": sd.fmt_time(finish[i])} for i in top3[:3]])
        hold = win_t + 1.0 + L * 0.9

        t0 = now()                                        # 1万回の勝率
        dur = say(f"では、1万回走らせた結果です。勝率1位は{fav['num']}番{fav['name']}で{fav['win'] * 100:.1f}%。2位は{by_rank[1]['name']}、{by_rank[1]['win'] * 100:.1f}%。"
                  f"3位は{by_rank[2]['name']}、{by_rank[2]['win'] * 100:.1f}%。1位の馬でも勝つのは{round(1 / max(fav['win'], 1e-9))}回に1回ほどです。", t0 + 0.4)
        L = max(10.0, dur + 1.4)
        for f in range(int(L * FPS)):
            u = f / (L * FPS)
            s = 20 + 190 * u
            add(hold, (O(s, -35, 16), O(s + 70, TW + 45, 9), 30), run=False)
        segment("rates", t0, now())
        overlay("rates", t0 + 0.4, now() - 0.2, rows=[{"num": h["num"], "waku": h["waku"], "name": h["name"], "win": round(h["win"], 4)} for h in by_rank[:5]])

        t0 = now()                                        # 全頭の勝率
        dur = say(f"全{n}頭の勝率は、こちらです。あなたの本命は、何位でしたか？", t0 + 0.4)
        L = max(9.0, dur + 2.2)
        for f in range(int(L * FPS)):
            u = f / (L * FPS)
            add(hold, (lerp([150, -210, 150], [60, -260, 190], u), lerp([20, 60, 0], [0, 70, 0], u), 30), run=False)
        segment("board", t0, now())
        overlay("board", t0 + 0.3, now() - 0.2, mark=None, rows=[{"num": h["num"], "waku": h["waku"], "name": h["name"], "jockey": h["jockey"],
                                                                  "win": round(h["win"], 4), "top3": round(h["top3"], 4)} for h in by_rank])

        used = [5, 7, 4]                                  # 勝率上位3頭の紹介: 障害を飛ぶところをスローで
        for k, h in enumerate(by_rank[:3]):
            i = names.index(h["name"])
            t0 = now()
            flat = "平地の" if re.search(r"[1-3]勝クラス|万下", (h.get("last") or {}).get("race", "")) else ""     # 障害にこの条件のレースはない
            lp = f"{flat}{re.sub(r'[(].*', '', h['last']['race'])}で{h['last']['pos']}着" if h.get("last") else ""
            bits = ([f"前走は{lp}"] if lp else []) + [f"{s[0]}は、{s[1]}" for s in h["strong"][:1]]
            body = "。".join(bits) or f"障害は{h['starts']}戦{h['wins']}勝"
            dur = say(f"勝率{k + 1}位、{h['name']}。{body}。", t0 + 0.3)
            L = max(6.5, dur + 1.0)
            u = JF[used[k]]
            t_i = next(taus[q] for q in range(len(taus)) if D[i][q] >= u)
            lat = at(t_i)[1][i]
            nb = {sg: sum(abs(at(t_i)[0][j] - u) < 7 and (at(t_i)[1][j] - lat) * sg > 0 for j in range(n) if j != i) for sg in (1, -1)}
            sg = 1 if nb[1] <= nb[-1] else -1
            rate = 0.24
            tau = t_i - L * rate * 0.45
            for f in range(int(L * FPS)):
                s = at(tau)[0][i]
                add(tau, (CP(u + 8.5, W + 6 if sg > 0 else -6, 2.4), P(s + 0.6, lat, 1.1), 40))            # 少し下を見て、馬を紹介の札より上に置く
                frames[-1]["tags"] = [int(j == i) for j in range(n)]
                tau += rate / FPS
            segment(f"focus{k + 1}", t0, now())
            overlay("focus", t0 + 0.3, now() - 0.2, rank=k + 1, num=h["num"], waku=h["waku"], name=h["name"], jockey=h["jockey"], win=round(h["win"], 4),
                    style=h["style_name"], record=f"障害 {h['starts']}戦{h['wins']}勝（2022年以降）",
                    points=([f"前走：{lp}"] if lp else []) + [f"{s[0]}：{s[1]}" for s in h["strong"][:1]])

        t0 = now()                                        # エンディング
        dur = say("データはあくまで目安です。人馬の無事な完走を願って、あなたの予想は、コメントで教えてください。", t0 + 0.3)
        L = max(6.0, dur + 1.5)
        for f in range(int(L * FPS)):
            u = ease(f / (L * FPS))
            add(hold, (lerp(O(G - 25, -12, 5), O(G - 120, -190, 95), u), O(G - 15, TW * 0.7 + 10 * u, 3), 32 - 4 * u), run=False)
        segment("outro", t0, now())
        overlay("outro", t0 + 0.4, now())
    else:
        t0, k0 = now(), len(frames)
        t_say = max(t0 + 0.3, cur)                       # 実況の最後が終わってから読む
        dur = say(sc.SHORT_END, t_say)
        tau = win_t + 3.4
        for f in range(int(max(4.5, t_say - t0 + dur + 0.7) * FPS)):
            c = sum(sorted(at(tau)[0], reverse=True)[:3]) / 3
            add(tau, (CP(c - 18, W + 18, 10), P(c, W / 2, 1.0), 40))
            tau += 0.7 / FPS
        segment("result", t0, now())
        overlay("end_card", t0 + 0.2, now())

    for fr in frames:
        fr.setdefault("tags", [0] * n)
    plan.update(total=round(now(), 3), res=[1080, 1920] if short else sc.RES, n_frames=len(frames), two=False, jump=True, spot=sc.SPOT.get(race["race_id"]))
    spec = {
        "course": {"lap": LAP, "straight": ST, "right": sr.RIGHT, "track_w": TW, "dist": dist, "start_s": 0, "name": venue, "surface": "芝", "kind": "jump"},
        "horses": [{"num": h["num"], "waku": h["waku"], "name": h["name"], "coat": h.get("coat") or (h["num"] * 5 + 3) % 6,
                    "silk": sc.SILKS[(h["num"] * 7) % len(sc.SILKS)], "cap": sc.CAP[h["waku"] - 1]} for h in hs],
        "horse_model": "data/cg/horse_quaternius.blend", "horse_scale": 0.5, "model_yaw": math.pi / 2, "gallop_frames": 18, "gallop_stride": 7.2,
        "rider_bone": "Torso2", "rider_pos": [0.0, -0.25, 3.0], "label_font": "data/cg/BIZUDPGothic-Bold.ttf", "fps": FPS,
        "res": plan["res"], "samples": 12, "sensor_fit": "HORIZONTAL" if short else "AUTO", "lens_mult": 1.7 if short else 1.0,
        "tag_scale": 1.6 if short else 1.0, "frames": frames}
    (out / "spec.json").write_text(json.dumps(spec, ensure_ascii=False), encoding="utf-8")
    (out / "plan.json").write_text(json.dumps(plan, ensure_ascii=False, indent=1), encoding="utf-8")
    print(f"フレーム数 {len(frames)}（{len(frames) / FPS:.1f}秒）")
    for sg in plan["segments"]:
        print(f"  {sg['name']}: {sg['t0']:.1f}〜{sg['t1']:.1f}秒")
    for name, t in shot_log:
        print(f"    {name} {t:.1f}")


if __name__ == "__main__":
    main()
