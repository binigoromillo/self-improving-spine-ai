"""Render the film.

    python film/prep.py                      # once: X-rays, shots from the room recordings, paper titles
    python film/render3d.py                  # once: the two 3D sequences
    python film/build.py                     # film/out/film.mp4 (1920x1080, 30 fps, with music)
    python film/build.py --only rollouts     # one scene, to film/out/scene_rollouts.mp4
    python film/build.py --stills            # one frame per scene, to film/out/stills/
    python film/build.py --music track.mp3   # use your own (licensed) track instead of the generated one
"""
import argparse
import subprocess
import sys
import time
from pathlib import Path

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE))

import music                                 # noqa: E402
from engine import FPS, H, W                 # noqa: E402
from scenes import EXTRAS, SCENES                    # noqa: E402

OUT = HERE / "out"


def encoder(path):
    return subprocess.Popen(["ffmpeg", "-v", "error", "-y", "-f", "rawvideo", "-pix_fmt", "rgb24", "-s", f"{W}x{H}", "-r", str(FPS), "-i", "-",
                             "-c:v", "libx264", "-crf", "16", "-preset", "slow", "-pix_fmt", "yuv420p", "-movflags", "+faststart", str(path)],
                            stdin=subprocess.PIPE)


def main():
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--only", nargs="*", help="scene names to render (see scenes.py)")
    ap.add_argument("--stills", action="store_true", help="write one frame per scene instead of a video")
    ap.add_argument("--at", type=float, default=0.8, help="with --stills: where in each scene, 0..1")
    ap.add_argument("--music", type=Path, help="audio file to use instead of the generated track")
    ap.add_argument("--no-music", action="store_true")
    a = ap.parse_args()
    OUT.mkdir(exist_ok=True)
    scenes = [s for s in SCENES + EXTRAS if (s.name in a.only if a.only else s in SCENES)]
    if a.stills:
        (OUT / "stills").mkdir(exist_ok=True)
        for i, s in enumerate(scenes):
            s.setup()
            n = int(s.dur * a.at * FPS)
            for j in range(n):                          # footage readers only move forwards
                if any(hasattr(v, "get") for v in vars(s).values()) or j == n - 1:
                    img = s.frame(j / FPS)
            img.save(OUT / "stills" / f"{i:02d}_{s.name}.png")
            s.close()
            print(s.name)
        return
    silent = OUT / ("film_silent.mp4" if not a.only else "scene_" + "_".join(a.only) + ".mp4")
    enc = encoder(silent)
    t0 = time.time()
    for s in scenes:
        s.setup()
        for j in range(int(round(s.dur * FPS))):
            enc.stdin.write(s.frame(j / FPS).tobytes())
        s.close()
        print(f"{s.name:12s} {s.dur:4.1f} s   ({time.time() - t0:.0f} s elapsed)", flush=True)
    enc.stdin.close()
    enc.wait()
    if a.only or a.no_music:
        print(silent)
        return
    track = a.music or music.write(OUT / "music.wav", [(s.name, s.dur) for s in scenes])
    total = sum(s.dur for s in scenes)
    final = OUT / "film.mp4"
    subprocess.run(["ffmpeg", "-v", "error", "-y", "-i", str(silent), "-i", str(track), "-t", f"{total:.3f}",
                    "-af", f"loudnorm=I=-15:TP=-1.5:LRA=11,afade=t=out:st={total - 2.5:.2f}:d=2.5",
                    "-c:v", "copy", "-c:a", "aac", "-b:a", "224k", "-movflags", "+faststart", str(final)], check=True)
    print(final)


if __name__ == "__main__":
    main()
