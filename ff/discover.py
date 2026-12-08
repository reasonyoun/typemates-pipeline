"""Daily topic discovery.

Sources (all free, no login):
  1. YouTube search autocomplete  -> what people type (demand signal)
  2. Reddit question subs (top of week) -> real curiosity + upvotes
  3. Google Trends daily RSS (US) -> only science-ish items survive the filter
Competition: top YouTube search results for the question (views, age, count).
Optional: YOUTUBE_API_KEY makes competition lookups more robust.

Output: topics/candidates/YYYY-MM-DD.json  (scored, deduped, classified)
Run:    python -m ff.discover [--limit 60]
"""
from __future__ import annotations

import argparse
import datetime as dt
import json
import math
import os
import re
import statistics
import string
import time
import xml.etree.ElementTree as ET
from pathlib import Path

import requests
import yaml

from . import topics

ROOT = Path(__file__).resolve().parent.parent
CFG = yaml.safe_load((ROOT / "config" / "channel.yaml").read_text(encoding="utf-8"))
UA = {"User-Agent": "Mozilla/5.0 (X11; Linux x86_64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/126 Safari/537.36",
      "Accept-Language": "en-US,en;q=0.9"}
S = requests.Session()
S.headers.update(UA)

SCIENCE_HINT = re.compile(
    r"\b(why|how|what happens|energy|heat|light|gravity|speed|planet|moon|sun|space|water|ice|"
    r"physics|chemistry|science|electric|atom|temperature|weather|ocean|earth|body|brain)\b", re.I)
REJECT = re.compile(
    r"\b(trump|biden|election|democrat|republican|politic|war|israel|gaza|ukraine|russia|abortion|"
    r"gun|celebrity|nfl|nba|stock|crypto|bitcoin|sex|porn|suicide|religio|god)\b", re.I)


def log(*a):
    print("[discover]", *a, flush=True)


# ---------------------------------------------------------------- sources
def yt_autocomplete(seed: str) -> list[str]:
    r = S.get("https://suggestqueries.google.com/complete/search",
              params={"client": "firefox", "ds": "yt", "hl": "en", "gl": "us", "q": seed}, timeout=15)
    r.raise_for_status()
    return r.json()[1]


def source_autocomplete() -> dict[str, dict]:
    out: dict[str, dict] = {}
    for seed in CFG["discovery"]["autocomplete_seeds"]:
        # seed itself + seed + a..z expansion: rank position is a demand proxy
        for suffix in [""] + [f" {c}" for c in string.ascii_lowercase]:
            try:
                sugg = yt_autocomplete(seed + suffix)
            except Exception as e:  # noqa: BLE001
                log("autocomplete fail", seed + suffix, e)
                continue
            for rank, s in enumerate(sugg):
                q = s.strip()
                if len(q.split()) < 4:
                    continue
                d = out.setdefault(q, {"q": q, "sources": set(), "ac_hits": 0, "ac_best_rank": 99})
                d["sources"].add("yt_autocomplete")
                d["ac_hits"] += 1
                d["ac_best_rank"] = min(d["ac_best_rank"], rank)
            time.sleep(0.15)
    log("autocomplete", len(out))
    return out


def source_reddit() -> dict[str, dict]:
    out: dict[str, dict] = {}
    for sub in CFG["discovery"]["reddit_subs"]:
        posts = []
        try:
            r = S.get(f"https://www.reddit.com/r/{sub}/top.json", params={"t": "week", "limit": 100}, timeout=20)
            r.raise_for_status()
            posts = [(c["data"]["title"], c["data"].get("score", 0)) for c in r.json()["data"]["children"]]
        except Exception as e:  # noqa: BLE001
            log("reddit json fail", sub, e, "-> trying RSS")
            try:
                r = S.get(f"https://www.reddit.com/r/{sub}/top/.rss", params={"t": "week"}, timeout=20)
                r.raise_for_status()
                ns = {"a": "http://www.w3.org/2005/Atom"}
                root = ET.fromstring(r.content)
                posts = [(e.findtext("a:title", "", ns), 0) for e in root.findall("a:entry", ns)]
            except Exception as e2:  # noqa: BLE001
                log("reddit rss fail", sub, e2)
        for title, score in posts:
            q = re.sub(r"^\s*(\[.*?\]|ELI5:?|eli5:?)\s*", "", title).strip()
            if "?" not in title and not re.match(r"(?i)(why|how|what|is|can|do|does)\b", q):
                continue
            d = out.setdefault(q, {"q": q, "sources": set(), "reddit_score": 0})
            d["sources"].add(f"reddit:{sub}")
            d["reddit_score"] = max(d.get("reddit_score", 0), int(score or 0))
        time.sleep(1.0)
    log("reddit", len(out))
    return out


