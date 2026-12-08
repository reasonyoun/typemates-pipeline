# Dot scene (B rig) for an episode

Builds the silent `picture.mp4` (1080x1920, 30 fps) from the pixel cast rig, a pixelized Gemini background and `timing.json`.

1. `facekit.py`: face combos (eyes x mouth) drawn on the full-resolution body textures.
2. `render.py` (`CHAR=<name>`, bpy): pose clips with head/spine fixed, plus a rest render of every face combo.
3. `px.py`: pixelize with each character's rest palette and cut the face patches.
4. `qa_assets.py`: **required before rendering.** Fails if a limb touches the canvas edge (clipped hand), if a hand point is missing, or if a joint passes its limit. Writes arm zoom sheets to look at.
5. `picture.py` (`E=<episode out dir>`): one camera per beat, lip sync from the voice, stamps. Fails if a stamp overlaps a face.
6. `python -m tm.qa picture.mp4 <dir> <audio s>`: look at every sheet (arms, hands, faces, props) before handing off.

Paths inside the scripts point at the cloud working folders; adjust them per environment.
