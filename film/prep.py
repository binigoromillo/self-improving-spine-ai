"""Build everything the film reads from film/cache/ (run once; each part is skipped if it is already there).

    python film/prep.py                 # all parts
    python film/prep.py xr reels        # only some: xr, reels, tissue, papers, conditions
    python film/prep.py --force reels   # rebuild

xr          every real run's X-rays as small 8-bit stacks: cache/xr/<run>.npy (N, 320, 320), and (N, 720, 720)
            stacks <run>_hi.npy for the runs listed under "hi_runs" in config.json
reels       the shots cut from the room recordings (config.json "reels"): cache/reels/<name>.mp4 and <name>.json,
            which holds, per frame, the time in the recording, so scenes.py can pair it with the run's log
tissue      the side-view X-rays of the needle going into tissue, contrast-enhanced and turned so the skin is up
papers      titles of the papers behind the clinical guidelines, read from the literature folders
conditions  the six pictures of the paper's "conditions the agent had to adapt to" figure
"""
import argparse
import datetime
import html
import json
import re
import subprocess
import sys
from multiprocessing import Pool
from pathlib import Path

import numpy as np
import pydicom
from PIL import Image
from scipy import ndimage
from skimage.exposure import equalize_adapthist
from skimage.filters import threshold_otsu

HERE = Path(__file__).resolve().parent
CFG = json.loads((HERE / "config.json").read_text())
ROOT = Path(CFG["data_root"])
CACHE = HERE / "cache"
FPS = 30


def run_dir(key):
    """Folder of a real run, from its key in config.json (e.g. "va_s2_T12")."""
    for iv in CFG["interventions"]:
        for k, run, _ok in iv["runs"]:
            if k == key:
                return ROOT / iv["dir"] / run
    raise KeyError(key)


# ------------------------------------------------------------------------------------------------ X-rays
def attenuation(path):
    d = pydicom.dcmread(path)
    a = d.pixel_array.astype(np.float32)
    if getattr(d, "PhotometricInterpretation", "") == "MONOCHROME1":
        a = a.max() - a
    return -np.log(np.maximum(a, 1.0) / a.max())      # detector signal -> attenuation: bone and metal bright, air dark


def load(path, size):
    a = attenuation(path)
    s = min(a.shape)                                  # centre square
    y, x = (a.shape[0] - s) // 2, (a.shape[1] - s) // 2
    a = np.asarray(Image.fromarray(a[y:y + s, x:x + s]).resize((720, 720), Image.BILINEAR))
    lo, hi = np.percentile(a, 1), np.percentile(a, 99.7)
    thr = threshold_otsu(a)
    air, body = a[a <= thr], a[a > thr]
    if 0.08 < air.size / a.size < 0.8 and air.std() < 0.08 * (hi - lo):   # open beam beside the body (side views):
        lo = np.percentile(body, 0.5) - 0.25 * (hi - np.percentile(body, 0.5))   # window on the body, not on the air
    a = np.clip((a - lo) / max(hi - lo, 1), 0, 1)
    a = 0.55 * a + 0.45 * equalize_adapthist(a, clip_limit=0.012)   # local contrast, so vertebrae read at small sizes
    im = Image.fromarray((np.clip(a, 0, 1) * 255).astype(np.uint8))
    return np.asarray(im.resize((size, size), Image.LANCZOS))


def _xr_one(job):
    iv_dir, key, run, hero, force = job
    files = sorted((ROOT / iv_dir / run / "raw").glob("xray_*.dcm"))
    for suffix, size, want in (("", 320, True), ("_hi", 720, hero)):
        dst = CACHE / "xr" / f"{key}{suffix}.npy"
        if not want or (dst.exists() and not force):
            continue
        frames = []
        for f in files:
            try:
                frames.append(load(f, size))
            except Exception as e:                        # a truncated exposure is skipped, not fatal
                print("  skip", f.name, e, file=sys.stderr)
        np.save(dst, np.stack(frames))
        (CACHE / "xr" / f"{key}{suffix}.json").write_text(json.dumps([int(f.stem.split("_")[1]) for f in files]))
        print(dst.name, len(frames), flush=True)


def xr(force):
    (CACHE / "xr").mkdir(parents=True, exist_ok=True)
    jobs = [(iv["dir"], key, run, key in CFG["hi_runs"], force) for iv in CFG["interventions"] for key, run, _ok in iv["runs"]]
    with Pool(8) as pool:
        pool.map(_xr_one, jobs, chunksize=1)


