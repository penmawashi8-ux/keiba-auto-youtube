"""障害レースの CG の下ごしらえ: JRA公式の出馬表 → 1万回の計算 → 台本。sim_cg_race.yml の prep から呼ぶ。

使い方: python scripts/cg/jump_prep.py <prefix> <出力先> [--short] [--allow-undrawn]
data/cg/jump_races.json に載っている prefix だけに使う。年間結果 sim/year20XX_races.jsonl が先に要る
"""
import json
import subprocess
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))
import sim_jra as j      # noqa: E402

prefix, out, extra = sys.argv[1], sys.argv[2], sys.argv[3:]
c = json.loads(Path("data/cg/jump_races.json").read_text(encoding="utf-8"))[prefix]
ent, careers = j.parse(j._get(c["url"]), c["race_id"], c["date"])
print(ent["race_name"], ent["surface"], ent["distance"], len(ent["horses"]), "頭 枠順", "確定" if ent["drawn"] else "未確定")
Path("sim").mkdir(exist_ok=True)
Path(f"sim/{prefix}_entries.json").write_text(json.dumps(ent, ensure_ascii=False), encoding="utf-8")
Path(f"sim/{prefix}_careers.json").write_text(json.dumps(careers, ensure_ascii=False), encoding="utf-8")
for cmd in (["scripts/sim_jump.py", "make", prefix, "sim"], ["scripts/sim_cg_jump.py", prefix, out, *extra]):
    subprocess.run([sys.executable, *cmd], check=True)
