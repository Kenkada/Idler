// The year wheel. One tooth per day, true involute teeth, meshed with a 17-tooth pinion.
const TAU = Math.PI * 2, PA = 20 * Math.PI / 180, inv = a => Math.tan(a) - a;

function tooth(n, m) {            // outline of one tooth centred on angle 0, as [radius, angle]
  const R = m * n / 2, rb = R * Math.cos(PA), ra = R + m, rf = R - 1.25 * m, half = Math.PI / (2 * n);
  const at = r => half + inv(PA) - inv(Math.acos(Math.min(1, rb / r))), start = Math.max(rb, rf), right = [];
  if (rf < rb) right.push([rf, at(rb)]);
  for (let i = 0; i <= 7; i++) { const r = start + (ra - start) * i / 7; right.push([r, at(r)]); }
  return { R, ra, rf, right, pitch: TAU / n };
}
const daysIn = y => (Date.UTC(y + 1, 0, 1) - Date.UTC(y, 0, 1)) / 864e5;
const dayOf = d => { const [y, m, q] = d.split('-').map(Number); return (Date.UTC(y, m - 1, q) - Date.UTC(y, 0, 1)) / 864e5; };
export const isoOf = (y, i) => new Date(Date.UTC(y, 0, 1 + i)).toISOString().slice(0, 10);
export const localISO = () => { const d = new Date(); return `${d.getFullYear()}-${String(d.getMonth() + 1).padStart(2, '0')}-${String(d.getDate()).padStart(2, '0')}`; };

