"""Upload a rendered episode to YouTube with the Data API (runs in GitHub Actions, no PC needed).

    python -m tm.upload episodes/s003-xxx [--privacy private|unlisted|public] [--dry-run]

Reads   <ep>/out/<id>.mp4, <ep>/out/description.txt (line 1 = title), optional <ep>/thumbnail.png|jpg
Writes  <ep>/UPLOADED.json (video id + time). If it already exists the upload is skipped (no duplicates).
Auth    env YT_CLIENT_ID, YT_CLIENT_SECRET, YT_REFRESH_TOKEN (GitHub Actions secrets; see docs/YOUTUBE_UPLOAD.md).

Default privacy is `private`: a Google API project that has not passed the YouTube API audit has its uploads
locked to private anyway, and the owner approves + publishes in Studio (matches the "approve before publish" rule).
Quota: videos.insert = 1600 units, thumbnails.set = 50, of 10,000/day -> one Short a day is far inside the limit.
"""
from __future__ import annotations

import argparse
import json
import os
import re
import sys
import time
from datetime import datetime, timezone
from pathlib import Path

import requests
import yaml

TOKEN_URL = "https://oauth2.googleapis.com/token"
INSERT_URL = "https://www.googleapis.com/upload/youtube/v3/videos"
THUMB_URL = "https://www.googleapis.com/upload/youtube/v3/thumbnails/set"
CHUNK = 8 * 1024 * 1024


def access_token() -> str:
    r = requests.post(TOKEN_URL, data={
        "client_id": os.environ["YT_CLIENT_ID"], "client_secret": os.environ["YT_CLIENT_SECRET"],
        "refresh_token": os.environ["YT_REFRESH_TOKEN"], "grant_type": "refresh_token"}, timeout=60)
    if r.status_code != 200:
        sys.exit(f"token refresh failed {r.status_code}: {r.text[:300]}  (refresh token expired? re-run tm/ytauth.py)")
    return r.json()["access_token"]


def build_metadata(ep: Path, spec: dict, privacy: str) -> dict:
    txt = (ep / "out" / "description.txt").read_text(encoding="utf-8").strip().splitlines()
    title = spec.get("title") or txt[0]
    desc = "\n".join(txt[1:]).strip()
    tags = [t for t in spec.get("tags", [])][:15]
    is_short = spec.get("format") == "short"
    if is_short and "#shorts" not in desc.lower():
        desc += "\n\n#Shorts"
    return {
        "snippet": {"title": title[:100], "description": desc[:4900], "tags": tags,
                    "categoryId": str(spec.get("category_id", 27)),  # 27 = Education
                    "defaultLanguage": "en", "defaultAudioLanguage": "en"},
        "status": {"privacyStatus": privacy, "selfDeclaredMadeForKids": False,
                   # AI-made visuals; the narrator is the owner's own cloned voice. Channel setting = 'yes' (s002).
                   "containsSyntheticMedia": bool(spec.get("synthetic_media", True)),
                   "embeddable": True, "publicStatsViewable": True},
    }


def upload_video(tok: str, mp4: Path, meta: dict) -> str:
    h = {"Authorization": f"Bearer {tok}", "Content-Type": "application/json; charset=UTF-8",
         "X-Upload-Content-Type": "video/mp4", "X-Upload-Content-Length": str(mp4.stat().st_size)}
    r = requests.post(INSERT_URL, params={"uploadType": "resumable", "part": "snippet,status",
                                          "notifySubscribers": "false"},
                      headers=h, data=json.dumps(meta), timeout=60)
    if r.status_code != 200:
        sys.exit(f"upload init failed {r.status_code}: {r.text[:500]}")
    loc, size, sent = r.headers["Location"], mp4.stat().st_size, 0
    with mp4.open("rb") as f:
        while True:
            chunk = f.read(CHUNK)
            end = sent + len(chunk) - 1
            for attempt in range(5):
                rr = requests.put(loc, data=chunk, timeout=300, headers={
                    "Content-Length": str(len(chunk)), "Content-Range": f"bytes {sent}-{end}/{size}"})
                if rr.status_code in (200, 201, 308):
                    break
                time.sleep(2 ** attempt * 3)
            else:
                sys.exit(f"chunk failed {rr.status_code}: {rr.text[:300]}")
            if rr.status_code in (200, 201):
                return rr.json()["id"]
            sent += len(chunk)


def set_thumbnail(tok: str, vid: str, img: Path) -> str:
    ctype = "image/png" if img.suffix.lower() == ".png" else "image/jpeg"
    r = requests.post(THUMB_URL, params={"videoId": vid}, data=img.read_bytes(), timeout=120,
                      headers={"Authorization": f"Bearer {tok}", "Content-Type": ctype})
    return "ok" if r.status_code == 200 else f"skipped ({r.status_code}: custom thumbnails need phone-verified channel)"


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("episode")
    ap.add_argument("--privacy", default="private", choices=["private", "unlisted", "public"])
    ap.add_argument("--dry-run", action="store_true")
    a = ap.parse_args()
    ep = Path(a.episode).resolve()
    spec = yaml.safe_load((ep / "episode.yaml").read_text(encoding="utf-8"))
    done = ep / "UPLOADED.json"
    if done.exists():
        print("already uploaded:", done.read_text()); return
    mp4 = ep / "out" / f"{spec['id']}.mp4"
    meta = build_metadata(ep, spec, a.privacy)
    if a.dry_run:
        print(json.dumps(meta, indent=2, ensure_ascii=False)); print("video:", mp4, mp4.exists()); return
    if not os.environ.get("YT_REFRESH_TOKEN"):
        print("::warning::YT_REFRESH_TOKEN not set -> upload skipped"); return
    tok = access_token()
    vid = upload_video(tok, mp4, meta)
    thumb = next((p for p in (ep / "thumbnail.png", ep / "thumbnail.jpg") if p.exists()), None)
    tmsg = set_thumbnail(tok, vid, thumb) if thumb else "none"
    info = {"video_id": vid, "url": f"https://youtube.com/shorts/{vid}" if spec.get("format") == "short"
            else f"https://youtu.be/{vid}", "privacy": a.privacy, "thumbnail": tmsg,
            "uploaded_at": datetime.now(timezone.utc).isoformat(timespec="seconds")}
    done.write_text(json.dumps(info, indent=2), encoding="utf-8")
    print(json.dumps(info))


if __name__ == "__main__":
    main()
