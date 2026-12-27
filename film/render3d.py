"""The film's two 3D sequences, drawn with PyVista (off screen) into film/cache/3d/.

    python film/render3d.py            # both sequences
    python film/render3d.py setup      # the simulated room being assembled, camera circling
    python film/render3d.py spine      # the turning spine with the three interventions' targets and needles
    python film/render3d.py spine --still 0.4   # one frame at 40 % of the sequence, as a PNG (for checking)

Both are drawn on white. spine.json holds, per frame, where each
target sits on screen, so scenes.py can hang labels on them.
"""
import argparse
import json
import subprocess
from pathlib import Path

import numpy as np
import pyvista as pv
import trimesh

HERE = Path(__file__).resolve().parent
CFG = json.loads((HERE / "config.json").read_text())
OUT = HERE / "cache" / "3d"
W, H, FPS = 1920, 1080, 30
GROUND = (1.0, 1.0, 1.0)


def ease_out(x):
    x = min(max(x, 0.0), 1.0)
    return 1 - (1 - x) ** 3


def ease_io(x):
    x = min(max(x, 0.0), 1.0)
    return 4 * x ** 3 if x < 0.5 else 1 - (-2 * x + 2) ** 3 / 2


def encoder(path):
    return subprocess.Popen(["ffmpeg", "-v", "error", "-y", "-f", "rawvideo", "-pix_fmt", "rgb24", "-s", f"{W}x{H}", "-r", str(FPS), "-i", "-",
                             "-c:v", "libx264", "-crf", "12", "-preset", "medium", "-pix_fmt", "yuv420p", str(path)], stdin=subprocess.PIPE)


def run(plotter, draw, seconds, path, still=None):
    """draw(t) poses the scene; every frame goes to `path` (or one frame to a PNG beside it)."""
    n = int(seconds * FPS)
    if still is not None:
        info = draw(still * seconds)
        plotter.screenshot(str(path.with_suffix(".png")))
        return [info]
    enc, infos = encoder(path), []
    for i in range(n):
        infos.append(draw(i / FPS))
        enc.stdin.write(np.ascontiguousarray(plotter.screenshot(None)[..., :3]).tobytes())
    enc.stdin.close()
    enc.wait()
    return infos


def rot_z(deg):
    c, s = np.cos(np.radians(deg)), np.sin(np.radians(deg))
    m = np.eye(4)
    m[:2, :2] = [[c, -s], [s, c]]
    return m


