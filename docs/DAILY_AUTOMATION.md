# Daily automation plan (draft, 2026-12-08)

Goal: one Short per day from topic research to "ready for approval", with every public step still approved by the user.

## Series (topic types the user named)
1. **Type behaviour**: "How an ISTP acts when ..." (cast sitcom, one situation).
2. **What if the world ...**: "What if everyone were ISTP?", "A country of only ISTPs goes to war" (needs Blender crowds and extra characters).
3. **Love / friendship**: how two types get along (couple structure).
Rotate the five Shorts structures; never the same structure twice in a row; check against `topics/history` before choosing.

## Daily chain
| # | Step | Where it runs | Output |
|---|---|---|---|
| 1 | Topic research (trends, Korean type culture, real reports; 3+ sources) | scheduled cloud task | 3 candidates with hook lines |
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