export function gear(box, { issues, read, date, small }) {
  const canvas = box.querySelector('canvas'), say = box.querySelector('.gear-say'), ctx = canvas.getContext('2d');
  const still = matchMedia('(prefers-reduced-motion:reduce)').matches;
  const firstYear = 2027, y0 = Math.max(firstYear, +date.slice(0, 4)), N = daysIn(y0), P = 17;
  const home = date.slice(0, 4) < y0 ? 0 : dayOf(date);
  const urls = Object.fromEntries(issues.map(i => [i.date, i]));
  let W, H, m, big, pin, pos = home, target = home, vel = 0, raf = 0, drag = null, visible = true;

  function size() {
    const dpr = Math.min(devicePixelRatio || 1, 2.5), r = canvas.getBoundingClientRect();
    W = r.width; H = r.height; canvas.width = W * dpr; canvas.height = H * dpr; ctx.setTransform(dpr, 0, 0, dpr, 0, 0);
    m = small ? (W < 600 ? 10 : 12) : (W < 600 ? 12.5 : 15.5);
    big = tooth(N, m); pin = tooth(P, m); draw();
  }
  const pt = (cx, cy, r, a) => [cx + r * Math.cos(a), cy + r * Math.sin(a)];
  function draw() {
    if (!W) return;
    ctx.clearRect(0, 0, W, H);
    const rimY = pin.ra * 2 + m * 1.6, cx = W / 2, cy = rimY + big.R - m, rot = -pos * big.pitch - Math.PI / 2;
    const reach = Math.ceil(Math.asin(Math.min(1, (W / 2 + 60) / big.R)) / big.pitch), c = Math.round(pos);
    // wheel body
    ctx.beginPath(); ctx.arc(cx, cy, big.rf, 0, TAU); ctx.fillStyle = '#313da2'; ctx.fill();
    ctx.lineWidth = 1.2; ctx.strokeStyle = 'rgba(207,214,255,.55)';
    ctx.beginPath(); ctx.arc(cx, cy, big.rf - m * 4.6, -Math.PI, 0); ctx.stroke();
    ctx.font = `600 ${Math.round(m * 1.12)}px Archivo, sans-serif`; ctx.textAlign = 'center'; ctx.textBaseline = 'middle';
    for (let k = c - reach; k <= c + reach; k++) {
      const a = rot + k * big.pitch, far = k < 0 || k >= N, iso = isoOf(y0, (k + N) % N), st = read[iso] || {}, out = urls[iso];
      const base = out ? '#5563cf' : '#313da2';
      half(k, a, -1, st.r ? '#e2ab3f' : base); half(k, a, 1, st.e ? '#e2ab3f' : base);
      outline(a, out || k === home ? '#fff' : 'rgba(207,214,255,.75)', k === home ? 2.2 : 1.2);
      const day = +iso.slice(8), dt = new Date(iso + 'T00:00Z');
      ctx.globalAlpha = far ? .45 : 1;
      ctx.save(); ctx.translate(...pt(cx, cy, big.rf - m * 1.35, a)); ctx.rotate(a + Math.PI / 2);
      ctx.fillStyle = k === home ? '#fff' : 'rgba(207,214,255,.8)'; ctx.fillText(day, 0, 0); ctx.restore();
      if (day === 1) {
        ctx.save(); ctx.translate(...pt(cx, cy, big.rf - m * 3.3, a)); ctx.rotate(a + Math.PI / 2); ctx.textAlign = 'left';
        ctx.fillStyle = '#fff'; ctx.fillText(dt.toLocaleDateString('en-GB', { month: 'long', timeZone: 'UTC' }), -m * .3, 0); ctx.restore();
      }
      ctx.globalAlpha = 1;
    }
    // pinion
    const pcy = cy - big.R - pin.R, prot = Math.PI / 2 + Math.PI / P - (rot + Math.PI / 2) * N / P;
    ctx.beginPath();
    for (let j = 0; j < P; j++) {
      const a = prot + j * pin.pitch, pts = [...pin.right].map(([r, t]) => [r, a - t]).concat([...pin.right].reverse().map(([r, t]) => [r, a + t]));
      pts.forEach(([r, t], i) => ctx[i || j ? 'lineTo' : 'moveTo'](...pt(cx, pcy, r, t)));
    }
    ctx.closePath(); ctx.fillStyle = '#1c2470'; ctx.fill(); ctx.lineWidth = 1.6; ctx.lineJoin = 'round'; ctx.strokeStyle = '#cfd6ff'; ctx.stroke();
    ctx.beginPath(); ctx.arc(cx, pcy, pin.rf - m * 1.1, 0, TAU); ctx.lineWidth = 1; ctx.strokeStyle = 'rgba(207,214,255,.5)'; ctx.stroke();
    for (let j = 0; j < 5; j++) { ctx.beginPath(); ctx.arc(...pt(cx, pcy, pin.rf - m * .1 - m, prot + j * TAU / 5), m * .28, 0, TAU); ctx.fillStyle = '#cfd6ff'; ctx.fill(); }
    ctx.fillStyle = '#fff'; ctx.textAlign = 'center'; ctx.font = `680 ${Math.round(m * 4.1)}px Archivo, sans-serif`;
    const n = Math.max(0, Math.min(N - 1, Math.round(pos))) + 1; ctx.fillText(n, cx, pcy - m * .5);
    ctx.font = `500 ${Math.round(m * 1.2)}px Archivo, sans-serif`; ctx.fillStyle = '#cfd6ff'; ctx.fillText(`of ${N}`, cx, pcy + m * 2.4);

    function half(k, a, side, fill) {
      ctx.beginPath(); big.right.forEach(([r, t], i) => ctx[i ? 'lineTo' : 'moveTo'](...pt(cx, cy, r, a + side * t)));
      ctx.lineTo(...pt(cx, cy, big.ra, a)); ctx.lineTo(...pt(cx, cy, big.rf - 1, a)); ctx.closePath(); ctx.fillStyle = fill; ctx.fill();
    }
    function outline(a, col, w) {
      ctx.beginPath(); big.right.forEach(([r, t], i) => ctx[i ? 'lineTo' : 'moveTo'](...pt(cx, cy, r, a - t)));
      [...big.right].reverse().forEach(([r, t]) => ctx.lineTo(...pt(cx, cy, r, a + t)));
      const g = big.right[0][1]; ctx.arc(cx, cy, big.rf, a + g, a + big.pitch - g); ctx.strokeStyle = col; ctx.lineWidth = w; ctx.stroke();
    }
  }
  function tell() {
    const k = Math.round(pos), iso = isoOf(y0, k), it = urls[iso], st = read[iso] || {}, today = localISO();
    canvas.setAttribute('aria-valuenow', k + 1);
    const name = new Date(iso + 'T00:00Z').toLocaleDateString('en-GB', { day: 'numeric', month: 'long', timeZone: 'UTC' });
    let t = '', link = '';
    if (k === home && date.slice(0, 4) < y0) { const left = Math.round((Date.UTC(y0, 0, 1) - Date.parse(today)) / 864e5); t = left > 0 ? `The wheel starts turning in ${left} day${left > 1 ? 's' : ''}, on 1 January.` : ''; }
    else if (it) { t = `${name}. ${st.r && st.e ? 'Both read.' : st.r ? 'Report read, essay waiting.' : st.e ? 'Essay read, report waiting.' : 'Not read yet.'}`; if (k !== home) link = it.report || it.essay; }
    else t = iso > today ? `${name} hasn’t happened yet.` : `${name}. No issue that day.`;
    say.replaceChildren(t); canvas.setAttribute('aria-valuetext', t);
    if (link) { const a = document.createElement('a'); a.href = box.dataset.root + link; a.textContent = 'Open'; say.append(a); }
  }
  function step() {
    raf = 0; if (!visible) return;
    const d = target - pos; vel += d * .09; vel *= .74; pos += vel;
    if (Math.abs(d) < .002 && Math.abs(vel) < .002) { pos = target; vel = 0; draw(); tell(); return; }
    draw(); raf = requestAnimationFrame(step);
  }
  const go = k => { target = Math.max(0, Math.min(N - 1, k)); if (still) { pos = target; draw(); tell(); } else if (!raf) raf = requestAnimationFrame(step); };
  canvas.addEventListener('pointerdown', e => { drag = { x: e.clientX, p: pos, moved: 0 }; });
  addEventListener('pointermove', e => {
    if (!drag) return; const dx = e.clientX - drag.x; drag.moved = Math.max(drag.moved, Math.abs(dx)); if (drag.moved < 5) return;
    pos = target = Math.max(-.4, Math.min(N - .6, drag.p - dx / (big.R * big.pitch))); vel = 0; draw(); tell();
  });
  const end = e => { if (!drag) return; const r = canvas.getBoundingClientRect(), tap = drag.moved < 5 && e.type === 'pointerup' && e.clientY > r.top + pin.ra * 2;
    go(Math.round(tap ? pos + (e.clientX - r.left - W / 2) / (big.R * big.pitch) : pos)); drag = null; };
  addEventListener('pointerup', end); addEventListener('pointercancel', end);
  canvas.addEventListener('keydown', e => { const s = { ArrowRight: 1, ArrowLeft: -1, PageUp: 30, PageDown: -30 }[e.key]; if (s) { e.preventDefault(); go(Math.round(target) + s); } if (e.key === 'Home') { e.preventDefault(); go(home); } });
  Object.entries({ role: 'slider', tabindex: 0, 'aria-label': 'Year wheel, one tooth per day', 'aria-valuemin': 1, 'aria-valuemax': N }).forEach(([k, v]) => canvas.setAttribute(k, v));
  new ResizeObserver(size).observe(canvas);
  new IntersectionObserver(([e]) => { visible = e.isIntersecting; if (visible && pos !== target && !raf) raf = requestAnimationFrame(step); }).observe(canvas);
  document.fonts.load('680 40px Archivo').then(() => draw());
  size(); tell();
  return { redraw: () => { draw(); tell(); }, click: () => { if (!still) { vel = -.12; if (!raf) raf = requestAnimationFrame(step); } }, arrive: () => { if (!still && home > 0) { pos = home - 1; go(home); } }, go };
}
