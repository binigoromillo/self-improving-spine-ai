"""The film's scenes. Each scene has a duration and draws one frame for a time t (seconds from its start).

Scene order and lengths are in SCENES at the bottom; build.py renders them in that order. Everything a scene
shows comes from film/cache/ (see prep.py and render3d.py) or from the site's assets.
"""
import difflib
import json
from pathlib import Path

import numpy as np
from PIL import Image, ImageDraw

from engine import (AMBER, BG, CYAN, DIM, FG, FPS, GREEN, H, INK, LINE, PANEL, RED, W, WHITE, Clip, background, badge, clamp,
                    cover, ease_back, ease_io, ease_out, fade_to, fit, font, lerp, measure, mix, panel, paste, put, ramp,
                    rule, shade, tag, title, wrap)

HERE = Path(__file__).resolve().parent
SITE = HERE.parent
CFG = json.loads((HERE / "config.json").read_text())
ROOT = Path(CFG["data_root"])
CACHE = HERE / "cache"
MX = 96                                   # left margin of titles


def runs():
    """Every real roll-out, in the site's order: (key, intervention, succeeded)."""
    return [(key, iv, bool(ok)) for iv in CFG["interventions"] for key, _run, ok in iv["runs"]]


def run_dir(key):
    for iv in CFG["interventions"]:
        for k, run, _ok in iv["runs"]:
            if k == key:
                return ROOT / iv["dir"] / run
    raise KeyError(key)


def log_events(key, start):
    """The robot and imaging commands of one real run: [{"t": seconds in the recording, "kind", "text", ...}]."""
    out, pose = [], {}
    for line in open(run_dir(key) / "hardware_log.jsonl"):
        e = json.loads(line)
        t = e["t"] - start
        if e["event"] == "pose":
            pose = e.get("api", pose)
        if not e.get("accepted", True):
            continue
        if e["event"] == "capture_xray":
            out.append({"t": t, "kind": "x", "text": "xray = loopx.capture_xray()", "index": e["index"], "pose": dict(pose)})
        elif e["event"] == "move_needle":
            rq = e.get("request", {})
            args = [f"{k}=({v[0]:.1f}, {v[1]:.1f}, {v[2]:.1f})" for k in ("T", "R") for v in [rq.get(k, [0, 0, 0])] if max(abs(c) for c in v) > 0.05]
            out.append({"t": t, "kind": "n", "text": f"ur5.move_needle({', '.join(args)})"})
        elif e["event"] == "move_LX":
            g = e.get("request", [])                      # [azimuth, elevation, roll, x, y] changes
            g = zip(("delta_azimuth", "delta_elevation", "delta_roll", "delta_x", "delta_y"), g) if isinstance(g, list) else g.items()
            arg = ", ".join(f"{k}={v:+.1f}" for k, v in g if isinstance(v, (int, float)) and abs(v) > 0.05)
            out.append({"t": t, "kind": "g", "text": f"loopx.move_LX({arg})"})
    return out


class Reel:
    """A shot cut from a room recording (prep.py), with the recording time of every frame and the run's log."""

    def __init__(self, name):
        r = CFG["reels"][name]
        meta = json.loads((CACHE / "reels" / f"{name}.json").read_text())
        self.times = np.array(meta["times"])
        self.n = len(self.times)
        self.clip = Clip(CACHE / "reels" / f"{name}.mp4", size=tuple(r["size"]))
        cuts = [0] + [i + 1 for i in np.where(np.abs(np.diff(self.times)) > 4.0)[0]] + [self.n]
        self.segs = list(zip(cuts[:-1], cuts[1:]))        # frame ranges of the shot's pieces
        self.events = log_events(r["run"], meta["start"]) if r.get("run") else []

    def get(self, i):
        return self.clip.get(int(clamp(i, 0, self.n - 1)))

    def seg(self, i):
        """(piece number, 0..1 through that piece) for frame i."""
        i = int(clamp(i, 0, self.n - 1))
        for j, (a, b) in enumerate(self.segs):
            if i < b:
                return j, (i - a) / max(b - a - 1, 1)
        return len(self.segs) - 1, 1.0

    def close(self):
        self.clip.close()


class Scene:
    dur = 4.0
    name = ""

    def setup(self):
        pass

    def close(self):
        for v in vars(self).values():
            if isinstance(v, (Clip, Reel)):
                v.close()


def chip(img, text, xy, t=9.0, t0=0.0, colour=FG, size=19):
    """A small label in capitals on a white tab, for use on top of pictures."""
    k = ease_out(ramp(t, t0, 0.5))
    if k <= 0.01:
        return
    w = int(font(size, "mono_m").getlength(text.upper()) + 0.14 * size * len(text)) + 26
    paste(img, Image.new("RGBA", (w, size + 20), WHITE + (235,)), xy, k)
    tag(img, text, (xy[0] + 13, xy[1] + 8), colour=colour, size=size, opacity=k)


def lower(img, lines, t, size=112, t0=0.35, shade_h=600, out=None, width=W):
    """A title in the lower left of the frame, over footage (`width`: how much of the frame the footage covers)."""
    shade(img, shade_h, width=width)
    y = H - 104 - len(lines) * size * 1.02
    rule(img, (MX, y - 26), 132, t, t0)
    title(img, lines, (MX, y), size, t, t0 + 0.1, out=out)


