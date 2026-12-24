"""描き終わった CG 動画の台本（plan.json）のうち、読みが変わる文だけ音声を作り直す。映像の長さは変えない。

使い方: python scripts/cg/revoice.py <cgwork>（plan.json と voice/ があるフォルダ）
"""
import json
import re
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
import sim_cg as sc          # noqa: E402
import sim_dream_race as sd  # noqa: E402

work = Path(sys.argv[1])
plan = json.loads((work / "plan.json").read_text(encoding="utf-8"))
tts = sd.make_tts(work / "voice")
vs = plan["voice"]
for k, v in enumerate(vs):
    if not re.search(r"[ァ-ヶー一-龥](C|J|CS|JF|FS)(?![A-Za-z.])", v["text"]):
        continue
    clip = tts(sc.speech(v["text"]))
    if not clip:
        sys.exit("読み上げを作れない: " + v["text"][:40])
    room = (vs[k + 1]["t"] if k + 1 < len(vs) else plan["total"]) - v["t"]
    print(f"{v['t']:.1f}秒 {v['dur']:.1f}→{clip[1]:.1f}秒（次まで {room:.1f}秒） {sc.speech(v['text'])}")
    if clip[1] > room - 0.1:
        sys.exit("次の読み上げに重なる")
    v["file"], v["dur"] = Path(clip[0]).name, round(clip[1], 3)
(work / "plan.json").write_text(json.dumps(plan, ensure_ascii=False), encoding="utf-8")
