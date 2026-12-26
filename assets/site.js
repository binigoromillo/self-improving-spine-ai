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
/* the film buttons jump to the film in section 2 and start it */
const film = $('#film');
$$('[data-film]').forEach(a => a.addEventListener('click', () => { film.play().catch(() => {}); }));
document.addEventListener('keydown', e => { if (e.key === 'Escape') lb.hidden = true; });
$('#copy').addEventListener('click', e => {
  navigator.clipboard.writeText($('#bibtex').textContent).then(() => {
    e.target.textContent = 'Copied'; setTimeout(() => e.target.textContent = 'Copy', 1500);
  });
});
})();
