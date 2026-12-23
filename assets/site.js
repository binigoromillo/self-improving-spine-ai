(() => {
const $ = (s, r = document) => r.querySelector(s);
const $$ = (s, r = document) => [...r.querySelectorAll(s)];
const fmt = t => `${Math.floor(t / 60)}:${String(Math.floor(t % 60)).padStart(2, '0')}`;

/* ---------- clips ---------- */
const CLIPS = [
  { file: 'sim_transpedicular_T12',
    title: 'Transpedicular access · simulation, T12 left',
    text: 'A simulated roll-out in the physics-based operating room: survey, orientation of the needle onto the planned axis, and insertion into the vertebral body. The ground-truth panel is hidden from the agent. This replay comes from the model comparison and shows Claude Opus 5.5; all other experiments use Claude Fable 5.2.',
    steps: [] },
  { file: 'real_transpedicular_L2',
    title: 'Transpedicular access · ex vivo, L2 right',
    text: 'An 80-minute autonomous run condensed to ten steps, each shown at 2×. The robot cannot drive a needle through bone, so the needle stops at the skin, aligned with the planned path through the pedicle. Closing X-rays measure where it ended.',
    steps: [[0,'Initial survey: find L2 and the needle'],[4,'Centre the Loop-X on L2'],[8,'Lateral view: depth and needle height'],[16,'Needle calibration'],[25.5,'Oblique view of the pedicle'],[29.5,'Orient the needle'],[33.5,'Move the needle onto the plan'],[60.5,'Re-measure and correct'],[73,'Approach along the needle axis'],[91,'Closing views']] },
  { file: 'real_tfesi_L2',
    title: "Transforaminal epidural injection through Kambin's triangle · ex vivo, L2 right",
    text: 'A two-hour autonomous run condensed to ten steps, each shown at 2×. The agent calibrates the needle with a test move, finds its own oblique working view, detects that the needle drifts in tissue, withdraws and re-aims.',
    steps: [[0,'Survey: centre the L2-L3 disc'],[10.5,'Needle calibration by a test move'],[20.5,'Squaring the disc, oblique working view'],[42,'Turning the needle onto the beam'],[51,'Carrying the needle over the target'],[63,'Fine aim: needle end-on'],[80,'Testing the advance direction in the air'],[94.5,'Skin entry and first checks'],[109.5,'Drift in tissue: withdraw and re-aim'],[127,'Final approach under AP and lateral']] },
];
const video = $('#clip');
function loadClip(i, play) {
  const c = CLIPS[i];
  video.poster = `assets/videos/${c.file}.jpg`;
  video.src = `assets/videos/${c.file}.mp4`;
  $('#clip-title').textContent = c.title;
  $('#clip-text').textContent = c.text;
  $('#clip-steps').innerHTML = c.steps.map(([t, s]) =>
    `<li><button type="button" data-t="${t}"><time>${fmt(t)}</time><span>${s}</span></button></li>`).join('');
  setRate(1);
  if (play) video.play().catch(() => {});
}
function setRate(r) {
  video.playbackRate = r;
  $$('.speed button').forEach(b => b.classList.toggle('on', +b.dataset.rate === r));
}
$$('[data-clip]').forEach(b => b.addEventListener('click', () => {
  $$('[data-clip]').forEach(x => x.setAttribute('aria-selected', x === b));
  loadClip(+b.dataset.clip, true);
}));
$$('.speed button').forEach(b => b.addEventListener('click', () => setRate(+b.dataset.rate)));
$('#clip-steps').addEventListener('click', e => {
  const b = e.target.closest('button'); if (!b) return;
  video.currentTime = +b.dataset.t; video.play().catch(() => {});
});
loadClip(0, false);

/* ---------- real-world result tabs ---------- */
$$('[data-res]').forEach(b => b.addEventListener('click', () => {
  $$('[data-res]').forEach(x => x.setAttribute('aria-selected', x === b));
  $$('[data-panel]').forEach(p => p.hidden = p.dataset.panel !== b.dataset.res);
}));
$$('.dots').forEach(d => {
  const ok = +d.dataset.ok, n = +d.dataset.n;
  d.innerHTML = Array.from({ length: n }, (_, i) => `<i class="${i < ok ? '' : 'miss'}"></i>`).join('');
  d.setAttribute('aria-label', `${ok} of ${n} successful`);
});

/* ---------- paired slope chart ---------- */
// [set, intervention, case, level, side, failed_before, score_before, score_after]
const DATA = [["main","va","103114","L1","left",0,0.74,0.722],["main","va","136409","L2","right",0,0.808,0.822],["main","va","102526","L3","left",0,0.568,0.767],["main","va","110085","L4","right",0,0.494,0.804],["main","va","107190","L5","left",1,0.0,0.677],["main","fji","110628","L1","left",0,0.799,1.0],["main","fji","113546","L2","left",0,1.0,1.0],["main","fji","115423","L3","left",0,1.0,0.523],["main","fji","101367","L4","right",1,0.0,0.194],["main","fji","107708","L5","right",0,0.307,1.0],["main","kambin","188887","L1","right",0,1.0,1.0],["main","kambin","105318","L2","right",0,1.0,1.0],["main","kambin","106012","L3","left",0,1.0,0.971],["main","kambin","112092","L4","right",0,0.023,0.804],["va20","va","103114","L1","left",0,0.74,0.722],["va20","va","106991","L1","left",0,0.643,0.746],["va20","va","111165","L1","left",0,0.596,0.592],["va20","va","115002","L1","right",0,0.678,0.797],["va20","va","100733","L2","right",0,0.561,0.778],["va20","va","109462","L2","right",0,0.644,0.892],["va20","va","116504","L2","left",0,0.632,0.785],["va20","va","136409","L2","right",0,0.808,0.822],["va20","va","102526","L3","left",0,0.568,0.767],["va20","va","110378","L3","left",0,0.668,0.833],["va20","va","112915","L3","right",1,0.0,0.844],["va20","va","114599","L3","left",0,0.517,0.581],["va20","va","104130","L4","left",0,0.347,0.371],["va20","va","110085","L4","right",0,0.494,0.804],["va20","va","112559","L4","left",0,0.527,0.723],["va20","va","115167","L4","right",0,0.624,0.76],["va20","va","107190","L5","left",1,0.0,0.677],["va20","va","112116","L5","right",0,0.233,0.645],["va20","va","122236","L5","left",1,0.0,0.575],["va20","va","183563","L5","left",1,0.0,0.608]];
const IV = {
  va: { name: 'Transpedicular access', c: '#257de0' },
  fji: { name: 'Facet joint injection', c: '#f47230' },
  kambin: { name: "Transforaminal injection (Kambin's triangle)", c: '#00b894' },
};
const SETS = {
  main: { facts: [['Mean score', '0.62 → 0.81'], ['Failures', '2 → 0'], ['Improved', '7 of 14'], ['Worse', '1 of 14']],
          note: 'Seven cases improved, six were unchanged and one became worse. Both placements that failed with the initial harness were completed with the improved one.' },
  va20: { facts: [['Mean score', '0.46 → 0.72'], ['Failures', '4 → 0'], ['Improved', '15 of 20'], ['Worse', '0 of 20']],
          note: 'Mean paired difference +0.25 (95% CI +0.14 to +0.37; p < 0.001, exact paired sign-flip permutation test).' },
};
const svg = $('#slope'), tip = $('#tip');
const W = 560, H = 400, X0 = 170, X1 = 400, Y0 = 350, Y1 = 30;
const y = v => Y0 + (Y1 - Y0) * v;
const mean = a => a.reduce((s, v) => s + v, 0) / a.length;

function draw(set) {
  const rows = DATA.filter(r => r[0] === set);
  let s = '';
  for (let v = 0; v <= 1.001; v += 0.2) {
    s += `<line x1="70" x2="${W - 60}" y1="${y(v)}" y2="${y(v)}" stroke="#e3e2df"/>` +
         `<text x="58" y="${y(v) + 5}" text-anchor="end" font-size="14" fill="#6b6b6b">${v.toFixed(1)}</text>`;
  }
  s += `<text x="${X0}" y="${H - 14}" text-anchor="middle" font-size="15" fill="#6b6b6b">before</text>` +
       `<text x="${X1}" y="${H - 14}" text-anchor="middle" font-size="15" fill="#6b6b6b">after</text>`;
  rows.forEach((r, i) => {
    const c = IV[r[1]].c, yb = y(r[6]), ya = y(r[7]);
    const start = r[5]
      ? `<path d="M${X0 - 5} ${yb - 5}l10 10m0 -10l-10 10" stroke="${c}" stroke-width="2.2" fill="none"/>`
      : `<circle cx="${X0}" cy="${yb}" r="3.6" fill="${c}"/>`;
    s += `<g class="case" data-i="${i}" opacity=".5" tabindex="0">` +
         `<line x1="${X0}" y1="${yb}" x2="${X1}" y2="${ya}" stroke="transparent" stroke-width="14"/>` +
         `<line x1="${X0}" y1="${yb}" x2="${X1}" y2="${ya}" stroke="${c}" stroke-width="1.6"/>` +
         start + `<circle cx="${X1}" cy="${ya}" r="3.6" fill="${c}"/></g>`;
  });
  const ivs = [...new Set(rows.map(r => r[1]))];
  const labels = [];
  ivs.forEach(k => {
    const rr = rows.filter(r => r[1] === k), b = mean(rr.map(r => r[6])), a = mean(rr.map(r => r[7])), c = IV[k].c;
    s += `<g pointer-events="none"><line x1="${X0}" y1="${y(b)}" x2="${X1}" y2="${y(a)}" stroke="${c}" stroke-width="5" stroke-linecap="round"/>` +
         `<circle cx="${X0}" cy="${y(b)}" r="8" fill="${c}"/><circle cx="${X1}" cy="${y(a)}" r="8" fill="${c}"/></g>`;
    labels.push({ x: X0 - 16, y: y(b), t: b.toFixed(2), a: 'end' }, { x: X1 + 16, y: y(a), t: a.toFixed(2), a: 'start' });
  });
  // keep mean labels from overlapping
  ['end', 'start'].forEach(side => {
    const l = labels.filter(o => o.a === side).sort((p, q) => p.y - q.y);
    for (let i = 1; i < l.length; i++) if (l[i].y - l[i - 1].y < 18) l[i].y = l[i - 1].y + 18;
  });
  labels.forEach(o => s += `<text x="${o.x}" y="${o.y + 5}" text-anchor="${o.a}" font-size="15" font-weight="700" fill="#1c1c1c">${o.t}</text>`);
  svg.innerHTML = s;

  $('#legend').innerHTML = ivs.map(k => `<span><i style="--c:${IV[k].c}"></i>${IV[k].name} (n = ${rows.filter(r => r[1] === k).length})</span>`).join('') +
    '<span style="color:#6b6b6b;font-size:13.5px">thick line: mean · ✕: failed placement</span>';
  $('#facts').innerHTML = SETS[set].facts.map(([k, v]) => `<div><dt>${k}</dt><dd>${v}</dd></div>`).join('');
  $('#chart-note').textContent = SETS[set].note;

  const cases = $$('.case', svg);
  const show = g => {
    const r = rows[+g.dataset.i];
    cases.forEach(x => x.setAttribute('opacity', x === g ? 1 : .18));
    const d = r[7] - r[6];
    tip.innerHTML = `<b>${IV[r[1]].name}</b><br>${r[3]} ${r[4]}, case ${r[2]}<br>${r[5] ? 'failed' : r[6].toFixed(2)} → ${r[7].toFixed(2)} (${d >= 0 ? '+' : '−'}${Math.abs(d).toFixed(2)})`;
    tip.hidden = false;
    const box = svg.getBoundingClientRect(), k = box.width / W;
    tip.style.left = ((X0 + X1) / 2) * k + 'px';
    tip.style.top = Math.max(70, y(Math.max(r[6], r[7])) * k) + 'px';
  };
  const hide = () => { cases.forEach(x => x.setAttribute('opacity', .5)); tip.hidden = true; };
  cases.forEach(g => {
    g.addEventListener('pointerenter', () => show(g));
    g.addEventListener('pointerleave', hide);
    g.addEventListener('focus', () => show(g));
    g.addEventListener('blur', hide);
  });
}
$$('[data-set]').forEach(b => b.addEventListener('click', () => {
  $$('[data-set]').forEach(x => x.setAttribute('aria-selected', x === b));
  draw(b.dataset.set);
}));
draw('main');

/* ---------- lightbox, copy ---------- */
const lb = $('#lightbox');
$$('.fig img').forEach(img => img.addEventListener('click', () => {
  $('img', lb).src = img.src; $('img', lb).alt = img.alt; lb.hidden = false;
}));
lb.addEventListener('click', () => lb.hidden = true);
document.addEventListener('keydown', e => { if (e.key === 'Escape') lb.hidden = true; });
$('#copy').addEventListener('click', e => {
  navigator.clipboard.writeText($('#bibtex').textContent).then(() => {
    e.target.textContent = 'Copied'; setTimeout(() => e.target.textContent = 'Copy', 1500);
  });
});
})();
