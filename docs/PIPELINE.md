# Typemates pipeline: script to approved upload

One Short a day, 40-60 s. Nothing goes public without the user's approval, and the target channel is checked first (this Google account also owns another channel).

## Stages
0. **Lessons first:** before each episode read the project memory file `video-learnings.md`; after each episode add one line per problem, fix or user feedback and apply them to the next one.
1. **Script** `episodes/<id>/episode.yaml`: beats with `voice:` (junie, theo, mara, kai, noor, rex), `say:`, `screen:`, plus `scenario`, `core_message`, `sources`, `facts`. Review with the youtube-agent skill, then `python -m tm.policy episodes/<id>`.
2. **Audio** `python -m tm.produce audio episodes/<id>` (or the `audio-stage` workflow): one voice per character (kokoro, `config/channel.yaml`), `out/timing.json` (start and length of every beat for the animator), `out/narration.wav`, Whisper large-v3 word timing, `out/lines.json` phrase captions, `.srt`.
3. **Picture & Crisp Sitcom Captions (16-bit Pixel Cast)** `python -m tm.pixel_scene episodes/<id>`: renders `out/picture.mp4` (1080x1920, 30 fps) directly in Python from the standardized 6-character 16-bit pixel sprite pack (`assets/pixel_cast/`) + Corner Cup pixel background, with automatic RMS lip-sync (`closed`/`open`), periodic eye-blinks (`blink`), pose switching (`idle`/`talk`/`prop`/`react`), dynamic 1-shot/2-shot/6-cast framing, vector stamps, and full-resolution craft-paper captions (`Fredoka-Bold` + `Outfit-ExtraBold` in `assets/fonts/`). Pass `--silent` if using external HyperFrames captions instead.
4. **Captions (Optional HyperFrames overlay)** only needed if `--silent` was passed to `tm.pixel_scene`: `python3 hf/gen_captions.py out/lines.json cap 1080 1920`, then `npx hyperframes render --format webm` in `cap/` -> `out/captions_hf.webm`.
5. **Assemble** `python -m tm.produce final episodes/<id>`: picture + voices + sound effects (ducked, `tm/sfx.py`) + BGM (ducked), -14 LUFS -> `out/<id>.mp4`, `out/description.txt` (title, description, sources at the bottom).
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
