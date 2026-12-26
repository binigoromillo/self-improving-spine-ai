(() => {
const $ = (s, r = document) => r.querySelector(s);
const $$ = (s, r = document) => [...r.querySelectorAll(s)];
const reduced = matchMedia('(prefers-reduced-motion: reduce)').matches;

/* ---------- index: highlight the section in view ---------- */
const links = $$('.toc a');
const secs = links.map(a => $(a.getAttribute('href')));
function spy() {
  const y = innerHeight * 0.35;
  let k = -1;
  secs.forEach((s, i) => { if (s.getBoundingClientRect().top <= y) k = i; });
  links.forEach((a, i) => a.classList.toggle('on', i === k));
}
addEventListener('scroll', spy, { passive: true }); addEventListener('resize', spy); spy();

/* ---------- figures appear when reached ---------- */
const io = new IntersectionObserver(es => es.forEach(e => {
  if (e.isIntersecting) { e.target.classList.add('in'); io.unobserve(e.target); }
}), { threshold: 0.15 });
$$('.reveal').forEach(el => io.observe(el));
$$('.dots').forEach(d => {
  const ok = +d.dataset.ok, n = +d.dataset.n;
  d.innerHTML = Array.from({ length: n }, (_, i) => `<i class="${i < ok ? '' : 'miss'}" style="transition-delay:${0.25 + i * 0.07}s"></i>`).join('');
  d.setAttribute('aria-label', `${ok} of ${n} successful`);
});

/* ---------- real deployment figure: first frame, then the frames, then the events one by one ---------- */
$$('.build').forEach(b => {
  // step -> seconds after the figure is reached: 0 photo, 1 frames and timeline, 2..7 events 1..6
  const at = k => k === 0 ? 0.2 : k === 1 ? 1.1 : 3.0 + (k - 2) * 1.0;
  new IntersectionObserver((es, o) => es.forEach(e => {
    if (!e.isIntersecting) return;
    $$('.bc', b).forEach(c => { c.style.transitionDelay = at(+c.dataset.k) + 's'; c.classList.add('off'); });
    setTimeout(() => b.classList.add('built'), reduced ? 0 : (at(7) + 0.8) * 1000);   // events can be enlarged once all are shown
    o.disconnect();
  }), { threshold: 0.5 }).observe(b);
});

/* ---------- approach: the pipeline figure builds itself and plays the roll-outs ---------- */
const stage = $('#stage'), fig = $('.stage-fig'), label = $('#stage-label');
const skipBtn = $('#stage-skip'), replayBtn = $('#stage-replay'), chips = $$('.chips button');
const covers = $$('.cv');
// rect: the screenshot inside the figure (fractions of the figure); src: the part of the video frame that sits on it
const CLIPS = {
  sim:  { v: $('#v-sim'),  rect: [0.0216, 0.154, 0.201, 0.583], src: [0.19, 0.0, 0.64, 1.0],     text: 'Simulation · transpedicular access, T12' },
  real: { v: $('#v-real'), rect: [0.702, 0.132, 0.877, 0.586],  src: [0.0104, 0.0556, 0.2917, 0.944], text: 'Real system · transpedicular access, L2 · 2×' },
};
const VW = (16 / 9) / (2400 / 1245), VX = (1 - VW) / 2;       // video box inside the stage, in stage widths
function geometry({ rect: [X0, Y0, X1, Y1], src: [u0, v0, u1, v1] }) {
  const s = Math.max((X1 - X0) / ((u1 - u0) * VW), (Y1 - Y0) / (v1 - v0));
  const Xc = (X0 + X1) / 2, Yc = (Y0 + Y1) / 2, uc = (u0 + u1) / 2, vc = (v0 + v1) / 2;
  const tx = Xc - VX - s * uc * VW, ty = Yc - s * vc;          // ty in stage heights
  const pc = x => (Math.max(0, x) * 100).toFixed(3) + '%';
  const l = (X0 - VX - tx) / s / VW, r = 1 - (X1 - VX - tx) / s / VW, t = (Y0 - ty) / s, b = 1 - (Y1 - ty) / s;
  const k = 1 / s;
  return {
    small: `translate(${(tx / VW * 100).toFixed(3)}%,${(ty * 100).toFixed(3)}%) scale(${s.toFixed(4)})`,
    clip: `inset(${pc(t)} ${pc(r)} ${pc(b)} ${pc(l)})`,
    zoom: `translate(${((0.5 - k * Xc) * 100).toFixed(3)}%,${((0.5 - k * Yc) * 100).toFixed(3)}%) scale(${k.toFixed(4)})`,
  };
}
let token = 0, current = null, skip = null;
const alive = t => t === token;
const wait = (ms, t) => new Promise(r => setTimeout(r, reduced ? 0 : ms)).then(() => { if (!alive(t)) throw 0; });
const show = (n, on = true) => covers.forEach(c => { if (+c.dataset.s <= n) c.classList.toggle('off', on); });
const step = n => chips.forEach(c => c.classList.toggle('on', +c.dataset.step === n));

function resetStage(revealed) {
  stage.classList.add('jump');
  covers.forEach(c => c.classList.toggle('off', +c.dataset.s <= revealed));
  fig.style.transform = ''; fig.style.opacity = '';
  Object.values(CLIPS).forEach(c => { c.v.pause(); c.v.classList.remove('show'); c.v.style.transform = ''; c.v.style.clipPath = ''; });
  stage.dataset.state = 'idle'; label.hidden = true; skipBtn.hidden = true; current = null;
  void stage.offsetWidth; stage.classList.remove('jump');
}
async function playClip(c, t) {
  const g = geometry(c), v = c.v;
  if (v.readyState < 2) {
    v.preload = 'auto'; v.load();
    await new Promise(r => { v.addEventListener('loadeddata', r, { once: true }); setTimeout(r, 6000); });
    if (!alive(t)) throw 0;
  }
  try { v.currentTime = 0; } catch (e) {}
  stage.classList.add('jump');
  v.style.transform = g.small; v.style.clipPath = g.clip;
  void stage.offsetWidth; stage.classList.remove('jump');
  v.classList.add('show'); current = c;
  await wait(650, t);
  v.style.transform = 'none'; v.style.clipPath = 'inset(0 0 0 0)';
  fig.style.transform = g.zoom; fig.style.opacity = 0; stage.dataset.state = 'clip';
  await wait(1350, t);
  label.textContent = c.text; label.hidden = false; skipBtn.hidden = false;
  await new Promise(r => {
    skip = r; v.addEventListener('ended', r, { once: true });
    v.play().catch(() => setTimeout(r, 1500));
  });
  skip = null; v.pause(); if (!alive(t)) throw 0;
  label.hidden = true; skipBtn.hidden = true;
  v.style.transform = g.small; v.style.clipPath = g.clip;
  fig.style.transform = ''; fig.style.opacity = ''; stage.dataset.state = 'idle';
  await wait(1350, t);
  v.classList.remove('show'); current = null;
  await wait(500, t);
}
async function run(from = 1) {
  const t = ++token; if (skip) skip();
  resetStage(from === 1 ? 0 : from === 2 ? 2 : 4);
  replayBtn.textContent = 'Restart';
  try {
    if (from <= 1) {
      step(1); await wait(300, t); show(1); await wait(1100, t); show(2); await wait(1400, t);
      await playClip(CLIPS.sim, t);
    }
    if (from <= 2) { step(2); show(3); await wait(1900, t); show(4); await wait(2600, t); }
    step(3); show(5); await wait(1100, t); show(6); await wait(1400, t);
    await playClip(CLIPS.real, t);
    step(0); replayBtn.textContent = 'Replay';
  } catch (e) { /* superseded by another run */ }
}
chips.forEach(c => c.addEventListener('click', () => run(+c.dataset.step)));
replayBtn.addEventListener('click', () => run(1));
skipBtn.addEventListener('click', () => skip && skip());
Object.values(CLIPS).forEach(c => c.v.addEventListener('click', () => { if (current === c && skip) c.v.paused ? c.v.play() : c.v.pause(); }));
if (reduced) { resetStage(6); }
else {
  let started = false;
  new IntersectionObserver(es => es.forEach(e => {
    if (e.isIntersecting && e.intersectionRatio >= 0.55 && !started) { started = true; run(1); }
    if (current && skip) e.isIntersecting ? current.v.play().catch(() => {}) : current.v.pause();
  }), { threshold: [0, 0.55] }).observe(stage);
  new IntersectionObserver((es, o) => es.forEach(e => {
    if (e.isIntersecting) { CLIPS.sim.v.preload = 'auto'; CLIPS.sim.v.load(); o.disconnect(); }
  }), { rootMargin: '800px' }).observe(stage);
}

/* ---------- simulation figure tabs ---------- */
$$('[data-fig]').forEach(b => b.addEventListener('click', () => {
  $$('[data-fig]').forEach(x => x.setAttribute('aria-selected', x === b));
  $$('[data-figpanel]').forEach(p => p.hidden = p.dataset.figpanel !== b.dataset.fig);
}));

/* ---------- real-world results: tabs and one roll-out per row ---------- */
// run -> [file, width, height, caption]
const RUNS = {"tfesi_s3_L1":[["tfesi_s3_L1_x0.webp",560,560,"Anteroposterior X-ray"],["tfesi_s3_L1_x1.webp",560,560,"Lateral X-ray"],["tfesi_s3_L1_ct.webp",1131,560,"CT after the run, axial slice at the needle tip"],["tfesi_s3_L1_r0.webp",547,560,"3D render, needle in red, Kambin's triangle in green"],["tfesi_s3_L1_r1.webp",547,560,"3D render, needle in red, Kambin's triangle in green, seen from above"]],"tfesi_s3_L2":[["tfesi_s3_L2_x0.webp",560,560,"Anteroposterior X-ray"],["tfesi_s3_L2_x1.webp",560,560,"Lateral X-ray"],["tfesi_s3_L2_ct.webp",1132,560,"CT after the run, axial slice at the needle tip"],["tfesi_s3_L2_r0.webp",547,560,"3D render, needle in red, Kambin's triangle in green"],["tfesi_s3_L2_r1.webp",547,560,"3D render, needle in red, Kambin's triangle in green, seen from above"]],"tfesi_s3_L3":[["tfesi_s3_L3_x0.webp",560,560,"Anteroposterior X-ray"],["tfesi_s3_L3_x1.webp",560,560,"Lateral X-ray"],["tfesi_s3_L3_ct.webp",1132,560,"CT after the run, axial slice at the needle tip"],["tfesi_s3_L3_r0.webp",547,560,"3D render, needle in red, Kambin's triangle in green"],["tfesi_s3_L3_r1.webp",547,560,"3D render, needle in red, Kambin's triangle in green, seen from above"]],"tfesi_s4_T12":[["tfesi_s4_T12_x0.webp",560,560,"Anteroposterior X-ray"],["tfesi_s4_T12_x1.webp",560,560,"Lateral X-ray"],["tfesi_s4_T12_ct.webp",757,346,"CT after the run, axial slice at the needle tip"],["tfesi_s4_T12_r0.webp",547,560,"3D render, needle in red, Kambin's triangle in green"],["tfesi_s4_T12_r1.webp",547,560,"3D render, needle in red, Kambin's triangle in green, seen from above"]],"tfesi_s4_L1":[["tfesi_s4_L1_x0.webp",560,560,"Anteroposterior X-ray"],["tfesi_s4_L1_x1.webp",560,560,"Lateral X-ray"],["tfesi_s4_L1_ct.webp",938,480,"CT after the run, axial slice at the needle tip"],["tfesi_s4_L1_r0.webp",547,560,"3D render, needle in red, Kambin's triangle in green"],["tfesi_s4_L1_r1.webp",547,560,"3D render, needle in red, Kambin's triangle in green, seen from above"]],"tfesi_s4_L2":[["tfesi_s4_L2_x0.webp",560,560,"Anteroposterior X-ray"],["tfesi_s4_L2_x1.webp",560,560,"Lateral X-ray"],["tfesi_s4_L2_r0.webp",547,560,"3D render, needle in red, Kambin's triangle in green"],["tfesi_s4_L2_r1.webp",547,560,"3D render, needle in red, Kambin's triangle in green, seen from above"]],"tfesi_s4_L3":[["tfesi_s4_L3_x0.webp",560,560,"Anteroposterior X-ray"],["tfesi_s4_L3_x1.webp",560,560,"Lateral X-ray"],["tfesi_s4_L3_ct.webp",994,480,"CT after the run, axial slice at the needle tip"],["tfesi_s4_L3_r0.webp",547,560,"3D render, needle in red, Kambin's triangle in green"],["tfesi_s4_L3_r1.webp",547,560,"3D render, needle in red, Kambin's triangle in green, seen from above"]],"fji_s3_L1":[["fji_s3_L1_x0.webp",560,560,"Anteroposterior X-ray"],["fji_s3_L1_x1.webp",560,560,"Oblique X-ray, 26°"],["fji_s3_L1_x2.webp",560,560,"Lateral X-ray"],["fji_s3_L1_ct.webp",1136,560,"CT after the run, axial slice at the needle tip"],["fji_s3_L1_r0.webp",547,560,"3D render, needle in red, facet surfaces in orange"],["fji_s3_L1_r1.webp",547,560,"3D render, needle in red, facet surfaces in orange, seen from above"]],"fji_s3_L2":[["fji_s3_L2_x0.webp",560,560,"Anteroposterior X-ray"],["fji_s3_L2_x1.webp",560,560,"Oblique X-ray, 17°"],["fji_s3_L2_x2.webp",560,560,"Oblique X-ray, 35°"],["fji_s3_L2_x3.webp",560,560,"Lateral X-ray"],["fji_s3_L2_ct.webp",1129,560,"CT after the run, axial slice at the needle tip"],["fji_s3_L2_r0.webp",547,560,"3D render, needle in red, facet surfaces in orange"],["fji_s3_L2_r1.webp",547,560,"3D render, needle in red, facet surfaces in orange, seen from above"]],"fji_s3_L3":[["fji_s3_L3_x0.webp",560,560,"Oblique X-ray, 20°"],["fji_s3_L3_x1.webp",560,560,"Oblique X-ray, 40°"],["fji_s3_L3_x2.webp",560,560,"Lateral X-ray"],["fji_s3_L3_ct.webp",1135,560,"CT after the run, axial slice at the needle tip"],["fji_s3_L3_r0.webp",559,560,"3D render, needle in red"],["fji_s3_L3_r1.webp",559,560,"3D render, needle in red, seen from above"]],"fji_s3_L1left":[["fji_s3_L1left_x0.webp",560,560,"Lateral X-ray"],["fji_s3_L1left_ct.webp",1087,530,"CT after the run, axial slice at the needle tip"],["fji_s3_L1left_r0.webp",559,560,"3D render, needle in red"],["fji_s3_L1left_r1.webp",559,560,"3D render, needle in red, seen from above"]],"fji_s3_L2left":[["fji_s3_L2left_x0.webp",560,560,"Anteroposterior X-ray"],["fji_s3_L2left_x1.webp",560,560,"Oblique X-ray, 10°"],["fji_s3_L2left_x2.webp",560,560,"Lateral X-ray"],["fji_s3_L2left_ct.webp",1087,530,"CT after the run, axial slice at the needle tip"],["fji_s3_L2left_r0.webp",559,560,"3D render, needle in red"],["fji_s3_L2left_r1.webp",559,560,"3D render, needle in red, seen from above"]],"fji_s4_T12":[["fji_s4_T12_x0.webp",560,560,"Anteroposterior X-ray"],["fji_s4_T12_x1.webp",560,560,"Oblique X-ray, 20°"],["fji_s4_T12_x2.webp",560,560,"Oblique X-ray, 37°"],["fji_s4_T12_x3.webp",560,560,"Lateral X-ray"],["fji_s4_T12_ct.webp",986,480,"CT after the run, axial slice at the needle tip"],["fji_s4_T12_r0.webp",559,560,"3D render, needle in red"],["fji_s4_T12_r1.webp",559,560,"3D render, needle in red, seen from above"]],"fji_s4_L1":[["fji_s4_L1_x0.webp",560,560,"Anteroposterior X-ray"],["fji_s4_L1_x1.webp",560,560,"Oblique X-ray, 22°"],["fji_s4_L1_x2.webp",560,560,"Oblique X-ray, 40°"],["fji_s4_L1_x3.webp",560,560,"Lateral X-ray"],["fji_s4_L1_ct.webp",968,496,"CT after the run, axial slice at the needle tip"],["fji_s4_L1_r0.webp",559,560,"3D render, needle in red"],["fji_s4_L1_r1.webp",559,560,"3D render, needle in red, seen from above"]],"va_s1_L1":[["va_s1_L1_lat.webp",560,560,"Final lateral X-ray. Dashed: the needle line extended to the assumed tip (ring)"],["va_s1_L1_enf.webp",560,560,"Final X-ray along the needle: the needle is the dot in the ring, so its extended line is seen end-on"],["va_s1_L1_3dtop.webp",560,560,"3D render from above, needle after the assumed insertion"],["va_s1_L1_3dside.webp",560,560,"3D render of the same placement from the side"],["va_s1_L1.webp",1112,620,"Clearance score and tip placement, on the needle line extended into the vertebra"]],"va_s1_L2":[["va_s1_L2_lat.webp",560,560,"Final lateral X-ray. Dashed: the needle line extended to the assumed tip (ring)"],["va_s1_L2_enf.webp",560,560,"Final X-ray along the needle: the needle is the dot in the ring, so its extended line is seen end-on"],["va_s1_L2_3dtop.webp",560,560,"3D render from above, needle after the assumed insertion"],["va_s1_L2_3dside.webp",560,560,"3D render of the same placement from the side"],["va_s1_L2.webp",1112,620,"Clearance score and tip placement, on the needle line extended into the vertebra"]],"va_s1_L3":[["va_s1_L3_lat.webp",560,560,"Final lateral X-ray. Dashed: the needle line extended to the assumed tip (ring)"],["va_s1_L3_enf.webp",560,560,"Final X-ray along the needle: the needle is the dot in the ring, so its extended line is seen end-on"],["va_s1_L3_3dtop.webp",560,560,"3D render from above, needle after the assumed insertion"],["va_s1_L3_3dside.webp",560,560,"3D render of the same placement from the side"],["va_s1_L3.webp",1112,620,"Clearance score and tip placement, on the needle line extended into the vertebra"]],"va_s1_L4":[["va_s1_L4_lat.webp",560,560,"Final lateral X-ray. Dashed: the needle line extended to the assumed tip (ring)"],["va_s1_L4_enf.webp",560,560,"Final X-ray along the needle: the needle is the dot in the ring, so its extended line is seen end-on"],["va_s1_L4_3dtop.webp",560,560,"3D render from above, needle after the assumed insertion"],["va_s1_L4_3dside.webp",560,560,"3D render of the same placement from the side"],["va_s1_L4.webp",1112,620,"Clearance score and tip placement, on the needle line extended into the vertebra"]],"va_s2_L1":[["va_s2_L1_lat.webp",560,560,"Final lateral X-ray. Dashed: the needle line extended to the assumed tip (ring)"],["va_s2_L1_enf.webp",560,560,"Final X-ray along the needle: the needle is the dot in the ring, so its extended line is seen end-on"],["va_s2_L1_3dtop.webp",560,560,"3D render from above, needle after the assumed insertion"],["va_s2_L1_3dside.webp",560,560,"3D render of the same placement from the side"],["va_s2_L1.webp",1112,620,"Clearance score and tip placement, on the needle line extended into the vertebra"]],"va_s2_L2":[["va_s2_L2_lat.webp",560,560,"Final lateral X-ray. Dashed: the needle line extended towards the assumed tip, which lies outside this image"],["va_s2_L2_enf.webp",560,560,"Final X-ray along the needle: the needle is the dot in the ring, so its extended line is seen end-on"],["va_s2_L2_3dtop.webp",560,560,"3D render from above, needle after the assumed insertion"],["va_s2_L2_3dside.webp",560,560,"3D render of the same placement from the side"],["va_s2_L2.webp",1112,620,"Clearance score and tip placement, on the needle line extended into the vertebra"]],"va_s2_L3":[["va_s2_L3_lat.webp",560,560,"Final lateral X-ray. Dashed: the needle line extended to the assumed tip (ring)"],["va_s2_L3_enf.webp",560,560,"Final X-ray along the needle: the needle is the dot in the ring, so its extended line is seen end-on"],["va_s2_L3_3dtop.webp",560,560,"3D render from above, needle after the assumed insertion"],["va_s2_L3_3dside.webp",560,560,"3D render of the same placement from the side"],["va_s2_L3.webp",1112,620,"Clearance score and tip placement, on the needle line extended into the vertebra"]],"va_s2_L4":[["va_s2_L4_lat.webp",560,560,"Final lateral X-ray. Dashed: the needle line extended to the assumed tip (ring)"],["va_s2_L4_enf.webp",560,560,"Final X-ray along the needle: the needle is the dot in the ring, so its extended line is seen end-on"],["va_s2_L4_3dtop.webp",560,560,"3D render from above, needle after the assumed insertion"],["va_s2_L4_3dside.webp",560,560,"3D render of the same placement from the side"],["va_s2_L4.webp",1112,620,"Clearance score and tip placement, on the needle line extended into the vertebra"]],"va_s2_T12":[["va_s2_T12_lat.webp",560,560,"Final lateral X-ray. Dashed: the needle line extended to the assumed tip (ring)"],["va_s2_T12_enf.webp",560,560,"Final X-ray along the needle: the needle is the dot in the ring, so its extended line is seen end-on"],["va_s2_T12_3dtop.webp",560,560,"3D render from above, needle after the assumed insertion"],["va_s2_T12_3dside.webp",560,560,"3D render of the same placement from the side"],["va_s2_T12.webp",1112,620,"Clearance score and tip placement, on the needle line extended into the vertebra"]]};
const NOTES = {
  tfesi_s4_L2: 'No CT was taken after this run; the needle was triangulated from the X-rays of the run.',
  va: 'The robot cannot drive a needle through bone, so the needle stops outside the patient. The dashed line and the renders show it advanced along its own line to three quarters of the depth of the vertebral body, the placement on which both scores are computed.',
};
function selectRun(tr) {
  const panel = tr.closest('.res'), key = tr.dataset.run, tiles = RUNS[key] || [];
  $$('tbody tr').forEach(x => x.classList.toggle('on', x === tr));
  const cells = $$('td:not([rowspan])', tr), ok = !!$('.ok', tr);
  $('#run-title').textContent = `${panel.dataset.name} · specimen ${tr.dataset.spec}, ${cells[0].textContent}`;
  $('#run-facts').innerHTML = `<span class="${ok ? 'ok' : 'no'}">${ok ? '✓ clinical success' : '✕ not a clinical success'}</span>`;
  const box = $('#run-tiles');
  const kind = f => /_(x\d+|lat|enf)\./.test(f) ? 'X-rays' : /_ct\./.test(f) ? 'CT slices' : /_(r\d+|3d\w+)\./.test(f) ? 'Renders' : 'Scores';
  let i = 0;
  box.innerHTML = ['X-rays', 'CT slices', 'Renders', 'Scores'].map(g => {
    const ts = tiles.filter(t => kind(t[0]) === g);
    return ts.length ? `<div class="run-group"><h5>${g}</h5><div class="run-row">` + ts.map(([f, w, h, cap]) =>
      `<figure style="animation-delay:${i++ * 60}ms"><img loading="lazy" width="${w}" height="${h}" src="assets/runs/${f}" alt="${cap}"><figcaption>${cap}</figcaption></figure>`).join('') + '</div></div>' : '';
  }).join('');
  const note = NOTES[key] || (key.startsWith('va') ? NOTES.va : '');
  $('#run-note').textContent = note; $('#run-note').hidden = !note;
}
$$('tbody tr[data-run]').forEach(tr => {
  tr.addEventListener('click', () => selectRun(tr));
  tr.addEventListener('keydown', e => { if (e.key === 'Enter' || e.key === ' ') { e.preventDefault(); selectRun(tr); } });
});
$$('[data-res]').forEach(b => b.addEventListener('click', () => {
  $$('[data-res]').forEach(x => x.setAttribute('aria-selected', x === b));
  $$('[data-panel]').forEach(p => p.hidden = p.dataset.panel !== b.dataset.res);
  selectRun($(`[data-panel="${b.dataset.res}"] tbody tr`));
}));
selectRun($('.res:not([hidden]) tbody tr'));

/* ---------- lightbox, copy ---------- */
const lb = $('#lightbox');
document.addEventListener('click', e => {
  const hot = e.target.closest('.hot');
  const img = hot ? $('img', hot.closest('.build')) : e.target.closest('.fig img'); if (!img) return;
  $('img', lb).src = img.currentSrc || img.src; $('img', lb).alt = img.alt; lb.hidden = false;
});
lb.addEventListener('click', () => lb.hidden = true);
/* the film opens in an overlay; without JS the button is a plain link to the file */
const fb = $('#filmbox'), film = $('video', fb), hero = $('.hero-clip video');
const closeFilm = () => { if (fb.hidden) return; film.pause(); fb.hidden = true; hero.play().catch(() => {}); };
$$('[data-film]').forEach(a => a.addEventListener('click', e => {
  e.preventDefault(); fb.hidden = false; hero.pause(); film.play().catch(() => {}); $('button', fb).focus();
}));
fb.addEventListener('click', e => { if (e.target !== film) closeFilm(); });
document.addEventListener('keydown', e => { if (e.key === 'Escape') { lb.hidden = true; closeFilm(); } });
$('#copy').addEventListener('click', e => {
  navigator.clipboard.writeText($('#bibtex').textContent).then(() => {
    e.target.textContent = 'Copied'; setTimeout(() => e.target.textContent = 'Copy', 1500);
  });
});
})();
