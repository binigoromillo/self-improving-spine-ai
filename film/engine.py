"""Drawing and timing helpers for the film: type, panels, footage readers, easing."""
import functools
import subprocess
from pathlib import Path

import numpy as np
from PIL import Image, ImageDraw, ImageFilter, ImageFont

HERE = Path(__file__).resolve().parent
W, H, FPS = 1920, 1080, 30

# The film's look: a white page, near-black serif titles with one italic amber phrase, small spaced capitals
# for labels, square panels with hairlines and corner marks.
BG = (255, 255, 255)
FG = (20, 22, 26)
DIM = (112, 116, 124)
LINE = (212, 214, 219)
PANEL = (245, 245, 242)
AMBER = (200, 108, 0)
CYAN = (0, 118, 150)
GREEN = (22, 150, 92)
RED = (212, 58, 46)
WHITE = (255, 255, 255)
INK = (20, 22, 26)


# ---------------------------------------------------------------- timing
def clamp(x, lo=0.0, hi=1.0):
    return lo if x < lo else hi if x > hi else x


def ramp(t, t0, dur):
    """0 before t0, 1 after t0 + dur, linear in between."""
    return clamp((t - t0) / dur) if dur > 0 else float(t >= t0)


def ease_out(x):
    x = clamp(x)
    return 1 - (1 - x) ** 3


def ease_io(x):
    x = clamp(x)
    return 4 * x ** 3 if x < 0.5 else 1 - (-2 * x + 2) ** 3 / 2


def ease_back(x, s=1.4):
    x = clamp(x) - 1
    return 1 + (s + 1) * x ** 3 + s * x ** 2


def lerp(a, b, k):
    return a + (b - a) * k


def mix(c0, c1, k):
    return tuple(int(round(lerp(a, b, k))) for a, b in zip(c0, c1))


# ---------------------------------------------------------------- type
FACES = {"serif": "InstrumentSerif-Regular.ttf", "serif_i": "InstrumentSerif-Italic.ttf", "sans": "IBMPlexSans.ttf",
         "mono": "IBMPlexMono-Regular.ttf", "mono_m": "IBMPlexMono-Medium.ttf"}


@functools.lru_cache(maxsize=None)
def font(size, face="sans", weight=400):
    f = ImageFont.truetype(str(HERE / "fonts" / FACES[face]), size)
    if face == "sans":
        f.set_variation_by_axes([weight, 100])
    return f


def text_width(text, f, tracking=0.0):
    return f.getlength(text) + tracking * f.size * max(len(text) - 1, 0)


