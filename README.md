# Self-improving AI Successfully Performs Spine Interventions — project site

Static, self-contained project page. No build step and no external dependencies.

```
index.html            the page
assets/style.css      styles (palette taken from the paper figures)
assets/site.js        clip switcher, before/after chart, result tabs, lightbox
assets/figures/       paper figures (WebP, max 2400 px wide)
assets/videos/        roll-out clips (H.264, 1600 px wide) and posters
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
"coming soon" Paper / Code buttons with links.
