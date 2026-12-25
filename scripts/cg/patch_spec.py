#!/usr/bin/env python3
"""描き終わった CG 動画の、ゲートが映る冒頭だけを描き直すための準備。
使い方: python scripts/cg/patch_spec.py cgwork   （spec.json のカメラを今の sim_cg.py と同じにし、描き直すコマの番号を patch.txt に書く）"""
import json
import math
import sys
from pathlib import Path

W = Path(sys.argv[1])
spec = json.loads((W / "spec.json").read_text(encoding="utf-8"))
C, F = spec["course"], spec["frames"]
ST, LAP, TW, S0 = C["straight"], C["lap"], C["track_w"], C["start_s"]
R = (LAP - 2 * ST) / (2 * math.pi)


def P(s, off=0.0, z=0.0):
    s, rr = s % LAP, R + off
    if s < ST:
        x, y = -ST / 2 + s, -rr
    elif s - ST < math.pi * R:
        th = -math.pi / 2 + (s - ST) / R
        x, y = ST / 2 + rr * math.cos(th), rr * math.sin(th)
    elif s - ST - math.pi * R < ST:
        x, y = ST / 2 - (s - ST - math.pi * R), rr
    else:
        th = math.pi / 2 + (s - 2 * ST - math.pi * R) / R
        x, y = -ST / 2 + rr * math.cos(th), rr * math.sin(th)
    return [-x if C["right"] else x, y, z]


def lerp(a, b, u):
    return [round(p + (q - p) * u, 3) for p, q in zip(a, b)]


corner = [i for i, f in enumerate(F) if f.get("shot") == "corner34"]
if corner:                                                               # 中山大障害: 3〜4コーナーのカメラだけを今の式にする
    sys.path.insert(0, str(Path(__file__).parent))
    import jump_course as jc
    short = spec["res"][0] < spec["res"][1]
    for i in corner:
        c = jc.corner_cam(max(F[i]["s"]), short)
        F[i]["cam"] = {"loc": [round(v, 3) for v in c[0]], "look": [round(v, 3) for v in c[1]], "lens": c[2]}
    (W / "spec.json").write_text(json.dumps(spec, ensure_ascii=False), encoding="utf-8")
    (W / "patch.txt").write_text(",".join(map(str, corner)))
    print(f"描き直すコマ {corner[0]}〜{corner[-1]}（{len(corner)}枚 / 全{len(F)}枚）")
    sys.exit()

i0 = next(i for i, f in enumerate(F) if f["tau"] == 0 and not f["run"][0])
i1 = next(i for i in range(i0, len(F)) if F[i]["run"][0])                 # ここからレース
i2 = next(i for i in range(i1, len(F)) if F[i]["tau"] > 4.0) + 1          # ゲートを片付けるまで
if i0 > 0:                                                               # 横（つかみのあと）だけ、空からのカメラ
    for i in range(i0, i1):
        u = (i - i0) / (i1 - i0)
        if u < 0.45:
            a = u / 0.45
            a = a * a * (3 - 2 * a)
            F[i]["cam"] = {"loc": lerp(P(S0 + 210, 4, 62), P(S0 + 85, TW / 2, 17), a),
                           "look": lerp(P(S0 + 40, 0, 0), P(S0, TW / 2, 1), a), "lens": round(28 + 8 * a, 2)}
(W / "spec.json").write_text(json.dumps(spec, ensure_ascii=False), encoding="utf-8")
(W / "patch.txt").write_text(",".join(map(str, range(i0, i2))))
print(f"描き直すコマ {i0}〜{i2 - 1}（{i2 - i0}枚 / 全{len(F)}枚）")
