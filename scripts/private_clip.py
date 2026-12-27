#!/usr/bin/env python3
"""公開リポジトリに中身を見せずに短い映像を渡し、投稿の直前に動画へ重ねる（sim_upload.yml から使う）。

  wait    : この実行だけの鍵を作り、公開鍵を research-output の sim/clip_pub.pem に置き、
            作業ブランチに data/clip_enc/<鍵の指紋>.tar.enc / .key.enc が届くのを待って up/clips/ に復号する
  overlay : 動画 出力 '{"file","at","dur","crop"}' … at 秒から dur 秒だけ映像を上に重ねる
"""
import hashlib
import json
import subprocess
import sys
import time
from pathlib import Path

WORK_REF = "claude/youtube-keiba-video-research-x6jdvw"


def sh(*a, **k):
    return subprocess.run(a, check=True, **k)


def wait():
    d = Path("up/clips")
    d.mkdir(parents=True, exist_ok=True)
    key, pub = Path("up/priv.pem"), Path("up/clip_pub.pem")
    sh("openssl", "genpkey", "-algorithm", "RSA", "-pkeyopt", "rsa_keygen_bits:3072", "-out", str(key), stderr=subprocess.DEVNULL)
    sh("openssl", "pkey", "-in", str(key), "-pubout", "-out", str(pub))
    fp = hashlib.sha256(pub.read_bytes()).hexdigest()[:16]
    sh("git", "config", "user.name", "github-actions[bot]")
    sh("git", "config", "user.email", "github-actions[bot]@users.noreply.github.com")
    for n in range(5):      # 作業ツリーに触らずに公開鍵だけを積む
        sh("git", "fetch", "-q", "origin", "research-output")
        env = {**__import__("os").environ, "GIT_INDEX_FILE": str(Path("up/idx").resolve())}
        sh("git", "read-tree", "FETCH_HEAD", env=env)
        blob = sh("git", "hash-object", "-w", str(pub), capture_output=True, text=True).stdout.strip()
        sh("git", "update-index", "--add", "--cacheinfo", f"100644,{blob},sim/clip_pub.pem", env=env)
        tree = sh("git", "write-tree", env=env, capture_output=True, text=True).stdout.strip()
        c = sh("git", "commit-tree", tree, "-p", "FETCH_HEAD", "-m", "受け渡し用の公開鍵 [skip ci]", capture_output=True, text=True).stdout.strip()
        if subprocess.run(["git", "push", "-q", "origin", f"{c}:refs/heads/research-output"]).returncode == 0:
            break
        time.sleep(3 * (n + 1))
    else:
        sys.exit("公開鍵を置けない")
    print("公開鍵:", fp, flush=True)
    for _ in range(90):
        sh("git", "fetch", "-q", "--depth=1", "origin", WORK_REF)
        got = [subprocess.run(["git", "show", f"FETCH_HEAD:data/clip_enc/{fp}{x}"], capture_output=True) for x in (".key.enc", ".tar.enc")]
        if all(g.returncode == 0 for g in got):
            Path("up/k.enc").write_bytes(got[0].stdout)
            Path("up/t.enc").write_bytes(got[1].stdout)
            sh("openssl", "pkeyutl", "-decrypt", "-inkey", str(key), "-pkeyopt", "rsa_padding_mode:oaep", "-in", "up/k.enc", "-out", "up/k")
            sh("openssl", "enc", "-d", "-aes-256-cbc", "-pbkdf2", "-pass", "file:up/k", "-in", "up/t.enc", "-out", "up/t.tar")
            sh("tar", "-xf", "up/t.tar", "-C", str(d))
            print("映像を受け取った:", sorted(p.name for p in d.iterdir()))
            return
        time.sleep(10)
    sys.exit("映像が届かない")


def overlay(src, out, spec):
    c = json.loads(spec)
    at, dur = float(c["at"]), float(c["dur"])
    crop = c["crop"] + "," if c.get("crop") else ""
    f = (f"[1:v]{crop}fps=30,format=yuva420p,fade=t=in:st=0:d=0.15:alpha=1,fade=t=out:st={dur - 0.25:.2f}:d=0.2:alpha=1,"
         f"setpts=PTS+{at:.2f}/TB[c];[0:v][c]overlay=0:0:eof_action=pass:enable='between(t,{at:.2f},{at + dur:.2f})'[v]")
    sh("ffmpeg", "-y", "-loglevel", "error", "-i", src, "-i", f"up/clips/{c['file']}", "-filter_complex", f, "-map", "[v]", "-map", "0:a",
       "-c:a", "copy", "-c:v", "libx264", "-preset", "medium", "-crf", "19", "-pix_fmt", "yuv420p", "-map_metadata", "-1",
       "-movflags", "+faststart", out)


if __name__ == "__main__":
    wait() if sys.argv[1] == "wait" else overlay(*sys.argv[2:5])