# ------------------------------------------------------------------------------------------------ reels
def video_start(path):
    """When the recording started (phone clock), as a Unix time: the run logs use the same clock."""
    meta = json.loads(subprocess.check_output(["ffprobe", "-v", "error", "-show_entries", "format_tags=creation_time", "-of", "json", str(path)]))
    return datetime.datetime.fromisoformat(meta["format"]["tags"]["creation_time"].replace("Z", "+00:00")).timestamp()


def procedure(r, start):
    """Pieces for a time-lapse of a whole run: the stretch of recording around every larger ring move and needle
    move in the log, all at one speed chosen so the reel lasts r["procedure"]["seconds"]. On the recordings the ring
    stops about 2 s before `move_LX` is logged (it turns at about 9 deg/s) and the needle moves about 12.5 s before
    `move_needle` is logged."""
    wins = []
    for line in open(run_dir(r["run"]) / "hardware_log.jsonl"):
        e = json.loads(line)
        if not e.get("accepted", True):
            continue
        t = e["t"] - start
        if e["event"] == "move_LX":
            az, el, _roll, x, y = e["request"]
            if max(abs(az), abs(el)) >= 20 or max(abs(x), abs(y)) >= 60:
                d = min(max(max(abs(az), abs(el)) / 9.0, max(abs(x), abs(y)) / 25.0, 2.0), 14.0)
                wins.append((t - 2.5 - d, t - 1.5))
        elif e["event"] == "move_needle":
            rq = e["request"]
            if max(abs(v) for v in rq["T"]) >= 5 or max(abs(v) for v in rq["R"]) >= 2:
                wins.append((t - 13.6, t - 10.6))
    wins = sorted(w for w in wins if w[0] > 0)
    merged = [list(wins[0])]
    for a, b in wins[1:]:
        if a <= merged[-1][1] + 1.0:
            merged[-1][1] = max(merged[-1][1], b)
        else:
            merged.append([a, b])
    speed = sum(b - a for a, b in merged) / r["procedure"]["seconds"]
    print(f"  procedure: {len(merged)} pieces, {sum(b - a for a, b in merged):.0f} s of recording, played x{speed:.1f}", flush=True)
    return [(a, b, speed) for a, b in merged]


def ramp(r, src, enc, w, h):
    """One unbroken stretch of the recording, played with a speed that changes smoothly: slow while something
    moves (r["ramp"]["moves"]: start, end, speed), fast while the agent is thinking. Nothing is cut out."""
    a, b = r["ramp"]["window"]
    src_fps, dt = 30, 0.05
    t = np.arange(a, b, dt)

    def profile(idle):
        s = np.full(t.size, np.log(idle))
        for m0, m1, sp in r["ramp"]["moves"]:                 # log-linear ramps on either side of a move
            k = np.clip(1 - np.maximum(np.maximum(m0 - t, t - m1), 0) / r["ramp"].get("ramp", 6.0), 0, 1)
            k = k * k * (3 - 2 * k)
            s = np.minimum(s, np.log(idle) + k * (np.log(sp) - np.log(idle)))
        return np.exp(s)

    lo, hi = 3.0, 2000.0
    for _ in range(50):                                       # the idle speed that makes the reel the wanted length
        mid = (lo * hi) ** 0.5
        lo, hi = (mid, hi) if (dt / profile(mid)).sum() > r["ramp"]["seconds"] else (lo, mid)
    out_t = np.cumsum(dt / profile(hi))                       # output time at each source time
    times = np.interp(np.arange(0, out_t[-1], 1 / FPS), out_t, t)
    want = np.round((times - a) * src_fps).astype(int)
    vf = "crop={}:{}:{}:{},fps={},scale={}:{}:flags=lanczos".format(*r["crop"], src_fps, w, h)
    dec = subprocess.Popen(["ffmpeg", "-v", "error", "-ss", str(a), "-t", str(b - a), "-i", str(src), "-an", "-vf", vf,
                            "-f", "rawvideo", "-pix_fmt", "rgb24", "-"], stdout=subprocess.PIPE)
    i, k, frame = -1, 0, None
    while k < len(want):
        while i < want[k]:
            nxt = dec.stdout.read(w * h * 3)
            if len(nxt) < w * h * 3:
                break
            frame, i = nxt, i + 1
        enc.stdin.write(frame)
        k += 1
    dec.kill()
    print(f"  ramp: idle speed x{hi:.0f}", flush=True)
    return times.tolist()


