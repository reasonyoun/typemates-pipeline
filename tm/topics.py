"""Script similarity helper used by the policy gate (repetition check across episodes)."""
from __future__ import annotations

import re

STOP = set("""a an the of to in on for and or is are was were be been do does did if would could should can will it its
this that these those you your we our i me my they them their there here than then so as at by from with into about
just get gets make makes really actually even""".split())


def words(text: str) -> set[str]:
    return {w for w in re.findall(r"[a-z0-9']+", text.lower()) if w not in STOP and len(w) > 2}


def similar(a: str, b: str) -> float:
    """Jaccard similarity on content words (0..1)."""
    wa, wb = words(a), words(b)
    return len(wa & wb) / len(wa | wb) if wa and wb else 0.0
