"""Video QA gate: python -m tm.qa <video.mp4> <out_dir> [audio_seconds]
1) duration vs audio, 2) frozen/black frames, 3) sudden pixel jumps (limb pops, warps),
4) timestamped contact sheets (every 0.5s, 5x4 per sheet, crop-friendly) for a human/Claude visual pass on
arms, hands, faces, clipping through furniture (the usual AI artifacts). Writes qa_report.md."""
import json, subprocess, sys
from pathlib import Path

v, out = Path(sys.argv[1]), Path(sys.argv[2]); out.mkdir(parents=True, exist_ok=True)
aud = float(sys.argv[3]) if len(sys.argv) > 3 else None
dur = float(subprocess.check_output(["ffprobe", "-v", "error", "-show_entries", "format=duration", "-of", "csv=p=0", v]))
rep = [f"# QA {v.name}", f"duration {dur:.2f}s" + (f" (audio {aud:.2f}s, diff {dur-aud:+.2f}s)" if aud else "")]
if aud and abs(dur - aud) > 0.5: rep.append("FAIL: video/audio length mismatch")
# scene jumps / freezes via ffmpeg filters
log = subprocess.run(["ffmpeg", "-i", v, "-vf", "freezedetect=n=-60dB:d=2,blackdetect=d=0.3,select='gt(scene,0.18)',showinfo", "-an", "-f", "null", "-"],
                     capture_output=True, text=True).stderr
for l in log.splitlines():
    if "freeze_start" in l or "black_start" in l: rep.append("WARN " + l.split("]")[-1].strip())
jumps = [l.split("pts_time:")[1].split()[0] for l in log.splitlines() if "pts_time:" in l and "showinfo" in l]
rep.append(f"sudden visual jumps (scene>0.18) at: {', '.join(jumps[:40]) or 'none'}  (expected only at cuts; others = pops/warps -> inspect)")
# contact sheets every 0.5s, with timestamps
n = int(dur / 0.5)
for k in range(0, n, 20):
    subprocess.run(["ffmpeg", "-y", "-loglevel", "error", "-ss", str(k * 0.5), "-t", "10", "-i", v, "-vf",
                    "fps=2,scale=216:-1,drawtext=text='%{pts\\:hms}':x=4:y=4:fontcolor=white:box=1:boxcolor=black@0.6:fontsize=16,tile=5x4",
                    "-frames:v", "1", out / f"sheet_{k*0.5:05.1f}.png"], check=False)
rep.append("VISUAL CHECKLIST (view every sheet; zoom suspicious frames): arms/hands bend or detach, extra/missing limbs, face drift or misaligned eyes/mouth, "
           "body clipping through table/chair, stamp/card covering a face, text overlap, character pop-in/out, mouth not moving while talking.")
(out / "qa_report.md").write_text("\n".join(rep), encoding="utf-8"); print("\n".join(rep))