def reels(force):
    out = CACHE / "reels"
    out.mkdir(parents=True, exist_ok=True)
    for name, r in CFG["reels"].items():
        dst = out / f"{name}.mp4"
        if dst.exists() and not force:
            continue
        src = Path(CFG["video_root"]) / r["video"]
        w, h = r["size"]
        enc = subprocess.Popen(["ffmpeg", "-v", "error", "-y", "-f", "rawvideo", "-pix_fmt", "rgb24", "-s", f"{w}x{h}", "-r", str(FPS), "-i", "-",
                                "-c:v", "libx264", "-crf", "13", "-preset", "medium", "-pix_fmt", "yuv420p", str(dst)], stdin=subprocess.PIPE)
        times = []
        if "ramp" in r:
            times = ramp(r, src, enc, w, h)
        for a, b, speed in ([] if "ramp" in r else r["segments"] if "segments" in r else procedure(r, video_start(src))):                 # seconds in the recording, and how much faster to play
            vf = "crop={}:{}:{}:{},setpts=PTS/{},fps={},scale={}:{}:flags=lanczos".format(*r["crop"], speed, FPS, w, h)
            if r.get("sharpen"):
                vf += ",unsharp=5:5:0.6"
            raw = subprocess.run(["ffmpeg", "-v", "error", "-ss", str(a), "-t", str(b - a), "-i", str(src), "-an", "-vf", vf,
                                  "-f", "rawvideo", "-pix_fmt", "rgb24", "-"], stdout=subprocess.PIPE, check=True).stdout
            n = len(raw) // (w * h * 3)
            enc.stdin.write(raw[:n * w * h * 3])
            times += [a + i * speed / FPS for i in range(n)]
        enc.stdin.close()
        enc.wait()
        t0 = json.loads(open(run_dir(r["run"]) / "hardware_log.jsonl").readline())["t"] if r.get("run") else 0.0
        (out / f"{name}.json").write_text(json.dumps({"start": video_start(src), "times": times, "run": r.get("run"), "run_start": t0}))
        print(dst.name, f"{len(times) / FPS:.1f} s", flush=True)


# ------------------------------------------------------------------------------------------------ tissue
def tissue(force):
    """Side views of one insertion, high-passed (a side view through the whole trunk has almost no contrast
    otherwise) and transposed so the skin is the top edge and the needle comes straight down, under the camera
    picture of the same needle. Also finds where the needle ends in each view."""
    dst = CACHE / "tissue.npz"
    if dst.exists() and not force:
        return
    t = CFG["tissue"]
    raw = run_dir(t["run"]) / "raw"
    att = [attenuation(raw / f"xray_{i:03d}.dcm") for i in t["xrays"]]
    base = att[0]                                          # before the needle reaches the skin
    change = ndimage.gaussian_filter(att[-1] - base, 2.0)
    body = base > 0.8                                      # open beam is 0; the trunk is 2 and more
    skin = int(np.argmax(body.mean(0) > 0.5))              # first column inside the body (the back is on the left)
    band = np.abs(change[:, skin + 15:skin + 320]).sum(1)
    band[:120] = band[-120:] = 0                           # filter edges
    row = int(np.argmax(ndimage.uniform_filter1d(band, 9)))  # the needle is a horizontal line here
    tips = []
    for a in att:
        prof = ndimage.uniform_filter1d(np.abs(ndimage.gaussian_filter(a - base, 1.5))[row - 4:row + 5, :].max(0), 7)
        thr = 0.35 * np.percentile(np.abs(change[row - 4:row + 5, skin + 10:skin + 200]), 95)
        inside = np.where(prof[skin + 5:skin + 520] > thr)[0]
        if len(inside):                                                      # the needle is one unbroken run from the skin
            gaps = np.where(np.diff(inside) > 30)[0]
            inside = inside[:gaps[0] + 1] if len(gaps) else inside
        tips.append(int(inside.max()) + 5 if len(inside) else 0)             # pixels below the skin
    tips = np.maximum.accumulate(np.array(tips))
    w, h = t["size"]
    half = int(t["span"] / 2)
    depth = int(round(2 * half * h / w))
    y0 = int(np.clip(row - half, 0, base.shape[0] - 2 * half))
    scale = w / (2 * half)                                 # output pixels per X-ray pixel
    px = (row - y0) * scale                                # where the needle crosses the skin, on the top edge
    th = np.radians(t.get("angle", 0.0))                   # lean of the needle in the camera picture, from vertical
    v, u = np.mgrid[0:h, 0:w].astype(np.float32)
    along = -np.sin(th) * (u - px) + np.cos(th) * v        # output pixels below the skin, along the needle
    across = np.cos(th) * (u - px) + np.sin(th) * v
    src = np.stack([y0 + (across + px) / scale, skin + 6 + along / scale])    # (row, column) in the X-ray
    frames = []
    for a in att:
        hp = a - ndimage.gaussian_filter(a, 40)
        c = hp[y0:y0 + 2 * half, skin + 6:skin + 6 + depth]
        lo, hi = np.percentile(c, 1), np.percentile(c, 99.6)
        c = ndimage.map_coordinates(hp, src, order=1, mode="constant", cval=float(lo))
        c = equalize_adapthist(np.clip((c - lo) / (hi - lo), 0, 1), clip_limit=0.008)
        frames.append((c * 255).astype(np.uint8))
    np.savez_compressed(dst, frames=np.stack(frames), tips=(tips - 6) * scale, needle_x=px, along=along.astype(np.float32))
    print("tissue.npz", "needle row", row, "skin column", skin, "tips (px below skin, output scale)", np.round((tips - 6) * scale).tolist(), flush=True)


