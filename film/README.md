# Film

A two-minute film about the project, drawn frame by frame in Python from the real recordings, the real X-rays,
the run logs and the simulator's 3D models. Nothing is edited by hand, so it can be re-rendered after any change.

## Run it

```bash
python film/prep.py        # once, about a minute: X-rays, shots cut from the room recordings, paper titles, figures
python film/render3d.py    # once, about a minute: the two 3D sequences
python film/build.py       # about a minute: film/out/film.mp4 (1920x1080, 30 fps, with music)
```

Needs Python with numpy, pillow, scipy, pydicom, scikit-image, pyvista and trimesh, and `ffmpeg` on the path.
`film/cache/` and `film/out/` are not committed.

Useful while editing:

```bash
python film/build.py --only tissue        # one scene, to film/out/scene_tissue.mp4
python film/build.py --stills --at 0.6    # one frame per scene, to film/out/stills/
python film/build.py --music track.mp3    # your own (licensed) track instead of the generated one
python film/prep.py --force reels         # re-cut the shots after changing them in config.json
python film/render3d.py spine --still 0.4 # one frame of a 3D sequence, as a PNG
```

## The parts

| # | Scene (`--only` name) | What it shows |
|---|---|---|
| 1 | `open` | "Real interventional autonomy": one unbroken take of a transpedicular run, a time-lapse that slows down whenever a robot moves (`reels.open.ramp`), beside the working X-ray and the agent's commands |
| 2 | `tissue` | "On real human tissue": camera above the skin, side-view X-rays below it, the needle advancing in both |
| 3 | `robots` | "Orchestrating two robots simultaneously": the imaging ring turns, then the arm moves the needle |
| 4 | `zero` | "With zero real demonstrations": the simulated room is assembled while the camera circles |
| 5 | `how` | "This is how it works": four-step diagram; the camera goes into each step and back out. Step 1 shows the title pages of the literature PDFs (`cache/papers/`); step 3 shows the rewritten instructions and then the toolkit the agent wrote (`harness_tools`) |
| 6 | `spine` | Three interventions: a turning spine, each target lit and the needle placed |
| 7 | `rollouts` | "Every real roll-out": all 23 runs' X-rays with their outcome |
| 8 | `conditions` | "Even under challenging conditions": three conditions one after another, each as the picture the agent met and the picture after its answer (`conditions` in `config.json`). `condition_labels` writes the agent's reading of the levels onto its own pictures |
| 9 | `here` | "A fully autonomous approach for robotic interventions": wide time-lapse of one whole transforaminal run, cut from every larger ring and needle move in the log, with the run clock |
| 10 | `end` | Title, authors, logos |

## Files

| File | What it holds |
|---|---|
| `config.json` | Every path, the shots (`reels`: recording, crop, start/end seconds, speed), run lists, authors |
| `scenes.py` | The ten scenes: wording, layout, timing. `SCENES` at the bottom sets the order |
| `engine.py` | The look: colours, typefaces, titles, panels, footage readers |
| `prep.py` | Builds `cache/` from the raw data |
| `render3d.py` | Draws the simulated room and the turning spine with PyVista |
| `music.py` | The generated music bed (follows the scene list) |
| `build.py` | Renders the scenes and adds the music |
| `fonts/` | Instrument Serif, IBM Plex Sans, IBM Plex Mono (SIL Open Font License, texts included) |

## Notes

- **Timing of the real shots.** The room recordings and the run logs share a clock, so a shot's seconds in
  `config.json` can be read against `hardware_log.jsonl` (recording time = log time − recording start). The needle
  moves about 12 s before its `move_needle` log line and the ring stops about 2 s before its `move_LX` line.
- **Part 2 pairing.** Each camera piece is one 10 mm needle step. Under it, the side-view X-ray taken after that
  step is uncovered from the skin down as far as the needle has come (`tissue.steps` in `config.json` says which
  X-ray belongs to which step). The X-rays are high-pass filtered and turned so the skin is the top edge.
- **Part 6 geometry.** The spine is a simulator case (`spine_case`), not a specimen; targets and needle lines are
  that case's planned ones.
- **Music** is synthesised and plain. For a release, use a licensed track with `--music`.
- The end card shows a link only if `url` in `config.json` is set.

`python build.py --only hero` renders the homepage's opening loop (`out/scene_hero.mp4`); it is not part of the film.
