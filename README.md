# Self-improving AI Successfully Performs Spine Interventions — project site

Static, self-contained project page. No build step and no external dependencies.

`assets/videos/film.mp4` is a smaller encode of `film/out/film.mp4`, and `real_tfesi_procedure.mp4`
is the film's closing time-lapse (`film/cache/reels/here.mp4`). Re-export both after rebuilding the film.

```
index.html            the page
assets/style.css      styles, in the look of the film (serif titles, mono labels, square frames with corner marks)
assets/site.js        index highlighting, approach animation, result tabs and per-run panels, lightbox, film overlay
assets/fonts/         Instrument Serif, IBM Plex Sans and IBM Plex Mono (subset WOFF2, SIL Open Font License)
assets/figures/       paper figures (WebP, max 2400 px wide), logos, photos
assets/runs/          result images for each real roll-out (shown when a table row is clicked)
assets/videos/        the film (film.mp4), the opening time-lapse and the roll-out clips (H.264), with posters
film/                 generator for the film; see film/README.md
```

## Preview locally

```
python3 -m http.server 8000
# open http://localhost:8000
```

## Publish

The page is marked `noindex` and the repo is private while the paper is unpublished.
To go live: make the repo public, enable GitHub Pages (Settings → Pages → deploy from
`main`, root), remove the `<meta name="robots">` line in `index.html`, and replace the
"coming soon" Paper button with a link.
