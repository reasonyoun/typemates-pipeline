# Typemates pipeline: script to approved upload

One Short a day, 40-60 s. Nothing goes public without the user's approval, and the target channel is checked first (this Google account also owns another channel).

## Stages
0. **Lessons first:** before each episode read the project memory file `video-learnings.md`; after each episode add one line per problem, fix or user feedback and apply them to the next one.
1. **Script** `episodes/<id>/episode.yaml`: beats with `voice:` (junie, theo, mara, kai, noor, rex), `say:`, `screen:`, plus `scenario`, `core_message`, `sources`, `facts`. Review with the youtube-agent skill, then `python -m tm.policy episodes/<id>`.
2. **Audio** `python -m tm.produce audio episodes/<id>` (or the `audio-stage` workflow): one voice per character (kokoro, `config/channel.yaml`), `out/timing.json` (start and length of every beat for the animator), `out/narration.wav`, Whisper large-v3 word timing, `out/lines.json` phrase captions, `.srt`.
3. **Picture** on the PC in Blender, from a *copy* of `typemates_cast_v1.blend`: one camera cut per beat using `timing.json` and each beat's `screen:` note; render a silent `out/picture.mp4` (1080x1920, 30 fps) in the background.
4. **Captions** `python3 hf/gen_captions.py out/lines.json cap 1080 1920`, then `npx hyperframes render --format webm` in `cap/` -> `out/captions_hf.webm` (transparent, pixel game dialogue boxes; the script copies the Jersey 10 font into `cap/`).
5. **Assemble** `python -m tm.produce final episodes/<id>`: picture + voices + sound effects (ducked, `tm/sfx.py`), captions overlay, -14 LUFS -> `out/<id>.mp4`, `out/description.txt` (title, description, sources at the bottom).
6. **Check** ffprobe (length, 1080x1920, audio), a few contact-sheet frames, policy checklist (original dialogue and animation, no slideshow, no realistic people, types as tendencies).
7. **Approval** report video, title, description, sources to the user. After approval upload privately (`python -m tm.upload episodes/<id> --privacy private`, `docs/YOUTUBE_UPLOAD.md`) and publish from Studio after confirming the Typemates channel.

## Rules for every episode
- Rotate the five structures (couple, group chat, four temperaments, one-type POV, "is this real?"); never the same twice in a row; a new episode gets its own question, development and ending.
- Fact cards show source and year; no real brand logos; no clips from other channels.

## After every episode
Add a short retrospective (what worked, what broke, what the user said) to `video-learnings.md`, and fold repeated lessons into this file and `docs/STYLE.md`.

## QA gate (user 2026-12-08: "AI 특유 오류는 스스로 잡아라")
`produce final` ends by running `tm.qa` (length vs audio, freezes, sudden jumps, 0.5s contact sheets in out/qa/).
Rule: view EVERY sheet and zoom on suspicious frames (arms/hands, faces, clipping, overlapping stamps/cards) BEFORE reporting.
Also run `python -m tm.qa <picture.mp4> <dir>` on the silent scene as soon as the dot thread delivers it, and send fixes back.
