# Typemates — script & screen rules

Audience: English-speaking teens/young adults who like personality-type humor. Korean-style daily life (dating, group chats, office dinners, roommates) explained through a fixed sitcom cast.

## Cast (fixed 6) — tendencies, never verdicts
Junie (ENFP, just moved from Seoul, brings Korean type culture) · Theo (INTP, evidence-seeking skeptic) · Mara (ESTJ) · Kai (ISFP) · Noor (INFJ, owns café "Corner Cup", mediator) · Rex (ESTP, Theo's childhood friend, spills secrets). Mara×Kai roommates; Junie×Theo slow-burn. Other 10 types = guests.
- Types are *tendencies*. No type is the one-sided villain; every character is right about something.
- No MBTI / 16Personalities trademarks or characters in channel name, logo, art. Titles/tags use type codes only; "MBTI" only in explanatory context.

## Shorts structure — rotate, never the same twice in a row
1. Couple episode  2. Group-chat episode  3. Four-temperament episode  4. One-type POV mini drama  5. "Is this actually true?" episode
Each episode gets its own question, development and ending. Same template with swapped topic = forbidden (YPP repetition risk).

## Retention rules
1. Hook in 0–3 s: situation + conflict in the first line (≤14 words).
2. One core message per Short (`core_message:` ≤20 words), 40–60 s.
3. Captions by phrase/sentence on a colored box, max 4 words per line; no word-by-word flicker.
4. Every beat ≤18 spoken words; each beat a new camera angle or move.
5. Description: 1–2 short story lines (≤450 chars), sources at the bottom. Young, hip tone OK; facts and sources stay accurate.

## Policy (always first)
- Original dialogue and animation only: no slideshow, no narration-over-stills, no clip compilations, no reused endings.
- No realistic AI people or real-person likeness. Characters are our own anime-3D cast.
- ≥3 sources when a factual claim about type research is made; flag folk-psychology as "tendency".
- Review the script with the youtube-agent skill, then `python -m tm.policy`, before rendering.

## Type visibility rule (user 2026-12-15: "왜 mbti 관련 내용이 없어?")
Every episode must make the personality types visible: speaker pills show "NAME · TYPE" (hf/gen_captions.py TYPE map), the description spells out which type reacted how (tendencies, not verdicts), and the thumbnail carries the type codes. Script review: at least two beats must be a clearly type-driven reaction.
