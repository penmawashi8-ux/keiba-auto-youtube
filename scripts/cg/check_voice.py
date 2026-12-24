"""台本（plan.json）のナレーションが途中で途切れていないか調べる。途切れていれば描画・合成・投稿をしない"""
import json
from pathlib import Path


def problem(plan_path) -> str:
    p = Path(plan_path)
    if not p.exists():
        return ""
    plan = json.loads(p.read_text(encoding="utf-8"))
    end = max((v["t"] + v["dur"] for v in plan["voice"]), default=0.0)
    if plan["total"] - end > 15:
        return f"ナレーションが {end:.0f}秒で途切れている（全体 {plan['total']:.0f}秒）ので中止"
    vs = sorted(plan["voice"], key=lambda v: v["t"])
    for a, b in zip(vs, vs[1:]):
        if a["t"] + a["dur"] - b["t"] > 0.5:
            return f"{b['t']:.1f}秒で読み上げが重なっている（{a['text'][:20]} / {b['text'][:20]}）ので中止"
    return ""