# ------------------------------------------------------------------------------------------------ 1. opening
class Open(Scene):
    """Real interventional autonomy: one unbroken stretch of the room recording of a transpedicular run, played as
    a time-lapse that slows down whenever a robot moves, beside the X-ray the agent is working from and its commands."""
    name = "open"

    def __init__(self):
        self.dur = len(json.loads((CACHE / "reels" / "open.json").read_text())["times"]) / FPS

    def setup(self):
        self.reel = Reel("open")
        meta = json.loads((CACHE / "reels" / "open.json").read_text())
        self.clock = self.reel.times + meta["start"] - meta["run_start"]
        self.xr = np.load(CACHE / "xr" / f"{CFG['reels']['open']['run']}_hi.npy")
        ev = self.reel.events
        self.shots = [e for e in ev if e["kind"] == "x"]
        self.shown = []                                   # per frame: (events so far, frame at which each appeared)
        seen = {}
        for i, tt in enumerate(self.reel.times):
            for q, e in enumerate(ev):
                if e["t"] <= tt and q not in seen:
                    seen[q] = i
        self.seen = seen
        self.ev = ev

    def frame(self, t):
        img = background().copy()
        i = int(clamp(t * FPS, 0, self.reel.n - 1))
        tt = self.reel.times[i]
        img.paste(self.reel.get(i), (0, 0))
        chip(img, "Autonomous needle placement  ·  human specimen, ex vivo", (MX - 13, 44), t, 0.2)
        x0 = 1170
        rule(img, (x0, 70), 132, t, 0.3)
        title(img, [[("Real interventional", "")], [("autonomy", "i")]], (x0, 90), 82, t, 0.4)
        # the working view: the agent's latest X-ray
        past = [e for e in self.shots if e["t"] <= tt] or self.shots[:1]
        cur = past[-1]
        x = self.xr[cur["index"] - 1].astype(np.float32)
        age = (i - self.seen.get(self.ev.index(cur), -99)) / FPS
        if len(past) > 1 and age < 0.3:
            x = lerp(self.xr[past[-2]["index"] - 1].astype(np.float32), x, age / 0.3)
        box = (x0, 330, 440, 440)
        panel(img, np.stack([x.astype(np.uint8)] * 3, -1), box, caption="Working view", note=f"X-ray {cur['index']:02d}")
        if age < 0.5:
            ImageDraw.Draw(img).rectangle([box[0], box[1], box[0] + box[2] - 1, box[1] + box[3] - 1], outline=mix(AMBER, LINE, age / 0.5), width=3)
        c = self.clock[i]
        sx = x0 + 476
        tag(img, "run time", (sx, 334), colour=DIM, size=17)
        put(img, f"{int(c // 60):02d}:{int(c % 60):02d}", (sx, 356), 58, "serif", colour=FG)
        tag(img, "ring azimuth", (sx, 462), colour=DIM, size=17)
        put(img, f"{cur['pose'].get('azimuth', 0.0):+.0f}°", (sx, 484), 58, "serif", colour=FG)
        speed = (self.reel.times[min(i + 1, self.reel.n - 1)] - self.reel.times[max(i - 1, 0)]) * FPS / 2
        tag(img, "time-lapse", (sx, 590), colour=DIM, size=17)
        put(img, f"×{speed:.0f}", (sx, 612), 58, "serif_i", colour=AMBER)
        # the commands
        cb = (x0, 836, 654, 196)
        panel(img, PANEL, cb, caption="Agent commands", marks=None)
        rows = [(e, (i - self.seen[q]) / FPS) for q, e in enumerate(self.ev) if q in self.seen and self.seen[q] <= i][-4:]
        for q, (l, age) in enumerate(rows):
            last = q == len(rows) - 1
            txt = l["text"][:46]
            if age < 0.3:
                txt = txt[:max(int(len(txt) * age / 0.3), 1)] + "▌"
            col = {"x": CYAN, "n": AMBER, "g": FG}[l["kind"]] if last else DIM
            put(img, "›" if last else " ", (cb[0] + 16, cb[1] + 18 + q * 42), 21, "mono", colour=AMBER)
            put(img, txt, (cb[0] + 40, cb[1] + 18 + q * 42), 21, "mono", colour=col)
        img = fade_to(img, BG, 1 - ramp(t, 0, 0.5))
        return fade_to(img, BG, ease_io(ramp(t, self.dur - 0.4, 0.4)))


# ------------------------------------------------------------------------------------------------ 2. tissue
class Tissue(Scene):
    """On real human tissue: the camera's view of the needle above the skin, and under it the side-view X-rays of
    the same needle below the skin, advancing together."""
    name, dur = "tissue", 10.0
    LEAD = 0.6

    def setup(self):
        self.reel = Reel("tissue")
        z = np.load(CACHE / "tissue.npz")
        self.frames, self.tips, self.along = z["frames"], np.maximum(z["tips"], 0), z["along"]
        self.steps = CFG["tissue"]["steps"]               # after step s the needle is `frac` of the way to X-ray `img`
        self.depth = [0.0]
        for im, frac in self.steps:
            self.depth.append(lerp(self.tips[im - 1], self.tips[im], frac))
        seg = CFG["reels"]["tissue"]["segments"][0]
        self.move = (0.45 / (seg[1] - seg[0]), 1.0 / (seg[1] - seg[0]))     # when in each piece the needle moves

    def frame(self, t):
        img = background().copy()
        i = int((t - self.LEAD) * FPS)
        j, p = self.reel.seg(i) if i >= 0 else (0, 0.0)
        go = ease_io(ramp(p, self.move[0], self.move[1])) if i >= 0 else 0.0
        x0, w, h = 480, 960, 540
        img.paste(self.reel.get(max(i, 0)), (x0, 0))
        # below the skin: the X-ray of this step is uncovered from the skin down, as far as the needle has come
        im, _ = self.steps[j]
        front = lerp(self.depth[j], self.depth[j + 1], go) + 14
        old, new = self.frames[im - 1].astype(np.float32), self.frames[im].astype(np.float32)
        m = np.clip((front - self.along) / 18, 0, 1)
        xr = (new * m + old * (1 - m)).astype(np.uint8)
        img.paste(Image.fromarray(xr).convert("RGB"), (x0, h))
        d = ImageDraw.Draw(img)
        d.rectangle([x0, h - 1, x0 + w, h + 1], fill=AMBER)
        d.rectangle([x0, 0, x0 + w - 1, H - 1], outline=LINE)
        k = ease_out(ramp(t, 0.5, 0.5))
        chip(img, "Camera  ·  above the skin", (x0 + 16, 16), t, 0.5)
        chip(img, "X-ray, side view  ·  below the skin", (x0 + 16, h + 16), t, 0.7)
        # left: the title; right: what the robot is doing
        rule(img, (56, 372), 110, t, 0.3)
        title(img, [[("On real", "")], [("human", "i")], [("tissue", "i")]], (56, 400), 104, t, 0.4)
        rx = x0 + w + 40
        tag(img, "Needle advance", (rx, 400), t, 0.6)
        mm = 10 * (j + go) if i >= 0 else 0
        put(img, f"{mm:.0f}", (rx, 424), 150, "serif", colour=FG, opacity=k)
        put(img, "mm", (rx + 16 + font(150, "serif").getlength(f"{mm:.0f}"), 508), 44, "serif_i", colour=AMBER, opacity=k)
        tag(img, "in 10 mm steps, an X-ray", (rx, 610), t, 0.9, size=17)
        tag(img, "check after each", (rx, 638), t, 0.9, size=17)
        for q in range(len(self.steps)):
            c = AMBER if q < j or (q == j and go > 0.98) else mix(LINE, AMBER, go) if q == j else LINE
            d.rectangle([rx + q * 44, 690, rx + q * 44 + 32, 696], fill=mix(BG, c, k))
        return fade_to(img, BG, 1 - ramp(t, 0, 0.4))


