(() => {
const $ = (s, r = document) => r.querySelector(s);
const $$ = (s, r = document) => [...r.querySelectorAll(s)];
const fmt = t => `${Math.floor(t / 60)}:${String(Math.floor(t % 60)).padStart(2, '0')}`;

/* ---------- story video ---------- */
const video = $('#clip');
function setRate(r) {
  video.playbackRate = r;
  $$('.speed button').forEach(b => b.classList.toggle('on', +b.dataset.rate === r));
}
$$('.speed button').forEach(b => b.addEventListener('click', () => setRate(+b.dataset.rate)));

/* ---------- real-world result tabs ---------- */
$$('[data-res]').forEach(b => b.addEventListener('click', () => {
  $$('[data-res]').forEach(x => x.setAttribute('aria-selected', x === b));
  $$('[data-panel]').forEach(p => p.hidden = p.dataset.panel !== b.dataset.res);
}));
$$('[data-fig]').forEach(b => b.addEventListener('click', () => {
  $$('[data-fig]').forEach(x => x.setAttribute('aria-selected', x === b));
  $$('[data-figpanel]').forEach(p => p.hidden = p.dataset.figpanel !== b.dataset.fig);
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
  kambin: { name: 'Transforaminal epidural injection', c: '#00b894' },
  fji: { name: 'Facet joint injection', c: '#f47230' },
  va: { name: 'Transpedicular access', c: '#257de0' },
};
const ORDER = ['kambin', 'fji', 'va'];
const W = 560, H = 400, X0 = 170, X1 = 400, Y0 = 350, Y1 = 30;
const y = v => Y0 + (Y1 - Y0) * v;
const mean = a => a.reduce((s, v) => s + v, 0) / a.length;

function draw(set, svg) {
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
  const ivs = ORDER.filter(k => rows.some(r => r[1] === k));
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
}
draw('main', $('#slope-mini'));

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
