"""Fetch one background track from Openverse (CC0 / PDM / CC BY only) for an episode.
    python -m tm.bgm_fetch "lofi cafe" out_dir
Writes out_dir/bgm.mp3 (trimmed to 75 s, faded) and out_dir/bgm_credit.json. Run in Actions (Openverse is blocked in the cloud sandbox)."""
import json, subprocess, sys
from pathlib import Path
import requests

q, out = sys.argv[1], Path(sys.argv[2]); out.mkdir(parents=True, exist_ok=True)
UA = {"User-Agent": "typemates-pipeline/1.0 (open-source tooling, bgm fetch)"}
items = []
for qq in (q, q.split()[0], "chill", "acoustic", "piano"):   # widen the search until something usable shows up
    r = requests.get("https://api.openverse.org/v1/audio/", headers=UA, timeout=30,
                     params={"q": qq, "license": "cc0,pdm,by", "page_size": 20, "mature": "false"})
    print(qq, r.status_code, len(r.json().get("results", [])) if r.ok else r.text[:200])
    if r.ok:
        items = [it for it in r.json().get("results", []) if (it.get("category") or "music") in ("music", "") and (it.get("duration") or 0) >= 45000]
    if items:
        break
print(len(items), "candidates")
for it in items:
    dur = (it.get("duration") or 0) / 1000
    if dur < 45 or not it.get("url"):
        continue
    raw = out / "raw.audio"
    try:
        d = requests.get(it["url"], headers=UA, timeout=90)
        d.raise_for_status()
        raw.write_bytes(d.content)
        subprocess.run(["ffmpeg", "-y", "-loglevel", "error", "-i", str(raw), "-t", "75", "-af", "afade=t=in:d=1,afade=t=out:st=72:d=3,loudnorm=I=-20",
                        "-ac", "2", "-b:a", "128k", str(out / "bgm.mp3")], check=True)
    except Exception as e:  # noqa: BLE001
        print("skip", it["id"], e); continue
    raw.unlink(missing_ok=True)
    (out / "bgm_credit.json").write_text(json.dumps({k: it.get(k) for k in ("id", "title", "creator", "license", "license_version", "license_url", "foreign_landing_url", "url")}, indent=1), encoding="utf-8")
    print("PICKED", it["title"], "by", it.get("creator"), it.get("license"))
    break
else:
    sys.exit("no usable track")
