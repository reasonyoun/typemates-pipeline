"""Topic bookkeeping shared by discovery and scheduling.

- classify(): field + format tags (keyword heuristic; good enough to enforce
  "same day = different field and different format").
- similar(): Jaccard similarity on content words, used for dedup against
  everything already produced or scheduled (topics/history.jsonl).
"""
from __future__ import annotations

import json
import re
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
HISTORY = ROOT / "topics" / "history.jsonl"

STOP = set("""a an the of to in on for and or is are was were be been do does did why how what
when where which who whom whose if would could should can will it its this that these those
you your we our i me my they them their there here than then so as at by from with into
about much many long far fast hot cold big small happen happens really actually ever even
just get gets make makes possible""".split())

FIELDS = {
    "thermodynamics": ["heat", "hot", "cold", "fridge", "freez", "boil", "temperature", "ice", "melt", "cool", "warm", "steam"],
    "electromagnetism": ["microwave", "electric", "magnet", "lightning", "battery", "wifi", "radio", "light", "laser", "phone signal"],
    "mechanics": ["fall", "drop", "speed", "fast", "jump", "throw", "car", "traffic", "brake", "bullet", "crash", "spin", "gravity", "orbit"],
    "materials": ["build", "building", "skyscraper", "steel", "concrete", "glass", "bridge", "break", "strong", "window", "paper"],
    "biology": ["body", "human", "brain", "eat", "sleep", "blood", "animal", "cell", "breath", "heart", "muscle", "bike", "pedal"],
    "astronomy": ["moon", "sun", "planet", "star", "space", "mars", "galaxy", "black hole", "asteroid", "earth"],
    "chemistry": ["chemical", "acid", "burn", "fire", "rust", "react", "oxygen", "explode", "soap"],
    "math": ["fold", "double", "probability", "odds", "number", "infinite", "chess", "grains", "exponential"],
    "earth_science": ["ocean", "volcano", "earthquake", "weather", "rain", "cloud", "wind", "dig", "core", "sea"],
    "energy": ["power", "energy", "electricity bill", "kwh", "watt", "solar", "fuel", "gas", "nuclear"],
}

FORMATS = [
    ("what_if", r"\b(what if|what happens if|what would happen)\b"),
    ("how_many", r"\bhow many\b"),
    ("cost", r"\b(cost|price|bill|how much money|dollars?)\b"),
    ("limit", r"\b(how (tall|high|deep|big|small|far) can|maximum|limit|biggest possible)\b"),
    ("how_long", r"\bhow long\b"),
    ("compare", r"\b( vs |versus|or|compared|than)\b"),
    ("myth", r"\b(really|actually|myth|true that|is it true)\b"),
    ("why", r"\bwhy\b"),
    ("number", r"\bhow (much|hot|fast|heavy|far|loud)\b"),
]


def words(text: str) -> set[str]:
    toks = re.findall(r"[a-z0-9]+", text.lower())
    return {t.rstrip("s") for t in toks if t not in STOP and len(t) > 2}


def similar(a: str, b: str) -> float:
    wa, wb = words(a), words(b)
    if not wa or not wb:
        return 0.0
    return len(wa & wb) / len(wa | wb)


def classify(text: str) -> tuple[str, str]:
    t = text.lower()
    best, best_hits = "general", 0
    for field, keys in FIELDS.items():
        hits = sum(1 for k in keys if k in t)
        if hits > best_hits:
            best, best_hits = field, hits
    fmt = "explain"
    for name, pat in FORMATS:
        if re.search(pat, t):
            fmt = name
            break
    return best, fmt


def load_history() -> list[dict]:
    if not HISTORY.exists():
        return []
    return [json.loads(l) for l in HISTORY.read_text(encoding="utf-8").splitlines() if l.strip()]


def append_history(rows: list[dict]) -> None:
    HISTORY.parent.mkdir(parents=True, exist_ok=True)
    with HISTORY.open("a", encoding="utf-8") as f:
        for r in rows:
            f.write(json.dumps(r, ensure_ascii=False) + "\n")


def is_duplicate(q: str, against: list[str], threshold: float) -> bool:
    return any(similar(q, h) >= threshold for h in against)