def source_trends() -> dict[str, dict]:
    out: dict[str, dict] = {}
    try:
        r = S.get("https://trends.google.com/trending/rss", params={"geo": "US"}, timeout=20)
        r.raise_for_status()
        root = ET.fromstring(r.content)
        for item in root.iter("item"):
            title = item.findtext("title", "")
            news = " ".join((n.text or "") for n in item.iter() if n.tag.endswith("news_item_title"))
            blob = f"{title} {news}"
            if SCIENCE_HINT.search(blob) and not REJECT.search(blob):
                out[title] = {"q": title, "sources": {"google_trends"}, "trend": 1, "trend_context": news[:300]}
    except Exception as e:  # noqa: BLE001
        log("trends fail", e)
    log("trends", len(out))
    return out


# ------------------------------------------------------------ competition
def _parse_views(txt: str) -> int:
    m = re.search(r"([\d.,]+)\s*([KMB]?)", txt.replace(",", ""))
    if not m:
        return 0
    n = float(m.group(1))
    return int(n * {"": 1, "K": 1e3, "M": 1e6, "B": 1e9}[m.group(2)])


def _parse_age_years(txt: str) -> float:
    m = re.search(r"(\d+)\s*(second|minute|hour|day|week|month|year)", txt)
    if not m:
        return 5.0
    n = int(m.group(1))
    return n * {"second": 0, "minute": 0, "hour": 0, "day": 1 / 365, "week": 7 / 365, "month": 1 / 12, "year": 1}[m.group(2)]


def competition(q: str) -> dict:
    """Top-10 YouTube results: how strong is the existing supply?"""
    key = os.environ.get("YOUTUBE_API_KEY")
    vids = []
    try:
        if key:
            r = S.get("https://www.googleapis.com/youtube/v3/search",
                      params={"part": "snippet", "q": q, "type": "video", "maxResults": 10, "key": key, "regionCode": "US"}, timeout=20)
            r.raise_for_status()
            ids = [i["id"]["videoId"] for i in r.json()["items"]]
            r2 = S.get("https://www.googleapis.com/youtube/v3/videos",
                       params={"part": "statistics,snippet", "id": ",".join(ids), "key": key}, timeout=20)
            r2.raise_for_status()
            now = dt.datetime.now(dt.timezone.utc)
            for v in r2.json()["items"]:
                pub = dt.datetime.fromisoformat(v["snippet"]["publishedAt"].replace("Z", "+00:00"))
                vids.append({"title": v["snippet"]["title"], "views": int(v["statistics"].get("viewCount", 0)),
                             "age_y": (now - pub).days / 365})
        else:
            r = S.get("https://www.youtube.com/results", params={"search_query": q, "hl": "en", "gl": "US"}, timeout=20)
            r.raise_for_status()
            m = re.search(r"var ytInitialData = (\{.*?\});</script>", r.text)
            data = json.loads(m.group(1)) if m else {}
            for vr in _walk(data, "videoRenderer"):
                title = "".join(x.get("text", "") for x in vr.get("title", {}).get("runs", []))
                views = _parse_views(vr.get("viewCountText", {}).get("simpleText", "0"))
                age = _parse_age_years(vr.get("publishedTimeText", {}).get("simpleText", ""))
                vids.append({"title": title, "views": views, "age_y": age})
                if len(vids) >= 10:
                    break
    except Exception as e:  # noqa: BLE001
        log("competition fail", q, e)
        return {"ok": False}
    if not vids:
        return {"ok": False}
    views = [v["views"] for v in vids]
    recent_hits = [v for v in vids if v["age_y"] <= 1.0 and v["views"] >= 100_000]
    on_topic = sum(1 for v in vids if topics.similar(q, v["title"]) >= 0.3)
    return {
        "ok": True,
        "median_views": int(statistics.median(views)),
        "max_views": max(views),
        "recent_100k_hits": len(recent_hits),   # new videos still breaking out = live demand
        "on_topic_results": on_topic,            # how many results answer exactly this
        "top": vids[:3],
    }