# ------------------------------------------------------------------------------------------------ 3. two robots
class Robots(Scene):
    """Orchestrating two robots: the imaging ring turns, then the arm advances the needle."""
    name, dur = "robots", 8.4

    def setup(self):
        self.reel = Reel("robots")
        ev = self.reel.events
        self.cmd = []
        for (a, b), kind in zip(self.reel.segs, "gn"):
            after = [e for e in ev if e["kind"] == kind and e["t"] > self.reel.times[a]]
            self.cmd.append(after[0]["text"])

    def frame(self, t):
        i = int(t * FPS)
        img = self.reel.get(i).copy()
        j, p = self.reel.seg(i)
        x, y = 1180, 56
        panel(img, PANEL, (x - 36, y - 26, 740, 232), opacity=0.84 * ease_out(ramp(t, 0.2, 0.5)), marks=None)
        for q, (name, role) in enumerate((("Loop-X", "imaging robot"), ("UR5", "needle robot"))):
            on = q == j
            k = ease_out(ramp(t, 0.3 + q * 0.15, 0.5))
            yy = y + q * 96
            d = ImageDraw.Draw(img)
            d.ellipse([x, yy + 14, x + 16, yy + 30], fill=mix(BG, AMBER, k) if on else None, outline=mix(BG, AMBER if on else DIM, k), width=2)
            put(img, name, (x + 36, yy - 8), 50, "serif", colour=FG if on else DIM, opacity=k)
            tag(img, role + ("  ·  moving" if on else "  ·  holding"), (x + 40 + font(50, "serif").getlength(name) + 14, yy + 12), colour=AMBER if on else DIM, opacity=k, size=19)
            if on:
                put(img, self.cmd[q][:52], (x + 36, yy + 52), 20, "mono", colour=FG, opacity=k * ease_out(ramp(p, 0.0, 0.15)))
        lower(img, [[("Orchestrating ", ""), ("two robots", "i")], [("simultaneously", "")]], t, size=112)
        return fade_to(img, BG, 1 - ramp(t, 0, 0.4))


# ------------------------------------------------------------------------------------------------ 4. zero demos
class Zero(Scene):
    """With zero real demonstrations: the simulated room is put together while the camera circles it."""
    name, dur = "zero", 9.0
    PARTS = [(0.3, "Imaging ring"), (1.2, "Table"), (3.3, "Robot arm"), (5.5, "Patient")]

    def setup(self):
        self.clip = Clip(CACHE / "3d" / "setup.mp4", size=(W, H))

    def frame(self, t):
        img = self.clip.get(int(t * FPS)).copy()
        tag(img, "Simulation", (MX, 52), t, 0.2, colour=FG)
        for q, (at, name) in enumerate(self.PARTS):
            k = ease_out(ramp(t, at + 0.5, 0.5))
            put(img, "+", (W - 420, 60 + q * 50), 30, "mono", colour=AMBER, opacity=k)
            put(img, name, (W - 384, 54 + q * 50 + (1 - k) * 10), 38, "serif", colour=FG, opacity=k)
        lower(img, [[("With ", ""), ("zero", "i"), (" real", "")], [("demonstrations", "")]], t, size=120, shade_h=520)
        return fade_to(img, BG, 1 - ramp(t, 0, 0.4))


# ------------------------------------------------------------------------------------------------ 5. how it works
STEPS = [("Build the harness", "Clinical guidelines distilled from the literature, plus basic tools."),
         ("Practise in simulation", "Roll-outs on simulated patients, robots and X-rays."),
         ("Improve itself", "Diagnose, hypothesise, rewrite its own harness."),
         ("Deploy on real robots", "Unchanged, on ex vivo human specimens.")]
CARD_W, CARD_H, CARD_Y, CARD_GAP = 420, 236, 440, 40
CARD_X0 = (W - 4 * CARD_W - 3 * CARD_GAP) // 2


def card_rect(j):
    return (CARD_X0 + j * (CARD_W + CARD_GAP), CARD_Y, CARD_W, CARD_H)