# ------------------------------------------------------------------------------------------- the simulated room
def sim_setup(still=None, seconds=9.0):
    """Imaging ring and table first, then the robot arm, then the patient; the camera circles slowly."""
    s = CFG["sim_assets"]
    pl = pv.Plotter(off_screen=True, window_size=(W, H))
    pl.set_background(GROUND)
    pl.enable_anti_aliasing("ssaa")

    groups = {"ring": [], "table": [], "robot": [], "patient": []}

    def add(group, mesh, colour, **kw):
        a = pl.add_mesh(mesh, color=colour, smooth_shading=True, specular=kw.pop("specular", 0.25), specular_power=20, **kw)
        groups[group].append((a, np.array(a.GetPosition())))
        return a

    # the imaging ring: every part's mesh is already in the device frame (metres, z up, ring in the x-z plane)
    ring_c = None
    for f in sorted(Path(s["loopx_meshes"]).glob("*.stl")):
        m = pv.read(str(f))
        if f.name.startswith("ring"):
            b = m.bounds
            ring_c = np.array([(b[0] + b[1]) / 2, (b[2] + b[3]) / 2, (b[4] + b[5]) / 2])
        colour = (0.20, 0.21, 0.23) if "wheel" in f.name else (0.80, 0.81, 0.83) if not f.name.startswith(("detector", "source")) else (0.66, 0.70, 0.75)
        add("ring", m.compute_normals(feature_angle=50, split_vertices=True), colour)
    cx, cy, cz = ring_c

    # the table: a slab through the ring on a column beyond it
    top = cz - 0.26
    add("table", pv.Cube(center=(cx, cy + 0.02, top - 0.035), x_length=0.56, y_length=2.36, z_length=0.07), (0.20, 0.23, 0.28))
    add("table", pv.Cube(center=(cx, cy + 0.02, top - 0.085), x_length=0.50, y_length=2.30, z_length=0.03), (0.72, 0.74, 0.77))
    add("table", pv.Cube(center=(cx, cy + 0.98, (top - 0.1) / 2), x_length=0.30, y_length=0.36, z_length=top - 0.1), (0.72, 0.74, 0.77))
    add("table", pv.Cube(center=(cx, cy + 0.98, 0.03), x_length=0.62, y_length=0.80, z_length=0.06), (0.30, 0.32, 0.36))

    # the patient: the simulator's prone mannequin (x right, y towards the head, z up; lumbar spine at the ring's centre)
    h = np.load(s["human"], allow_pickle=True)
    v = h["vertices"].astype(float)
    lumbar = float(h["spine"][1][1])
    v = np.c_[v[:, 0] + cx, v[:, 1] - lumbar + cy, v[:, 2] + top]
    body = pv.PolyData(v, np.c_[np.full(len(h["faces"]), 3), h["faces"]].ravel())
    add("patient", body.compute_normals(), (0.78, 0.74, 0.70), specular=0.1)
    back = v[(np.abs(v[:, 1] - cy) < 0.04) & (np.abs(v[:, 0] - cx - 0.04) < 0.04)][:, 2].max()

    # the arm, in the pose the simulator starts from, turned to reach across the table to the back
    st = json.loads(Path(s["ur5_state"]).read_text())["mesh_transforms"]
    tip = np.array(st["needle_tip"]).reshape(4, 4)[:3, 3]
    turn = rot_z(128 - np.degrees(np.arctan2(tip[1], tip[0])))          # reach in through the ring, from beside the table
    want = np.array([cx + 0.05, cy - 0.06, back + 0.05])
    base = np.eye(4)
    base[:3, 3] = want - (turn @ np.r_[tip, 1])[:3]
    world = base @ turn
    parts = {"base_link": "base", "shoulder_link": "shoulder", "upper_arm_link": "upperarm", "forearm_link": "forearm",
             "wrist_1_link": "wrist1", "wrist_2_link": "wrist2", "wrist_3_link": "wrist3"}
    for link, name in parts.items():
        m = trimesh.load(Path(s["ur5_meshes"]) / f"{name}.stl")
        m.apply_scale(0.001)
        m.apply_transform(world @ np.array(st[link]).reshape(4, 4))
        add("robot", pv.wrap(m).compute_normals(feature_angle=40, split_vertices=True), (0.62, 0.68, 0.74), specular=0.5)
    for link, name, colour in (("needle_attachment", "needle_attachment", (0.25, 0.27, 0.30)), ("needle", "needle", (0.92, 0.92, 0.95)),
                               ("needle_handle", "needle_handle", (1.0, 0.69, 0.13))):
        m = trimesh.load(Path(s["needle_meshes"]) / f"{name}.stl")
        m.apply_scale(0.001)
        m.apply_transform(world @ np.array(st[link]).reshape(4, 4))
        add("robot", pv.wrap(m), colour)
    bz = base[2, 3]
    add("robot", pv.Cube(center=(base[0, 3], base[1, 3], bz / 2), x_length=0.42, y_length=0.42, z_length=bz), (0.26, 0.28, 0.32))

    # floor: a pale disc with a faint grid
    floor = pv.Disc(center=(cx, cy, -0.002), inner=0, outer=6.0, r_res=1, c_res=96)
    pl.add_mesh(floor, color=(0.955, 0.957, 0.96), lighting=False)
    lines = []
    for k in np.arange(-5.0, 5.01, 0.5):
        r = np.sqrt(max(25.0 - k * k, 0))
        lines += [pv.Line((cx + k, cy - r, 0), (cx + k, cy + r, 0)), pv.Line((cx - r, cy + k, 0), (cx + r, cy + k, 0))]
    pl.add_mesh(pv.merge(lines), color=(0.87, 0.88, 0.90), line_width=1.2, lighting=False)

    pl.remove_all_lights()
    for pos, k in (((cx + 3, cy - 4, 5), 0.78), ((cx - 4, cy - 2, 3), 0.42), ((cx, cy + 4, 2.5), 0.35), ((cx + 4, cy - 1, 0.6), 0.35), ((cx - 1, cy - 5, 0.8), 0.3)):
        light = pv.Light(position=pos, focal_point=(cx, cy, 0.9), intensity=k)
        pl.add_light(light)
    try:
        pl.enable_ssao(radius=0.25, bias=0.01, kernel_size=64)
    except Exception:
        pass

    start = {"ring": 0.2, "table": 1.1, "robot": 3.2, "patient": 5.4}       # when each part comes down into place

    def draw(t):
        for g, items in groups.items():
            k = ease_out((t - start[g]) / 1.1)
            for a, p0 in items:
                a.SetVisibility(t >= start[g])
                a.SetPosition(p0[0], p0[1], p0[2] + (1 - k) * 3.2)       # lowered in from above the frame
        az = np.radians(-78 + 62 * (t / seconds))
        dist, height = 4.7 - 0.5 * ease_io(t / seconds), 2.25 - 0.25 * (t / seconds)
        pl.camera.position = (cx + dist * np.cos(az), cy + dist * np.sin(az), height)
        pl.camera.focal_point = (cx + 0.1, cy + 0.05, 0.86)
        pl.camera.SetWindowCenter(-0.26, 0.0)            # the room sits right of centre; the title is lower left
        pl.camera.up = (0, 0, 1)
        pl.camera.view_angle = 30
        pl.camera.clipping_range = (0.3, 40.0)            # fixed: the first frames hold only the floor
        pl.render()
        return {}

    OUT.mkdir(parents=True, exist_ok=True)
    run(pl, draw, seconds, OUT / "setup.mp4", still)
    pl.close()