def _walk(o, key):
    if isinstance(o, dict):
        for k, v in o.items():
            if k == key:
                yield v
            else:
                yield from _walk(v, key)
    elif isinstance(o, list):
        for v in o:
            yield from _walk(v, key)


# ------------------------------------------------------- kid-curiosity fit
# User rule 2026-12-07: topics a curious 10-year-old would understand and want answered.
KID_WORDS = re.compile(r"\b(dog|cat|animal|dinosaur|shark|whale|bird|bug|ant|spider|snake|pizza|candy|chocolate|ice cream|"
                       r"food|eat|poop|pee|fart|burp|sneeze|sleep|dream|body|eye|brain|bone|blood|teeth|hair|school|"
                       r"toy|lego|balloon|paper|bubble|rainbow|sky|moon|sun|star|planet|space|astronaut|rocket|"
                       r"ocean|volcano|lightning|thunder|snow|rain|ice|fire|water|car|plane|train|bike|jump|fall|"
                       r"fast|big|tiny|biggest|smallest|tallest|heavy|hot|cold|loud)(?:s|es)?\b", re.I)
JARGON = re.compile(r"\b(quantum|entropy|thermodynamic|relativistic|eigen|tensor|lagrangian|hamiltonian|"
                    r"spectroscopy|isotope|enzyme|polymer|derivative|integral|algorithm|semiconductor|"
                    r"photon|neutrino|boson|fermion|mitochondria|catalyst)\b", re.I)
ADULT = re.compile(r"\b(alcohol|beer|wine|drunk|drug|weed|cigarette|vape|gambl|casino|tax|mortgage|salary|"
                   r"dating|pregnan|period|kill|death|die|dead|murder|gore|hump|mate|mating|naked|butt)\b", re.I)


# Quality gate: autocomplete is full of fragments, tutorials, song/game titles.
THINGS = re.compile(r"\b(dog|cat|animal|dinosaur|shark|whale|bird|bug|ant|spider|snake|bee|fish|octopus|elephant|giraffe|"
                    r"pizza|candy|chocolate|ice cream|popcorn|food|poop|pee|fart|burp|sneeze|hiccup|yawn|sleep|dream|"
                    r"body|eye|brain|bone|blood|teeth|tooth|hair|skin|heart|stomach|nose|ear|"
                    r"toy|lego|balloon|paper|bubble|rainbow|sky|cloud|moon|sun|star|planet|earth|space|astronaut|"
                    r"rocket|ocean|sea|volcano|lightning|thunder|snow|rain|ice|fire|water|wind|tornado|"
                    r"car|plane|train|bike|elevator|magnet|battery|electricity|energy|light|sound|gravity|"
                    r"air|metal|glass|salt|sugar|soap|mirror|microwave|fridge|tree|plant|flower|leaf|"
                    r"atom|black hole|galaxy|mountain|desert|cave|river|human|people|baby|kid)(?:s|es)?\b", re.I)
NOT_QUESTION = re.compile(r"(?i)(^how to\b|\b(i|i'm|i'll|me|my|u|ur)\b|\byou are\b|\bare you\b|\b(hood|token|raid)\b|\b(filter|song|lyrics|remix|"
                          r"episode|season|game|granny|roblox|minecraft|fortnite|anime|one piece|meme|tiktok|"
                          r"prank|asmr|movie|trailer|recipe|review|unboxing|vs\b))")
DANGLING = {"it", "is", "are", "the", "a", "an", "of", "with", "to", "and", "or", "for", "in", "on", "be", "can"}
STOP = {"how", "why", "what", "is", "are", "the", "a", "an", "of", "do", "does", "to", "in", "it"}


