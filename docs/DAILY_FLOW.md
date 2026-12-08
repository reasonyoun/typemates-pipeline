# Typemates daily flow (Shorts, one per day, upload only after user approval)
1. Prep: project memory, `git pull`, `docs/STYLE.md`, `ff/policy.py`, recent `episodes/*/episode.yaml` (avoid overlap; rotate the 5 structures, never the same twice in a row).
2. Topic: a Korean-style type-culture situation for the fixed 6-person cast (see STYLE.md).
3. Script: `episodes/<id>/episode.yaml` (beats with `voice:` + `screen:`, sources, facts, core_message). Review with the youtube-agent skill first, then `python -m ff.policy episodes/<id>`.
4. Voices: per-character kokoro voices (`tts.kokoro.cast_voices`), `ff/narrate.py`; captions via Whisper large-v3 word timing -> HyperFrames phrase captions (`hf/gen_captions.py`).
5. Picture: cast rendered in Blender on the PC from a copy of `typemates_cast_v1.blend` (never edit the original). Background render, check after 30 min then every 45-60 min.
6. Assemble with ffmpeg (-14 LUFS, sfx from `ff/sfx.py`), check with ffprobe + contact sheet + policy checklist.
7. Report to the user with video, title, description, sources. Upload and publish only after approval; confirm the current channel is Typemates first.