@functools.lru_cache(maxsize=4096)
def sprite(text, size, face="sans", weight=400, colour=FG, tracking=0.0):
    """A piece of text as an RGBA image (cached). `tracking` is in ems."""
    f = font(size, face, weight)
    w = int(text_width(text, f, tracking)) + size
    asc, desc = f.getmetrics()
    im = Image.new("RGBA", (max(w, 1), asc + desc + size // 3), (0, 0, 0, 0))
    d = ImageDraw.Draw(im)
    if tracking == 0:
        d.text((size // 4, 0), text, font=f, fill=colour)
    else:
        for i, ch in enumerate(text):                     # prefix lengths keep the kerning
            d.text((size // 4 + f.getlength(text[:i]) + tracking * size * i, 0), ch, font=f, fill=colour)
    return im


def paste(base, im, xy, opacity=1.0):
    """Alpha-composite an RGBA sprite onto an RGB frame."""
    if opacity <= 0.003:
        return
    a = im.getchannel("A")
    if opacity < 0.997:
        a = a.point(lambda v: int(v * opacity))
    base.paste(im, (int(round(xy[0])), int(round(xy[1]))), a)


def put(base, text, xy, size, face="sans", weight=400, colour=FG, anchor="l", opacity=1.0, tracking=0.0, dy=0.0):
    """Draw text; anchor l / c / r on x. Returns the width drawn."""
    f = font(size, face, weight)
    w = text_width(text, f, tracking)
    x = xy[0] - size // 4 - (w / 2 if anchor == "c" else w if anchor == "r" else 0)
    paste(base, sprite(text, size, face, weight, tuple(colour), tracking), (x, xy[1] + dy), opacity)
    return w


def tag(base, text, xy, t=9.0, t0=0.0, colour=DIM, size=21, anchor="l", opacity=1.0):
    """A small label in spaced capitals."""
    k = ease_out(ramp(t, t0, 0.5)) * opacity
    return put(base, text.upper(), xy, size, "mono_m", colour=colour, anchor=anchor, opacity=k, tracking=0.14)


def measure(parts, size):
    """Width of a title line. parts: [(text, style)], style "" = roman, "i" = italic accent."""
    return sum(text_width(txt, font(size, "serif_i" if st else "serif")) for txt, st in parts)


def title(base, lines, xy, size, t, t0=0.0, colour=FG, accent=AMBER, anchor="l", leading=1.02, out=None, stagger=0.16):
    """A serif title, one line after another, each uncovered from the left.

    lines: [[(text, style), ...], ...] with style "" (roman) or "i" (italic, in the accent colour).
    `out` = (time, duration) fades it away."""
    gone = ease_io(ramp(t, out[0], out[1])) if out else 0.0
    for j, parts in enumerate(lines):
        k = ease_out(ramp(t, t0 + j * stagger, 0.75))
        if k <= 0.003:
            continue
        total = measure(parts, size)
        x = xy[0] - (total / 2 if anchor == "c" else total if anchor == "r" else 0)
        y = xy[1] + j * size * leading
        cut = x + (total + size) * k                      # everything left of this is shown
        for txt, st in parts:
            sp = sprite(txt, size, "serif_i" if st else "serif", 400, tuple(accent if st else colour))
            px = x - size // 4
            vis = int(min(sp.width, cut - px))
            if vis > 0:
                paste(base, sp.crop((0, 0, vis, sp.height)), (px - (1 - k) * 18, y), (0.25 + 0.75 * k) * (1 - gone))
            x += text_width(txt, font(size, "serif_i" if st else "serif"))


def rule(base, xy, length, t=9.0, t0=0.0, colour=AMBER, width=3, opacity=1.0):
    k = ease_io(ramp(t, t0, 0.6))
    if k > 0.003 and opacity > 0.01:
        c = mix(base.getpixel((int(xy[0]), int(xy[1]))), colour, opacity) if opacity < 0.99 else tuple(colour)
        ImageDraw.Draw(base).rectangle([xy[0], xy[1], xy[0] + length * k, xy[1] + width - 1], fill=c)


def wrap(text, f, width):
    lines, cur = [], ""
    for word in text.split(" "):
        trial = (cur + " " + word).strip()
        if f.getlength(trial) <= width or not cur:
            cur = trial
        else:
            lines.append(cur)
            cur = word
    return lines + [cur] if cur else lines


# ---------------------------------------------------------------- surfaces
@functools.lru_cache(maxsize=None)
def background(colour=BG):
    return Image.new("RGB", (W, H), colour)


def fit(content, w, h):
    img = content if isinstance(content, Image.Image) else Image.fromarray(content)
    if img.mode != "RGB":
        img = img.convert("RGB")
    return img if img.size == (w, h) else img.resize((w, h), Image.BILINEAR)


def panel(base, content, box, opacity=1.0, caption=None, line=LINE, marks=AMBER, note=None):
    """An image (or a flat colour) in a square frame: hairline, corner marks, caption in capitals above it."""
    x, y, w, h = [int(round(v)) for v in box]
    if w < 4 or h < 4 or opacity <= 0.003:
        return
    img = Image.new("RGB", (w, h), content) if isinstance(content, tuple) else fit(content, w, h)
    if opacity < 0.997:
        base.paste(img, (x, y), Image.new("L", (w, h), int(255 * opacity)))
    else:
        base.paste(img, (x, y))
    d = ImageDraw.Draw(base)
    if line:
        d.rectangle([x, y, x + w - 1, y + h - 1], outline=mix(base.getpixel((x, max(y - 2, 0))), line, opacity))
    if marks:
        m, c = 16, mix(BG, marks, opacity)
        for cx, cy, sx, sy in ((x, y, 1, 1), (x + w - 1, y, -1, 1), (x, y + h - 1, 1, -1), (x + w - 1, y + h - 1, -1, -1)):
            d.line([(cx, cy), (cx + sx * m, cy)], fill=c, width=2)
            d.line([(cx, cy), (cx, cy + sy * m)], fill=c, width=2)
    if caption:
        tag(base, caption, (x, y - 34), opacity=opacity)
    if note:
        tag(base, note, (x + w, y - 34), opacity=opacity, anchor="r", colour=marks or DIM)


def shade(base, height, side="bottom", strength=0.96, colour=BG, width=W):
    """Wash one edge of the frame into the ground colour so type can sit on footage."""
    g = (np.clip(np.linspace(0, 1.25, height, dtype=np.float32), 0, 1) ** 1.2 * 255 * strength).astype(np.uint8)
    if side == "bottom":
        base.paste(Image.new("RGB", (width, height), colour), (0, H - height), Image.fromarray(np.repeat(g[:, None], width, 1)))
    elif side == "top":
        base.paste(Image.new("RGB", (W, height), colour), (0, 0), Image.fromarray(np.repeat(g[::-1, None], W, 1)))
    else:                                                 # left
        base.paste(Image.new("RGB", (height, H), colour), (0, 0), Image.fromarray(np.repeat(g[None, ::-1], H, 0)))


def badge(base, centre, r, colour, ok=True, opacity=1.0, scale=1.0):
    """A round mark with a tick or a cross."""
    r = int(r * scale)
    if r < 3 or opacity <= 0.01:
        return
    s = 4
    im = Image.new("RGBA", (2 * r * s, 2 * r * s), (0, 0, 0, 0))
    d = ImageDraw.Draw(im)
    d.ellipse([0, 0, 2 * r * s - 1, 2 * r * s - 1], fill=tuple(colour) + (255,))
    u = r * s
    wdt = max(int(u * 0.2), 2)
    if ok:
        d.line([(u * 0.52, u * 1.02), (u * 0.88, u * 1.36), (u * 1.5, u * 0.66)], fill=BG + (255,), width=wdt, joint="curve")
    else:
        d.line([(u * 0.64, u * 0.64), (u * 1.36, u * 1.36)], fill=BG + (255,), width=wdt)
        d.line([(u * 1.36, u * 0.64), (u * 0.64, u * 1.36)], fill=BG + (255,), width=wdt)
    paste(base, im.resize((2 * r, 2 * r), Image.LANCZOS), (centre[0] - r, centre[1] - r), opacity)


def fade_to(base, colour, k):
    if k <= 0.003:
        return base
    return Image.blend(base, Image.new("RGB", base.size, colour), clamp(k))


# ---------------------------------------------------------------- footage
class Clip:
    """Frames of a video segment, read in order through ffmpeg. `get(i)` may only move forwards; past the end it
    holds the last frame."""

    def __init__(self, path, start=0.0, length=None, crop=None, size=None, speed=1.0, fps=FPS, eq=None):
        vf = []
        if crop:
            vf.append("crop={}:{}:{}:{}".format(*crop))            # w:h:x:y
        if speed != 1.0:
            vf.append(f"setpts=PTS/{speed}")
        vf.append(f"fps={fps}")
        if size:
            vf.append(f"scale={size[0]}:{size[1]}:flags=lanczos")
        if eq:
            vf.append(eq)
        cmd = ["ffmpeg", "-v", "error", "-ss", str(start)]
        if length:
            cmd += ["-t", str(length)]
        cmd += ["-i", str(path), "-an", "-vf", ",".join(vf), "-f", "rawvideo", "-pix_fmt", "rgb24", "-"]
        self.size = size
        self.proc = subprocess.Popen(cmd, stdout=subprocess.PIPE)
        self.i = -1
        self.frame = None

    def get(self, i):
        w, h = self.size
        while self.i < i:
            buf = self.proc.stdout.read(w * h * 3)
            if len(buf) < w * h * 3:
                break
            self.frame = Image.frombuffer("RGB", (w, h), buf, "raw", "RGB", 0, 1)
            self.i += 1
        return self.frame

    def close(self):
        try:
            self.proc.kill()
        except Exception:
            pass


class Flipbook:
    """An X-ray sequence (N, s, s) uint8 played as frames."""

    def __init__(self, path):
        self.a = np.load(path)
        self.n = len(self.a)

    def at(self, k, size=None):
        """k in 0..1 through the sequence."""
        i = int(clamp(k) * (self.n - 1) + 0.5)
        im = Image.fromarray(self.a[i]).convert("RGB")
        return im if size is None or im.size == (size, size) else im.resize((size, size), Image.BILINEAR)


def cover(im, w, h):
    """Resize and centre-crop to fill w x h."""
    s = max(w / im.width, h / im.height)
    im = im.resize((max(int(im.width * s + 0.5), w), max(int(im.height * s + 0.5), h)), Image.LANCZOS)
    x, y = (im.width - w) // 2, (im.height - h) // 2
    return im.crop((x, y, x + w, y + h))