class How(Scene):
    """This is how it works: a four-step diagram that builds one step at a time. The camera goes into each step,
    shows it, and comes back out."""
    name = "how"
    INTRO, ZOOM, PAUSE = 2.4, 0.9, 0.55
    LEN = [7.6, 10.0, 10.5, 3.8]                          # seconds inside each step
    SIM = [(20.3, 28.7, 2.0), (28.7, 37.9, 1.6)]         # the simulator clip: one run close up, then the pull-out to all of them
    ROWS = [("Diagnose", "Compares every simulated needle with the planned path."),
            ("Hypothesise", "“Angles were set by eye, in the room frame.”"),
            ("Rewrite", "New 3D geometry tools, a step-by-step protocol, time gates.")]
    HEADINGS = ["Anatomy you need", "Planning the trajectory", "Views and what each one tells you", "Counting levels",
                "Safety rules during insertion", "Things that commonly go wrong"]
    TOOLS = ["loopx.capture_xray()", "loopx.move_LX(delta_azimuth, …)", "loopx.capture_images()", "ur5.move_needle(T, R)", "finish(summary)"]

    def __init__(self):
        self.t_in = []                                    # when the camera starts going into each step
        t = self.INTRO
        for d in self.LEN:
            self.t_in.append(t)
            t += self.ZOOM + d + self.ZOOM + self.PAUSE
        self.dur = self.t_in[-1] + self.ZOOM + self.LEN[-1] + 0.7

    def setup(self):
        sim = ROOT / CFG["clips"]["sim"]
        self.sim = [Clip(sim, start=a, length=b - a, size=(W, H), speed=sp) for a, b, sp in self.SIM]
        self.sim_cut = (self.SIM[0][1] - self.SIM[0][0]) / self.SIM[0][2]          # seconds until the pull-out starts
        last = Clip(sim, start=self.SIM[1][1] - 0.4, length=0.3, size=(W, H))
        self.sim_last = self.caption_sim(last.get(0).copy(), 99.0)
        last.close()
        still = Clip(CACHE / "reels" / "still.mp4", size=(W, H))
        self.still = still.get(0).copy()
        still.close()
        p = json.loads((CACHE / "papers.json").read_text())
        self.n_papers = p["files"]
        rng = np.random.default_rng(4)
        self.papers = []                                  # the top of each paper's first page, as a card
        files = sorted((CACHE / "papers").glob("*.jpg"))
        rng.shuffle(files)
        cols = 4
        for q, f in enumerate(files):
            card = Image.open(f).convert("RGBA")
            ImageDraw.Draw(card).rectangle([0, 0, card.width - 1, card.height - 1], outline=LINE + (255,), width=2)
            c, r = q % cols, (q // cols) % 4
            x = 40 + c * 462 + rng.integers(-34, 34)
            y = 196 + r * 214 + rng.integers(-30, 30)
            self.papers.append((card, x, y, 0.25 + q * 2.9 / len(files)))
        a, b = [(ROOT / q).read_text().splitlines() for q in CFG["harness_diff"]]
        d = [l for l in difflib.unified_diff(a, b, lineterm="", n=1) if not l.startswith(("+++", "---", "@@"))]
        self.added, self.removed = sum(l.startswith("+") for l in d), sum(l.startswith("-") for l in d)
        lines = [l for l in d if l.strip() not in ("+", "-", "")][:150]
        lh, w = 31, 900
        im = Image.new("RGB", (w, lh * len(lines) + 40), PANEL)
        dr = ImageDraw.Draw(im)
        fm = font(19, "mono")
        for i, l in enumerate(lines):
            y = 12 + i * lh
            if l.startswith("+"):
                dr.rectangle([0, y - 3, w, y + lh - 4], fill=(222, 244, 230))
                col = (16, 110, 62)
            elif l.startswith("-"):
                dr.rectangle([0, y - 3, w, y + lh - 4], fill=(252, 228, 224))
                col = (170, 44, 34)
            else:
                col = DIM
            dr.text((18, y), l[:76], font=fm, fill=col)
        self.code = im
        src = (ROOT / CFG["harness_tools"]).read_text().splitlines()      # the toolkit the agent wrote for itself
        first = next(i for i, l in enumerate(src) if l.startswith("def ") and not l.startswith("def _"))
        self.tool_lines = len(src)
        self.tool_names = [l[4:l.index("(")] for l in src if l.startswith("def ") and not l.startswith("def _")]
        src = [l for l in src[first:] if l.strip()][:150]
        im = Image.new("RGB", (w, lh * len(src) + 40), (240, 248, 243))
        dr = ImageDraw.Draw(im)
        fb = font(19, "mono_m")
        for i, l in enumerate(src):
            y = 12 + i * lh
            head = l.startswith("def ")
            if head:
                dr.rectangle([0, y - 3, w, y + lh - 4], fill=(214, 240, 224))
            doc = l.strip().startswith(('"""', "#")) or (i and not head and '"""' in "".join(src[max(i - 3, 0):i]) and "=" not in l and "return" not in l)
            dr.text((18, y), "+", font=fm, fill=(22, 150, 92))
            dr.text((44, y), l[:74], font=fb if head else fm, fill=(12, 84, 48) if head else DIM if doc else (40, 60, 50))
        self.tools = im
        self.thumbs = [self.detail(j, self.LEN[j]).resize((CARD_W * 2, CARD_H * 2), Image.LANCZOS) for j in (0,)]
        self.thumbs += [self.sim_last.resize((CARD_W * 2, CARD_H * 2), Image.LANCZOS)]
        self.thumbs += [self.detail(j, self.LEN[j]).resize((CARD_W * 2, CARD_H * 2), Image.LANCZOS) for j in (2, 3)]
        self.boards = [self.board(n) for n in range(5)]   # the diagram with 0..4 steps on it, at twice the frame size
        self.small = [b.resize((W, H), Image.LANCZOS) for b in self.boards]

    # ---- the diagram
    def board(self, n):
        img = Image.new("RGB", (2 * W, 2 * H), BG)
        d = ImageDraw.Draw(img)
        title(img, [[("This is ", ""), ("how it works", "i")]], (W, 2 * 128), 2 * 104, 9.0, anchor="c")
        for j in range(n):
            x, y, w, h = [2 * v for v in card_rect(j)]
            panel(img, self.thumbs[j], (x, y, w, h), marks=AMBER)
            put(img, f"{j + 1:02d}", (x, y - 76), 34, "mono_m", colour=AMBER, tracking=0.1)
            put(img, STEPS[j][0], (x, y + h + 30), 80, "serif", colour=FG)
            for q, ln in enumerate(wrap(STEPS[j][1], font(44, "sans"), w - 10)):
                put(img, ln, (x, y + h + 144 + q * 60), 44, "sans", colour=DIM)
            if j:
                ax = x - CARD_GAP
                d.line([(ax - 18, y + h // 2 - 22), (ax + 10, y + h // 2), (ax - 18, y + h // 2 + 22)], fill=AMBER, width=5, joint="curve")
        return img

    # ---- inside the steps
    def detail(self, j, u):
        u = clamp(u, 0, self.LEN[j])
        return (self.d_harness, self.d_sim, self.d_improve, self.d_real)[j](u)

    def d_harness(self, u):
        img = background().copy()
        gather = ease_io(ramp(u, 3.3, 1.2))
        tag(img, "Step 01  ·  Build the harness", (64, 48), colour=AMBER)
        n = int(self.n_papers * ease_out(ramp(u, 0.2, 2.9)))
        put(img, f"{n}", (58, 70), 96, "serif", colour=FG)
        wn = font(96, "serif").getlength(f"{self.n_papers}")
        put(img, "papers retrieved" if gather < 0.5 else "papers, condensed into clinical guidelines", (58 + wn + 22, 112), 44, "serif_i", colour=AMBER)
        for card, x, y, at in self.papers:                # the literature arrives, then collapses into one document
            k = ease_out(ramp(u, at, 0.25))
            if k <= 0 or gather >= 1:
                continue
            px, py = lerp(x, W / 2 - 230, gather), lerp(y, 500, gather)
            paste(img, card, (px, py + (1 - k) * 14), k * (1 - gather) ** 1.5)
        if gather < 1:                                    # keep the count readable over the cards
            img.paste(BG, (0, 0, W, 176))
            tag(img, "Step 01  ·  Build the harness", (64, 48), colour=AMBER)
            put(img, f"{n}", (58, 70), 96, "serif", colour=FG)
            put(img, "papers retrieved" if gather < 0.5 else "papers, condensed into clinical guidelines", (58 + wn + 22, 112), 44, "serif_i", colour=AMBER)
        if u > 3.7:
            slide = ease_io(ramp(u, 5.0, 0.9))
            k = ease_out(ramp(u, 3.7, 0.7))
            dx, dy, dw, dh = lerp(W / 2 - 290, 330, slide), 250 + (1 - k) * 30, 580, 690
            panel(img, PANEL, (dx, dy, dw, dh), opacity=k, caption="clinical_guidelines.md")
            for q, hd in enumerate(self.HEADINGS):
                kk = ease_out(ramp(u, 4.0 + q * 0.14, 0.4)) * k
                yy = dy + 36 + q * 106
                put(img, hd, (dx + 30, yy), 34, "serif", colour=FG, opacity=kk)
                d = ImageDraw.Draw(img)
                for r, frac in enumerate((0.92, 0.78, 0.6)[:2 if q % 2 else 3]):
                    d.rectangle([dx + 32, yy + 50 + r * 16, dx + 32 + (dw - 70) * frac * kk, yy + 55 + r * 16], fill=mix(PANEL, LINE, kk))
            k2 = ease_out(ramp(u, 5.4, 0.7))
            if k2 > 0:
                tx, ty = 1010, 250 + (1 - k2) * 30
                put(img, "+", (955, 540), 80, "serif", colour=AMBER, anchor="c", opacity=k2)
                panel(img, PANEL, (tx, ty, 580, 690), opacity=k2, caption="basic tools")
                for q, tl in enumerate(self.TOOLS):
                    kk = ease_out(ramp(u, 5.7 + q * 0.12, 0.4)) * k2
                    put(img, "›", (tx + 28, ty + 46 + q * 86), 26, "mono", colour=AMBER, opacity=kk)
                    put(img, tl, (tx + 58, ty + 46 + q * 86), 26, "mono", colour=FG, opacity=kk)
                tag(img, "X-rays in, robot moves out. Nothing procedure-specific.", (tx + 28, ty + 620), opacity=k2, size=15)
            k3 = ease_out(ramp(u, 6.3, 0.6))
            put(img, "= the initial harness", (W / 2, 968), 56, "serif_i", colour=AMBER, anchor="c", opacity=k3, dy=(1 - k3) * 12)
        return img

    def caption_sim(self, img, v):
        """v = seconds since the pull-out began."""
        k = ease_out(ramp(v, 0.6, 0.6))
        if k > 0:
            base = img.copy()
            shade(img, 420)
            img = Image.blend(base, img, k)
            n = int(round(lerp(1, 49, ease_io(ramp(v, 0.8, 3.2)))))
            title(img, [[(f"{n} simulated set-up{'s' if n > 1 else ''}, ", ""), ("in parallel", "i")]], (MX, H - 220), 104, v, 0.7)
        return img

    def d_sim(self, u):
        if u < self.sim_cut:
            return self.sim[0].get(int(u * FPS)).copy()
        v = u - self.sim_cut
        return self.caption_sim(self.sim[1].get(int(v * FPS)).copy(), v)

    def d_improve(self, u):
        img = background().copy()
        tag(img, "Step 03  ·  Improve itself", (64, 48), colour=AMBER)
        title(img, [[("It rewrites its ", ""), ("own harness", "i")]], (58, 76), 88, u, 0.1)
        f = font(28, "sans")
        for j, (name, body) in enumerate(self.ROWS):
            k = ease_out(ramp(u, 0.6 + j * 0.9, 0.5))
            y = 280 + j * 200 + (1 - k) * 20
            put(img, f"{j + 1:02d}", (64, y + 14), 26, "mono_m", colour=AMBER, opacity=k, tracking=0.1)
            put(img, name, (134, y), 64, "serif", colour=FG, opacity=k)
            for q, ln in enumerate(wrap(body, f, 640)):
                put(img, ln, (136, y + 84 + q * 40), 28, "sans", colour=DIM, opacity=k)
        box = (920, 250, 900, 660)                        # first the instructions before and after, then the new toolkit
        k = ease_out(ramp(u, 0.4, 0.6))
        sw = ease_io(ramp(u, 4.9, 0.6))                   # the switch to the toolkit
        y = box[1] + (1 - k) * 24
        if sw < 1:
            scroll = int(ease_io(ramp(u, 1.3, 3.4)) * (self.code.height - box[3]))
            panel(img, self.code.crop((0, scroll, box[2], scroll + box[3])), (box[0], y, box[2], box[3]), opacity=k * (1 - sw),
                  caption="system_prompt.md   before → after")
        if sw > 0:
            scroll = int(ease_io(ramp(u, 5.6, 4.4)) * (self.tools.height - box[3]))
            panel(img, self.tools.crop((0, scroll, box[2], scroll + box[3])), (box[0], y, box[2], box[3]), opacity=sw,
                  caption="va_ext/__init__.py   new toolkit, written by the agent")
        kk = ease_out(ramp(u, 1.1, 0.4))
        c = ease_io(ramp(u, 1.3, 3.2))
        put(img, f"+{int(self.added * c)}", (box[0], 926), 60, "serif", colour=GREEN, opacity=kk * (1 - sw))
        put(img, f"−{int(self.removed * c)}", (box[0] + 170, 926), 60, "serif", colour=RED, opacity=kk * (1 - sw))
        tag(img, "lines of instructions rewritten", (box[0] + 340, 958), opacity=kk * (1 - sw))
        c = ease_io(ramp(u, 5.4, 3.0))
        put(img, f"+{int(self.tool_lines * c)}", (box[0], 926), 60, "serif", colour=GREEN, opacity=sw)
        tag(img, f"lines of code  ·  {len(self.tool_names)} new geometry functions", (box[0] + 170, 958), opacity=sw)
        f2 = font(21, "mono")
        x, yy = 136, 880                                  # the new functions, named under the three steps
        for q, nm in enumerate(self.tool_names):
            kq = ease_out(ramp(u, 5.5 + q * 0.22, 0.35))
            wq = f2.getlength(nm + "()") + 26
            if x + wq > 860:
                x, yy = 136, yy + 38
            put(img, nm + "()", (x, yy), 21, "mono", colour=GREEN, opacity=kq)
            x += wq
        return img

    def d_real(self, u):
        img = self.still.copy()
        shade(img, 180, "top", 0.75)
        tag(img, "Step 04  ·  Deploy on real robots", (64, 48), colour=AMBER)
        lower(img, [[("The same agent, ", ""), ("unchanged", "i")]], u, size=104, t0=0.2)
        return img

    # ---- the camera
    def frame(self, t):
        j = max([q for q, s in enumerate(self.t_in) if t >= s - self.PAUSE] or [-1])     # the step in play
        if j < 0:                                         # the title, then step 1 arrives
            img = Image.blend(self.small[0], self.small[1], ease_out(ramp(t, 1.3, 0.6)))
            return fade_to(img, BG, 1 - ramp(t, 0, 0.4))
        s = self.t_in[j]
        if t < s:                                         # the next step arrives on the diagram
            return Image.blend(self.small[j], self.small[j + 1], ease_out(ramp(t, s - self.PAUSE, 0.45)))
        u = t - s - self.ZOOM                             # time inside the step
        last = j == len(self.LEN) - 1
        z = ease_io(ramp(t, s, self.ZOOM)) * (1 if last else 1 - ease_io(ramp(u, self.LEN[j], self.ZOOM)))
        live = self.detail(j, u)
        if z >= 0.999:
            img = live
        elif z <= 0.001:
            img = self.small[j + 1].copy()
        else:
            cx, cy, cw, ch = card_rect(j)
            x0, y0, vw = lerp(0, cx, z), lerp(0, cy, z), lerp(W, cw, z)
            vh = vw * H / W
            img = self.boards[j + 1].transform((W, H), Image.EXTENT, (2 * x0, 2 * y0, 2 * (x0 + vw), 2 * (y0 + vh)), Image.BILINEAR)
            sc = W / vw
            box = [int(round(v)) for v in ((cx - x0) * sc, (cy - y0) * sc, cw * sc, ch * sc)]
            img.paste(live.resize((box[2], box[3]), Image.BILINEAR), (box[0], box[1]))
            ImageDraw.Draw(img).rectangle([box[0], box[1], box[0] + box[2] - 1, box[1] + box[3] - 1], outline=mix(LINE, AMBER, 0.5))
        if last:
            img = fade_to(img, WHITE, ease_io(ramp(t, self.dur - 0.7, 0.7)))        # into the white of the next scene
        return img

    def close(self):
        for c in self.sim:
            c.close()


# ------------------------------------------------------------------------------------------------ 6. the interventions
class Spine(Scene):
    """Three interventions: the spine turns once for each; its target lights up and the needle is placed."""
    name = "spine"
    NOTES = {"fji": ("Facet joint injection", "Target: the joint between two vertebrae"),
             "tfesi": ("Transforaminal epidural injection", "Target: the safe zone beside the nerve root"),
             "va": ("Transpedicular access", "Target: a corridor through the pedicle")}

    def __init__(self):
        self.meta = json.loads((CACHE / "3d" / "spine.json").read_text()) if (CACHE / "3d" / "spine.json").exists() else {"frames": [], "order": [], "spin": 6}
        self.dur = len(self.meta["frames"]) / FPS

    def setup(self):
        self.clip = Clip(CACHE / "3d" / "spine.mp4", size=(W, H))
        self.col = {iv["key"]: tuple(iv["colour"]) for iv in CFG["interventions"]}

    def frame(self, t):
        i = min(int(t * FPS), len(self.meta["frames"]) - 1)
        img = self.clip.get(i).copy()
        m = self.meta["frames"][i]
        key = self.meta["order"][m["turn"]]
        col = self.col[key]
        accent = (188, 104, 0)
        tag(img, "Ex vivo human specimens", (MX, 70), t, 0.3, colour=(110, 112, 118))
        title(img, [[("We show performance on", "")], [("ex vivo specimens for ", "")], [("three spine interventions", "i")]], (MX, 104), 70, t, 0.4,
              colour=INK, accent=accent)
        u = m["u"]
        k = ease_out(ramp(u, 0.06, 0.08)) * (1 - ease_io(ramp(u, 0.92, 0.07)))
        y = 560
        d = ImageDraw.Draw(img)
        d.rectangle([MX, y - 4, MX + 132 * k, y - 1], fill=mix(WHITE, col, k))
        put(img, f"{m['turn'] + 1:02d} / 03", (MX, y + 18), 24, "mono_m", colour=col, opacity=k, tracking=0.12)
        name, note = self.NOTES[key]
        words, lines = name.split(" "), []
        for wd in words:                                  # the name over two lines at most
            if lines and measure([(lines[-1] + " " + wd, "")], 84) < 760:
                lines[-1] += " " + wd
            else:
                lines.append(wd)
        for q, ln in enumerate(lines):
            put(img, ln, (MX, y + 60 + q * 88 + (1 - k) * 14), 84, "serif", colour=INK, opacity=k)
        put(img, note, (MX, y + 78 + len(lines) * 88), 32, "sans", colour=(90, 92, 98), opacity=k)
        show = k * m["facing"] * ease_out(ramp(u, 0.12, 0.08))          # a mark on the target while it faces the camera
        if show > 0.02:
            x, yy = m["x"], m["y"]
            c = mix(WHITE, col, show)
            d.ellipse([x - 30, yy - 30, x + 30, yy + 30], outline=c, width=3)
            d.line([(x + 30, yy), (x + 30 + 110, yy)], fill=c, width=2)
            tag(img, "target", (x + 150, yy - 14), colour=col, opacity=show, size=19)
        return fade_to(img, WHITE, 1 - ramp(t, 0, 0.5))


# ------------------------------------------------------------------------------------------------ 7. every roll-out
class Wall:
    """All real runs' X-rays as flipbooks."""

    def __init__(self, tile):
        self.books = {}
        for key, _iv, _ok in runs():
            a = np.load(CACHE / "xr" / f"{key}.npy")
            self.books[key] = np.stack([np.asarray(Image.fromarray(x).resize((tile, tile), Image.BILINEAR)) for x in a])

    def at(self, key, k):
        a = self.books[key]
        return a[int(clamp(k) * (len(a) - 1) + 0.5)]


class Rollouts(Scene):
    name, dur = "rollouts", 7.5

    def setup(self):
        self.tile = 206
        self.wall = Wall(self.tile)
        self.runs = runs()

    def frame(self, t):
        img = background().copy()
        s, gap, cols = self.tile, 12, 8
        x0, y0 = (W - cols * s - (cols - 1) * gap) // 2, 330
        rule(img, (x0, 78), 132, t, 0.2)
        title(img, [[("Every ", ""), ("real", "i"), (" roll-out", "")]], (x0, 96), 120, t, 0.3)
        tag(img, "23 roll-outs  ·  3 interventions  ·  4 ex vivo human specimens", (x0, 262), t, 0.7)
        d = ImageDraw.Draw(img)
        for j, (key, iv, ok) in enumerate(self.runs):
            r, c = divmod(j, cols)
            x, y = x0 + c * (s + gap), y0 + r * (s + gap)
            k = ease_out(ramp(t, 0.5 + j * 0.035, 0.4))
            end = 2.8 + j * 0.09                         # this run's X-rays finish, then its verdict appears
            a = self.wall.at(key, ramp(t, 0.8, end - 0.8))
            panel(img, np.stack([a] * 3, -1), (x, y + (1 - k) * 18, s, s), opacity=k, marks=None, line=tuple(iv["colour"]) if t > end else LINE)
            if k > 0.9:
                d.rectangle([x, y + s - 5, x + s - 1, y + s - 1], fill=tuple(iv["colour"]))
            v = ease_back(ramp(t, end, 0.3))
            badge(img, (x + s - 26, y + 26), 16, GREEN if ok else RED, ok=ok, opacity=clamp(v), scale=clamp(v, 0, 1.25))
        lx, ly = x0 + 7 * (s + gap) + 14, y0 + 2 * (s + gap) + 30     # legend in the unused 24th cell
        for q, iv in enumerate(CFG["interventions"]):
            kq = ease_out(ramp(t, 1.0 + q * 0.1, 0.4))
            d.rectangle([lx, ly + q * 52 + 10, lx + 26, ly + q * 52 + 16], fill=mix(BG, tuple(iv["colour"]), kq))
            tag(img, iv["short"], (lx + 40, ly + q * 52), opacity=kq, colour=FG, size=18)
        return fade_to(img, BG, 1 - ramp(t, 0, 0.3))


# ------------------------------------------------------------------------------------------------ 8. conditions
def contain(im, w, h):
    """Resize to fit inside w x h."""
    k = min(w / im.width, h / im.height)
    return im.resize((max(int(im.width * k), 1), max(int(im.height * k), 1)), Image.LANCZOS)


class Conditions(Scene):
    """Three conditions, one after another: on the left what the agent met, on the right what it did."""
    name = "conditions"
    EACH = 5.2

    def __init__(self):
        self.items = CFG["conditions"]
        self.dur = 0.6 + self.EACH * len(self.items)

    def setup(self):
        def load(p):
            path = HERE / p.replace("cache:", "cache/") if p.startswith("cache:") else ROOT / p
            return contain(Image.open(path).convert("RGB"), 800, 640)
        self.pics = [(load(it["a"]), load(it["b"])) for it in self.items]
        self.more = [load(it["c"]) if "c" in it else None for it in self.items]

    def frame(self, t):
        img = background().copy()
        rule(img, (MX, 56), 132, t, 0.2)
        title(img, [[("Even under ", ""), ("challenging conditions", "i")]], (MX, 74), 92, t, 0.3)
        j = int(clamp((t - 0.6) / self.EACH, 0, len(self.items) - 1))
        u = t - 0.6 - j * self.EACH
        it, (a, b) = self.items[j], self.pics[j]
        gone = ease_io(ramp(u, self.EACH - 0.35, 0.35)) if j < len(self.items) - 1 else 0.0
        k = ease_out(ramp(u, 0.0, 0.5)) * (1 - gone)
        k2 = ease_out(ramp(u, 1.3, 0.6)) * (1 - gone)
        put(img, f"{j + 1:02d} / {len(self.items):02d}", (MX, 216), 22, "mono_m", colour=AMBER, opacity=k, tracking=0.12)
        k3 = ease_io(ramp(u, 3.0, 0.5)) if self.more[j] is not None else 0.0      # a second picture of the answer
        for side, (pic, kk, head, note, col) in enumerate(((a, k, it["problem"], it["a_note"], FG), (b, k2 * (1 - k3), it["answer"], it["b_note"], AMBER))):
            cx = 96 + 400 + side * 928                       # centre of this half
            x, y = cx - pic.width // 2, 330 + (640 - pic.height) // 2 + (1 - min(kk + gone + k3, 1)) * 18
            panel(img, pic, (x, y, pic.width, pic.height), opacity=kk, marks=AMBER if side else None)
            put(img, head, (cx - 400, 252), 54, "serif_i" if side else "serif", colour=col, opacity=k2 if side else kk)
            tag(img, note, (cx - 400, 1000), opacity=kk, size=18, colour=col if side else DIM)
        if k3 > 0:
            pic, cx, kk = self.more[j], 96 + 400 + 928, k3 * (1 - gone)
            panel(img, pic, (cx - pic.width // 2, 330 + (640 - pic.height) // 2, pic.width, pic.height), opacity=kk, marks=AMBER)
            tag(img, it["c_note"], (cx - 400, 1000), opacity=kk, size=18, colour=AMBER)
        d = ImageDraw.Draw(img)
        if k2 > 0.02:                                      # the arrow from the condition to the answer
            c = mix(BG, AMBER, k2)
            d.line([(934, 650), (934 + 52 * k2, 650)], fill=c, width=4)
            d.line([(972, 636), (988, 650), (972, 664)], fill=c, width=4, joint="curve")
        return fade_to(img, BG, 1 - ramp(t, 0, 0.3))


# ------------------------------------------------------------------------------------------------ 9. here
class Here(Scene):
    """A fully autonomous approach for robotic interventions: a time-lapse of one whole transforaminal run, wide."""
    name = "here"

    def __init__(self):
        self.dur = CFG["reels"]["here"]["procedure"]["seconds"] + 1.5

    def setup(self):
        self.reel = Reel("here")
        meta = json.loads((CACHE / "reels" / "here.json").read_text())
        self.clock = self.reel.times + meta["start"] - meta["run_start"]          # run time of every frame
        self.total = float(self.clock[-1])

    def frame(self, t):
        i = int(clamp(t * FPS, 0, self.reel.n - 1))
        img = background().copy()
        img.paste(self.reel.get(i), (0, 0))
        chip(img, "Real robot  ·  ex vivo human specimen", (MX - 13, 44), t, 0.2)
        x = 1170
        rule(img, (x, 300), 132, t, 0.5)
        title(img, [[("A fully autonomous", "")], [("approach", "")], [("for robotic", "i")], [("interventions.", "i")]], (x, 322), 96, t, 0.6)
        c = self.clock[i]
        k = ease_out(ramp(t, 1.2, 0.6))
        tag(img, "Transforaminal epidural injection", (x, 760), opacity=k, colour=FG)
        tag(img, "Whole procedure  ·  time-lapse", (x, 794), opacity=k, colour=DIM)
        put(img, f"{int(c // 3600)}:{int(c % 3600 // 60):02d}:{int(c % 60):02d}", (x, 836), 64, "serif", colour=FG, opacity=k)
        tag(img, "run time", (x + 190, 874), opacity=k, colour=DIM, size=18)
        d = ImageDraw.Draw(img)
        d.rectangle([x, 940, W - MX, 942], fill=mix(BG, LINE, k))
        d.rectangle([x, 940, x + (W - MX - x) * c / self.total, 942], fill=mix(BG, AMBER, k))
        img = fade_to(img, BG, 1 - ramp(t, 0, 0.4))
        return fade_to(img, BG, ease_io(ramp(t, self.dur - 0.5, 0.5)))


# ------------------------------------------------------------------------------------------------ 10. closing
class End(Scene):
    name, dur = "end", 6.5

    def setup(self):
        self.logos = []
        for name, h in (("logo_jhu.png", 96), ("logo_jhm.png", 108), ("logo_arcade.png", 64)):
            im = Image.open(SITE / "assets/figures" / name).convert("RGBA")
            self.logos.append(im.resize((round(im.width * h / im.height), h), Image.LANCZOS))

    def frame(self, t):
        img = background().copy()
        rule(img, (W / 2 - 66, 150), 132, t, 0.2)
        title(img, [[("Self-improving AI", "")]], (W / 2, 180), 170, t, 0.3, anchor="c")
        title(img, [[("successfully performs spine interventions", "i")]], (W / 2, 370), 72, t, 0.8, anchor="c")
        k = ease_out(ramp(t, 1.5, 0.6))
        put(img, "   ·   ".join(CFG["authors"]), (W / 2, 560), 28, "sans", colour=FG, anchor="c", opacity=k)
        tag(img, CFG["affiliations"], (W / 2, 618), opacity=k, anchor="c")
        total = sum(l.width for l in self.logos) + 90 * (len(self.logos) - 1)
        x = (W - total) // 2
        k = ease_out(ramp(t, 1.9, 0.6))
        panel(img, WHITE, (x - 56, 720 + (1 - k) * 12, total + 112, 160), opacity=k, marks=None, line=None)   # the logos have white grounds
        for l in self.logos:
            paste(img, l, (x, 746 + (108 - l.height) // 2 + (1 - k) * 12), k)
            x += l.width + 90
        if CFG.get("url"):
            put(img, CFG["url"], (W / 2, 936), 30, "mono", colour=AMBER, anchor="c", opacity=ease_out(ramp(t, 2.3, 0.5)))
        return fade_to(img, BG, 1 - ramp(t, 0, 0.3))


class Hero(Scene):
    """Not part of the film: the homepage's opening loop. The whole transforaminal run as a slower time-lapse,
    beside the X-ray the agent is working from and the commands it has executed. No title and no fades; it loops."""
    name = "hero"

    def __init__(self):
        p = CACHE / "reels" / "hero.json"
        self.dur = len(json.loads(p.read_text())["times"]) / FPS if p.exists() else 0.0

    def setup(self):
        self.reel = Reel("hero")
        meta = json.loads((CACHE / "reels" / "hero.json").read_text())
        self.clock = self.reel.times + meta["start"] - meta["run_start"]
        self.xr = np.load(CACHE / "xr" / f"{CFG['reels']['hero']['run']}_hi.npy")
        self.ev = self.reel.events
        self.shots = [e for e in self.ev if e["kind"] == "x"]
        self.seen = {}                                    # event -> frame at which it appeared
        for i, tt in enumerate(self.reel.times):
            for q, e in enumerate(self.ev):
                if e["t"] <= tt and q not in self.seen:
                    self.seen[q] = i
        self.speed = float(np.median(np.diff(self.reel.times))) * FPS

    def frame(self, t):
        img = background().copy()
        i = int(clamp(t * FPS, 0, self.reel.n - 1))
        tt = self.reel.times[i]
        img.paste(self.reel.get(i), (0, 0))
        x0 = 1170
        past = [e for e in self.shots if e["t"] <= tt] or self.shots[:1]
        cur = past[-1]
        age = (i - self.seen.get(self.ev.index(cur), -99)) / FPS
        box = (x0, 96, 440, 440)
        panel(img, np.stack([self.xr[cur["index"] - 1]] * 3, -1), box, caption="Working view", note=f"X-ray {cur['index']:02d}")
        if age < 0.5:
            ImageDraw.Draw(img).rectangle([box[0], box[1], box[0] + box[2] - 1, box[1] + box[3] - 1], outline=mix(AMBER, LINE, age / 0.5), width=3)
        c = self.clock[i]
        sx = x0 + 476
        tag(img, "run time", (sx, 100), colour=DIM, size=17)
        put(img, f"{int(c // 3600)}:{int(c % 3600 // 60):02d}:{int(c % 60):02d}", (sx, 122), 58, "serif", colour=FG)
        tag(img, "ring azimuth", (sx, 228), colour=DIM, size=17)
        put(img, f"{cur['pose'].get('azimuth', 0.0):+.0f}°", (sx, 250), 58, "serif", colour=FG)
        tag(img, "moves shown at", (sx, 356), colour=DIM, size=17)
        put(img, f"×{self.speed:.0f}", (sx, 378), 58, "serif_i", colour=AMBER)
        cb = (x0, 628, 654, 404)
        panel(img, PANEL, cb, caption="Executed commands", marks=None)
        rows = [(e, (i - self.seen[q]) / FPS) for q, e in enumerate(self.ev) if q in self.seen and self.seen[q] <= i][-9:]
        for q, (l, age) in enumerate(rows):
            last = q == len(rows) - 1
            txt = l["text"][:46]
            if age < 0.2:
                txt = txt[:max(int(len(txt) * age / 0.2), 1)] + "▌"
            col = {"x": CYAN, "n": AMBER, "g": FG}[l["kind"]] if last else DIM
            put(img, "›" if last else " ", (cb[0] + 16, cb[1] + 16 + q * 42), 21, "mono", colour=AMBER)
            put(img, txt, (cb[0] + 40, cb[1] + 16 + q * 42), 21, "mono", colour=col)
        return img


EXTRAS = [Hero()]                         # rendered only when named with --only
SCENES = [Open(), Tissue(), Robots(), Zero(), How(), Spine(), Rollouts(), Conditions(), Here(), End()]