def quality_ok(q: str) -> tuple[bool, str]:
    """Reject queries that are not a real, complete curiosity question about a concrete thing."""
    w = re.findall(r"[a-z']+", q.lower())
    content = [x for x in w if x not in STOP]
    if len(content) != len(set(content)):
        return False, "repeated word (autocomplete fragment)"
    if w and w[-1] in DANGLING:
        return False, "dangling ending"
    if NOT_QUESTION.search(q):
        return False, "tutorial / personal / entertainment title"
    if not THINGS.search(q):
        return False, "no concrete thing a kid can picture"
    return True, ""


def kid_fit(q: str) -> float:
    """+ for everyday/kid-world words and short plain questions, − for jargon. Range about −4..+3."""
    words = re.findall(r"[A-Za-z']+", q)
    s = min(2.0, 0.8 * len(KID_WORDS.findall(q)))
    s -= 2.0 * len(JARGON.findall(q))
    if len(words) <= 12:
        s += 0.5
    if words and sum(len(w) > 11 for w in words) / len(words) > 0.15:
        s -= 1.0
    return s


# ---------------------------------------------------------------- scoring
def score(c: dict) -> dict:
    """demand (0-10) - competition (0-10) + bonuses. Transparent on purpose."""
    demand = 0.0
    if c.get("ac_hits"):
        demand += min(4, c["ac_hits"]) + max(0, 3 - c["ac_best_rank"] * 0.4)
    if c.get("reddit_score"):
        demand += min(4, math.log10(1 + c["reddit_score"]) * 1.3)
    if c.get("trend"):
        demand += 2
    demand += 1.0 * (len(c["sources"]) - 1)  # cross-source agreement
    comp = c.get("comp", {})
    competition_pen = 0.0
    if comp.get("ok"):
        # proven demand on YouTube itself
        demand += min(3, math.log10(1 + comp["median_views"]) - 3) if comp["median_views"] > 1000 else 0
        demand += min(2, comp["recent_100k_hits"])
        competition_pen += min(5, comp["on_topic_results"] * 0.6)
        competition_pen += 3 if comp["max_views"] > 10_000_000 else (1.5 if comp["max_views"] > 2_000_000 else 0)
    c["kid_fit"] = round(kid_fit(c["q"]), 2)
    c["demand"] = round(demand, 2)
    c["competition"] = round(competition_pen, 2)
    c["score"] = round(demand - competition_pen + 1.5 * c["kid_fit"], 2)
    return c


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--limit", type=int, default=60, help="how many top candidates get a competition lookup")
    ap.add_argument("--no-competition", action="store_true")
    args = ap.parse_args()

    pool: dict[str, dict] = {}
    for src in (source_autocomplete(), source_reddit(), source_trends()):
        for q, d in src.items():
            if REJECT.search(q) or ADULT.search(q) or not quality_ok(q)[0]:
                continue
            key = q.lower().strip(" ?")
            if key in pool:
                pool[key]["sources"] |= d["sources"]
                for k, v in d.items():
                    if k not in ("q", "sources"):
                        pool[key][k] = max(pool[key].get(k, 0), v) if isinstance(v, (int, float)) else v
            else:
                pool[key] = d

    # dedup against history and within today
    history = [h["q"] for h in topics.load_history()]
    thr = CFG["discovery"]["dedup_jaccard"]
    kept: list[dict] = []
    for c in sorted(pool.values(), key=lambda c: -len(c["sources"])):
        if topics.is_duplicate(c["q"], history, thr) or topics.is_duplicate(c["q"], [k["q"] for k in kept], thr):
            continue
        c["field"], c["format"] = topics.classify(c["q"])
        kept.append(score(c))
    kept.sort(key=lambda c: -c["score"])

    if not args.no_competition:
        for c in kept[: args.limit]:
            c["comp"] = competition(c["q"])
            score(c)
            time.sleep(0.5)
        kept.sort(key=lambda c: -c["score"])

    for c in kept:
        c["sources"] = sorted(c["sources"])
    today = dt.date.today().isoformat()
    out = ROOT / "topics" / "candidates" / f"{today}.json"
    out.parent.mkdir(parents=True, exist_ok=True)
    out.write_text(json.dumps(kept[:200], ensure_ascii=False, indent=1), encoding="utf-8")
    log(f"wrote {out} ({len(kept)} candidates)")
    for c in kept[:15]:
        log(f"{c['score']:6.2f}  [{c['field']}/{c['format']}]  {c['q']}")


if __name__ == "__main__":
    main()