# ------------------------------------------------------------------------------------------- the turning spine
ORDER = ("fji", "tfesi", "va")                 # one turn each
ROI_COLOUR = {k: tuple(v / 255 for v in iv["colour"]) for iv in CFG["interventions"] for k in [iv["key"]]}
SPIN = 6.0                                     # seconds per turn


def _line(path):
    """(start, target) of a planned needle line, from a Slicer markup (.mrk.json or .fcsv); mm, LPS."""
    p = Path(path)
    if p.suffix == ".fcsv":
        pts = [np.array(l.split(",")[1:4], float) for l in p.read_text().splitlines() if l and not l.startswith("#")]
    else:
        pts = [np.array(c["position"], float) for c in json.loads(p.read_text())["markups"][0]["controlPoints"]]
    return pts[0], pts[1]


def _tube(a, b, radius):
    return pv.Cylinder(center=(a + b) / 2, direction=b - a, radius=radius, height=float(np.linalg.norm(b - a)), resolution=40)


def spine(still=None):
    """Lumbar spine turning about its own axis on white. Turn 1: facet joint; turn 2: transforaminal; turn 3:
    transpedicular. In each turn the target lights up and the needle is aimed and placed."""
    s = CFG["spine_case"]
    pl = pv.Plotter(off_screen=True, window_size=(W, H))
    pl.set_background("white")
    pl.enable_anti_aliasing("ssaa")
    bones = {}
    for lv in s["levels"]:
        m = pv.read(str(Path(s["meshes"]) / f"vertebrae_{lv}.stl")).smooth(n_iter=40, relaxation_factor=0.08).compute_normals()
        bones[lv] = pl.add_mesh(m, color=(0.93, 0.89, 0.81), smooth_shading=True, specular=0.18, specular_power=12)
    allb = pv.merge([a.GetMapper().GetInput() for a in bones.values()]).bounds
    c = np.array([(allb[0] + allb[1]) / 2, (allb[2] + allb[3]) / 2 - 12, (allb[4] + allb[5]) / 2])
    height = allb[5] - allb[4]

    items = {}
    for key in ORDER:
        col = ROI_COLOUR[key]
        a, b = _line(s[key]["line"])
        d = (b - a) / np.linalg.norm(b - a)
        if key == "va":                                   # the corridor through the pedicle; the needle stops inside the body
            roi = [pl.add_mesh(_tube(a - 4 * d, a + 0.62 * (b - a), 3.4), color=col, opacity=0.85, smooth_shading=True)]
            target, back = a + 0.72 * (b - a), a - 75 * d
        else:
            roi = [pl.add_mesh(pv.read(p).extract_surface().compute_normals(), color=col, smooth_shading=True, specular=0.4) for p in s[key]["roi"]]
            if key == "tfesi":                            # the safe zone is a few millimetres wide: ring it so it reads
                roi.append(pl.add_mesh(pv.Sphere(radius=5.0, center=b), color=col, opacity=0.45, smooth_shading=True))
            target, back = b, a - 25 * d
        halo = pl.add_mesh(pv.Sphere(radius=11.0, center=target if key != "va" else a + 0.3 * (b - a)), color=col, opacity=0.25, smooth_shading=True)
        shaft = pl.add_mesh(_tube(np.zeros(3), -130 * d, 1.0), color=(0.25, 0.27, 0.30), smooth_shading=True, specular=0.8)
        hub = pl.add_mesh(_tube(-130 * d, -152 * d, 3.6), color=(1.0, 0.69, 0.13), smooth_shading=True)
        items[key] = dict(roi=roi, halo=halo, needle=(shaft, hub), target=target, back=back, mark=target if key != "va" else a + 0.3 * (b - a))

    pl.remove_all_lights()
    lights = [pv.Light(light_type="camera light", position=p, intensity=k) for p, k in (((0.5, 0.8, 1), 0.85), ((-1, 0.2, 0.6), 0.45), ((0.3, -0.8, 0.3), 0.25))]
    for l in lights:
        pl.add_light(l)
    try:
        pl.enable_ssao(radius=14, bias=0.5, kernel_size=64)
    except Exception:
        pass
    dist = height * 2.75
    seconds = SPIN * len(ORDER)

    def draw(t):
        n = min(int(t // SPIN), len(ORDER) - 1)
        u = (t - n * SPIN) / SPIN                        # 0..1 within this turn
        for j, key in enumerate(ORDER):
            it = items[key]
            on = j == n
            show = ease_out((u - 0.08) / 0.14) * (1 - ease_io((u - 0.90) / 0.10)) if on else 0.0
            for a in it["roi"] + [it["halo"]]:
                a.SetVisibility(show > 0.01)
            for a in it["roi"]:
                a.GetProperty().SetOpacity(show * (0.85 if key == "va" else 1.0) if len(it["roi"]) == 1 or a is not it["roi"][-1] or key != "tfesi" else show * 0.45)
            it["halo"].GetProperty().SetOpacity(0.28 * show * (0.7 + 0.3 * np.sin(t * 5)))
            k = ease_io((u - 0.24) / 0.30)               # the needle comes in along its line and stops at the target
            tip = it["back"] + (it["target"] - it["back"]) * k
            vis = on and 0.20 < u < 0.985
            for a in it["needle"]:
                a.SetVisibility(vis)
                a.SetPosition(*tip)
                a.GetProperty().SetOpacity(min(1.0, (u - 0.20) / 0.05) * (1 - ease_io((u - 0.92) / 0.06)))
            if key == "va":                               # let the corridor show through the bone
                bones[s["va"]["level"]].GetProperty().SetOpacity(1 - 0.5 * show)
        phi = np.radians(-35 + 360 * t / SPIN)
        pl.camera.position = tuple(c + dist * np.array([np.cos(phi) * 0.97, np.sin(phi) * 0.97, 0.24]))
        pl.camera.focal_point = tuple(c)
        pl.camera.up = (0, 0, 1)
        pl.camera.view_angle = 24
        pl.camera.SetWindowCenter(-0.36, 0.0)            # the spine sits right of centre; the left is for type
        pl.render()
        key = ORDER[n]
        r = pl.renderer
        r.SetWorldPoint(*items[key]["mark"], 1.0)
        r.WorldToDisplay()
        x, y, _ = r.GetDisplayPoint()
        k = W / pl.window_size[0]
        facing = float(np.dot(items[key]["mark"] - c, np.array(pl.camera.position) - c) > 0)
        return {"turn": n, "u": u, "x": x * k, "y": H - y * k, "facing": facing}

    OUT.mkdir(parents=True, exist_ok=True)
    infos = run(pl, draw, seconds, OUT / "spine.mp4", still)
    if still is None:
        (OUT / "spine.json").write_text(json.dumps({"order": ORDER, "spin": SPIN, "frames": infos}))
    pl.close()


if __name__ == "__main__":
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("which", nargs="*", default=["setup", "spine"])
    ap.add_argument("--still", type=float)
    a = ap.parse_args()
    if "setup" in a.which:
        sim_setup(a.still)
    if "spine" in a.which and "spine" in globals():
        globals()["spine"](a.still)
