# Daily automation plan (draft, 2026-12-08)

Goal: one Short per day from topic research to "ready for approval", with every public step still approved by the user.

## Topics: invented every day, not a fixed list
The user's examples are templates to learn from, not a rotation: "how a type acts in a situation", "what if the whole world were one type" (needs Blender crowds and extra characters), "how two types get along". Each day research finds new topics and new topic frames like these.
- **Sources are many, none is the template:** web search, news and communities, Korean type culture, and several personality-type channels in Korean and English. `docs/TOPIC_PATTERNS.md` collects the frames found so far, one channel is just one input; add new frames from every research round.
- **Where to look:** web search (news, communities, trends), Korean type culture, and other personality-type channels. Type system = the 16 types as described by 16Personalities. Other channels are format references only: no copied scenes, lines, layouts or characters.
- **Out of bounds:** no 16Personalities (or MBTI) trademark, logo or characters in the channel name or art; types are tendencies, never verdicts; no one-sided villain types.
- **Selection:** 3 candidates per day, each with hook line, the new angle, and sources; choose one by hook strength and difference from recent episodes. Rotate the five Shorts structures (never the same twice in a row) and check `topics/history` for repeats.
- **Memory:** record what worked in `video-learnings.md`.

## Daily chain
| # | Step | Where it runs | Output |
|---|---|---|---|
| 1 | Topic research (web, Korean type culture, other type channels for format only; 3+ sources) | scheduled cloud task | 3 candidates with hook lines |
| 2 | Pick one + script draft | Claude | `episodes/<id>/episode.yaml` |
| 3 | youtube-agent review, `python -m tm.policy` | Claude | passed script |
| 4 | Assets: backgrounds/props (Gemini via Aside), crowds and extra characters (Blender, cloud bpy), cast scene (dot rig) | Aside + cloud | `picture.mp4`, 1080x1920 |
| 5 | Voices, WhisperX timing, captions + cards, earshot SFX, Openverse BGM, assemble | Actions (`whisperx-words`, `bgm-fetch`) + cloud (`tm.produce`) | `<id>.mp4`, srt, description |
| 6 | QA: ffprobe, contact sheet, policy checklist, lessons file | cloud | report |
| 7 | Approval request (video, title, description, sources) | project chat + HQ mailbox | user decides |
| 8 | Upload after approval (private first, then publish in Studio) | `tm.upload` once YouTube secrets exist | video id |

## Needs the user
- YouTube upload credentials (Google OAuth) are not set up; today upload is manual in Studio. Setup follows `docs/YOUTUBE_UPLOAD.md` and picks the Typemates channel.
- Approval of every upload (kept).
- Gemini quota resets when the limit is reached; fallback is Blender-only backgrounds.

## Not automated on purpose
Publishing, channel settings, payments, YPP.