# ------------------------------------------------------------------------------------------------ papers
def papers(force):
    dst = CACHE / "papers.json"
    if dst.exists() and not force:
        return
    titles, files = set(), 0
    for folder in CFG["literature"]:
        for f in sorted(Path(folder).iterdir()):
            files += f.suffix.lower() in (".xml", ".pdf")
            if f.suffix.lower() == ".xml":
                m = re.search(r"<article-title[^>]*>(.*?)</article-title>", f.read_text(errors="ignore"), re.S)
                if m:
                    t = re.sub(r"\s+", " ", html.unescape(re.sub(r"<[^>]+>", "", m.group(1)))).strip()
                    if 20 < len(t) < 150:
                        titles.add(t)
    shots = CACHE / "papers"                                # the top of each PDF's first page, where the title is
    shots.mkdir(exist_ok=True)
    n = 0
    for folder in CFG["literature"]:
        for f in sorted(Path(folder).glob("*.pdf")):
            tmp = shots / "page"
            if subprocess.run(["pdftoppm", "-f", "1", "-l", "1", "-r", "60", "-png", "-singlefile", str(f), str(tmp)],
                              capture_output=True).returncode:
                continue
            page = Image.open(tmp.with_suffix(".png")).convert("RGB")
            page = page.resize((460, int(page.height * 460 / page.width)), Image.LANCZOS)
            top = page.crop((0, int(0.035 * page.height), 460, int(0.035 * page.height) + 210))
            dark = (np.asarray(top.convert("L")) < 140).mean()
            if dark > 0.012:                                                  # skip blank and cover pages
                top.save(shots / f"{n:03d}.jpg", quality=88)
                n += 1
            tmp.with_suffix(".png").unlink()
    dst.write_text(json.dumps({"files": files, "titles": sorted(titles), "shots": n}, indent=1))
    print("papers.json", files, "files,", len(titles), "titles", flush=True)


# ------------------------------------------------------------------------------------------------ conditions
def conditions(force):
    """The figure is a 3 x 2 grid of pictures with captions; cut out the six pictures."""
    out = CACHE / "conditions"
    if out.exists() and not force:
        return
    out.mkdir(parents=True, exist_ok=True)
    im = Image.open(ROOT / CFG["conditions_figure"]).convert("RGB")
    a = np.asarray(im)
    lab, n = ndimage.label((a < 244).any(-1))
    boxes = [s for s in ndimage.find_objects(lab) if (s[1].stop - s[1].start) > 0.2 * a.shape[1]]
    boxes.sort(key=lambda s: (round(s[1].start / a.shape[1] * 3), s[0].start))      # column a, b, c; top then bottom
    for (col, rowname), s in zip([(c, r) for c in "abc" for r in ("top", "bottom")], boxes):
        im.crop((s[1].start + 2, s[0].start + 2, s[1].stop - 2, s[0].stop - 2)).save(out / f"{col}_{rowname}.png")
    sys.path.insert(0, str(HERE))
    from engine import font, AMBER
    from PIL import ImageDraw
    for spec in CFG.get("condition_labels", []):            # the agent's reading of the levels, written onto its own picture
        src = Image.open(ROOT / spec["src"]).convert("RGB")
        k = 2
        pic = src.resize((src.width * k, src.height * k), Image.LANCZOS)
        d = ImageDraw.Draw(pic)
        for text, x, y, target in spec["labels"]:
            f = font(44 * k, "serif_i" if target else "serif")
            col = (255, 190, 70) if target else (255, 255, 255)
            d.line([(x * k - 34 * k, y * k), (x * k - 8 * k, y * k)], fill=col, width=3 if target else 2)
            d.text((x * k, y * k), text, font=f, fill=col, anchor="lm", stroke_width=6, stroke_fill=(0, 0, 0))
        pic.save(out / spec["out"])
    print("conditions", len(boxes), "pictures", flush=True)


PARTS = {"xr": xr, "reels": reels, "tissue": tissue, "papers": papers, "conditions": conditions}

if __name__ == "__main__":
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("parts", nargs="*", default=list(PARTS))
    ap.add_argument("--force", action="store_true")
    a = ap.parse_args()
    for p in a.parts:
        PARTS[p](a.force)
