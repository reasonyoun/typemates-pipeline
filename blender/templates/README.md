# Blender work rules (HQ order 2026-12-07 17:40)

1. Drive Blender only with bpy scripts (`blender -b -P script.py`), never by clicking or screenshots.
2. Shared paper-diorama stage = `paper_stage.blend` (built by `build_paper_stage.py`). A shot is a small JSON
   spec (colours, camera preset + move, sign text, kids, props script) rendered by `shot.py`.
   In `episode.yaml` set `blender: shot_xxx.json` on a beat (file in `episodes/<id>/blender/`).
   The stage only holds what every shot shares; each episode still writes its own props script so
   episodes don't become one template with the topic swapped.
3. Render in the background: `blender -b blender/templates/paper_stage.blend -P blender/templates/shot.py -- OUT W H FRAMES BLENDER_EEVEE spec.json`.
   Check first with a few frames: `FF_PREVIEW="1,45,90" FF_SAMPLES=16 ...` then the full render.
4. Direction (framing, tone, staging) is decided by the main session; running scripts, renders and file
   tidying go to a Sonnet subagent that returns a short summary.

Camera presets: CAM_wide, CAM_mid, CAM_close, CAM_top. Moves: push, pull, pan, rise, static.
Rebuild the stage after editing `build_paper_stage.py` or `paper3d.py` materials.
