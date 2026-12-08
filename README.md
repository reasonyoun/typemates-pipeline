# Typemates — production pipeline
Forked from the Fermi's Fault pipeline. Channel config: `config/channel.yaml`; rules: `docs/STYLE.md`; daily flow: `docs/DAILY_FLOW.md`.
Never commit voice references, keys, tokens or personal data (use Actions Secrets).

Status: `ff/produce.py` and `.github/workflows/render.yml` still carry the old Actions render path (paper stage/Manim removed). Typemates renders its cast in PC Blender; produce.py is being reworked for that.
