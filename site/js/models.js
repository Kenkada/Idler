// Small working models. Each one simulates the real equation; nothing is a recorded curve.
const BR = '#e2ab3f', SC = '#cfd6ff', WH = '#fff', DIM = 'rgba(207,214,255,.35)', GR = '#5fd0a0';
const f = (x, d = 1) => Number.isFinite(x) ? x.toFixed(d) : 'no limit';
const log = (lo, hi) => ({ to: s => lo * (hi / lo) ** s, from: v => Math.log(v / lo) / Math.log(hi / lo) });
const noise = (() => { let s = 7, o = []; for (let i = 0; i < 600; i++) { s = (s * 16807) % 2147483647; const a = s / 2147483647; s = (s * 16807) % 2147483647; o.push(Math.sqrt(-2 * Math.log(a)) * Math.cos(6.2832 * s / 2147483647)); } return o; })();

class G {                        // plotting helper: a frame with real units
  constructor(c, w, h) { this.c = c; this.w = w; this.h = h; this.fs = w < 420 ? 12 : 13; }
  frame(x0, x1, y0, y1, xl, yl, pad = [16, 14, 34, 44]) { const [t, r, b, l] = pad; this.X = x => l + (x - x0) / (x1 - x0) * (this.w - l - r); this.Y = y => this.h - b - (y - y0) / (y1 - y0) * (this.h - t - b); this.b = { x0, x1, y0, y1 }; const n = v => { const s = (v[1] - v[0]) / 4, m = 10 ** Math.floor(Math.log10(s)), k = [1, 2, 5, 10].find(q => q * m >= s) * m; return k; };
    const kx = n([x0, x1]), ky = n([y0, y1]), dp = k => Math.max(0, -Math.floor(Math.log10(k) + 1e-9));
    for (let x = Math.ceil(x0 / kx - 1e-9) * kx; x <= x1 + 1e-9; x += kx) this.text(f(x, dp(kx)), this.X(x), this.h - b + 13, SC, 'center');
    for (let y = Math.ceil(y0 / ky - 1e-9) * ky; y <= y1 + 1e-9; y += ky) { this.line([[x0, y], [x1, y]], DIM, 1); this.text(f(Math.abs(y) < 1e-9 ? 0 : y, dp(ky)), l - 7, this.Y(y), SC, 'right'); }
    this.text(xl, this.w - r, this.h - 7, SC, 'right'); this.text(yl, l + 4, t - 4, SC, 'left'); }
  line(p, col, lw = 2, dash) { const c = this.c; c.save(); c.beginPath(); c.rect(0, 0, this.w, this.h); c.clip(); c.beginPath(); p.forEach(([x, y], i) => c[i ? 'lineTo' : 'moveTo'](this.X(x), Math.max(-40, Math.min(this.h + 40, this.Y(y))))); c.strokeStyle = col; c.lineWidth = lw; c.lineJoin = 'round'; c.setLineDash(dash || []); c.stroke(); c.restore(); }
  raw(p, col, lw = 2, fill) { const c = this.c; c.beginPath(); p.forEach(([x, y], i) => c[i ? 'lineTo' : 'moveTo'](x, y)); if (fill) { c.closePath(); c.fillStyle = fill; c.fill(); } if (col) { c.strokeStyle = col; c.lineWidth = lw; c.lineCap = c.lineJoin = 'round'; c.stroke(); } }
  dot(x, y, r, col) { const c = this.c; c.beginPath(); c.arc(x, y, r, 0, 7); c.fillStyle = col; c.fill(); }
  text(s, x, y, col = SC, al = 'left', w = 450) { const c = this.c; c.font = `${w} ${this.fs}px Archivo, sans-serif`; c.fillStyle = col; c.textAlign = al; c.textBaseline = 'middle'; c.fillText(s, x, y); }
  arrow(x, y, dx, dy, col, lw = 3) { const L = Math.hypot(dx, dy); if (L < 2) return; const a = Math.atan2(dy, dx), h = Math.min(11, L * .5); this.raw([[x, y], [x + dx - h * .7 * Math.cos(a), y + dy - h * .7 * Math.sin(a)]], col, lw); this.raw([[x + dx, y + dy], [x + dx - h * Math.cos(a - .45), y + dy - h * Math.sin(a - .45)], [x + dx - h * Math.cos(a + .45), y + dy - h * Math.sin(a + .45)]], null, 0, col); }
}

function leg(ratio, s, Jl = .2, Jm = .02, T = .01, dt = 2e-4, end = 1.2) {
  const Kp = 38.1, Kd = 3.18, c = .018, k = ratio / c, b = .1 * Math.sqrt(k * Jl), n = Math.round(T / dt), o = [];
  let th = 0, ph = 0, vt = 0, vp = 0, tau = 0, cor = 0, nx = 0;
  for (let i = 0; i * dt < end; i++) {
    if (i % n === 0) { cor = nx; nx = s * c * tau; }
    tau = Kp * (cor - th) - Kd * vt; const fs = k * (th - ph) + b * (vt - vp);
    vt += dt * (tau - fs) / Jm; th += dt * vt; vp += dt * (fs + 6) / Jl; ph += dt * vp;
    if (i % 25 === 0) o.push([i * dt, ph * 57.3]); if (Math.abs(ph) > 1.5) { o.push([i * dt, ph * 57.3]); break; }
  } return o;
}
const M = {
  compliance: {
    ctrls: [['r', 'Real bracket stiffness, × stock', .35, 30, 1, v => v > 29 ? 'rigid' : f(v, 2) + '×', 'log'], ['s', 'Correction strength', 0, 1.5, 1, v => f(v, 2)]],
    draw(g, p) { g.frame(0, 1.2, -12, 42, 'seconds after a 6 Nm push', 'leg moves, degrees', [40, 14, 34, 44]); g.line([[0, 6 / 38.1 * 57.3], [1.2, 6 / 38.1 * 57.3]], SC, 1.5, [6, 4]); g.line(leg(p.r, 0), DIM.replace('.35', '.8'), 2); g.line(leg(p.r, p.s), BR, 2.6);
      g.text('dashed: as designed', 12, 14); g.dot(g.w - 186, 14, 4, 'rgba(207,214,255,.8)'); g.text('no correction', g.w - 178, 14); g.dot(g.w - 78, 14, 4, BR); g.text('corrected', g.w - 70, 14); },
    read(p) { const L = 38.1 * .018 * p.s, k = 1 / (1 / 38.1 - .018 * p.s + .018 / p.r); return `Loop gain ${f(L, 2)}. ` + (L >= 1 ? 'At one or more the loop feeds itself and no stiffness describes the result.' : `Once it settles, the leg feels like ${f(k, 0)} Nm/rad. It was designed to feel like 38.`) + ' One joint, 10 ms control cycle; a whole robot is less forgiving.'; }
  },
  capture: {
    ctrls: [['v', 'Push', 0, .6, .3, v => f(v, 2) + ' m/s'], ['e', 'Foot placement error', -.08, .08, 0, v => f(v * 100, 1) + ' cm']],
    draw(g, p) { const w = Math.sqrt(9.81 / .57), Ts = .25, xi0 = p.v / w, sim = foot => { let x = 0, v = p.v, a = [], F = 0; for (let t = 0; t < 1.0; t += .004) { if (t >= Ts && F === 0 && foot !== null) F = foot; const ac = w * w * (x - F); v += ac * .004; x += v * .004; a.push([t, x]); if (Math.abs(x) > 1) break; } return a; };
      const land = xi0 * Math.exp(w * Ts); g.frame(0, 1, -.1, .6, 'seconds', 'metres', [40, 14, 34, 44]); g.line(sim(null), 'rgba(207,214,255,.8)', 2); g.line(sim(land + p.e), BR, 2.6); g.line([[Ts, -.1], [Ts, .6]], SC, 1.5, [6, 4]); g.text('step lands', g.X(Ts) + 6, g.Y(.56)); g.dot(g.X(Ts), g.Y(land + p.e), 6, WH); g.text('foot', g.X(Ts) - 10, g.Y(land + p.e), WH, 'right'); g.dot(g.w - 150, 14, 4, 'rgba(207,214,255,.8)'); g.text('no step', g.w - 142, 14); g.dot(g.w - 84, 14, 4, BR); g.text('with step', g.w - 76, 14); },
    read(p) { const w = Math.sqrt(9.81 / .57), l = p.v / w * Math.exp(w * .25); return `The mass comes to rest over the foot if it lands ${f(l * 100, 1)} cm ahead. ` + (Math.abs(p.e) < .002 ? 'It does, so the curve levels out.' : `You missed by ${f(Math.abs(p.e) * 100, 1)} cm. One more 0.25 s step later that is ${f(Math.abs(p.e) * 282, 0)} cm.`); }
  },
  pd: {
    ctrls: [['kp', 'Stiffness gain Kp', 5, 200, 60, v => f(v, 0)], ['kd', 'Damping gain Kd', 0, 12, 3, v => f(v, 1)], ['d', 'Delay', 0, 40, 0, v => f(v, 0) + ' ms']],
    sim(p) { let q = 0, v = 0, dt = .0005, h = [], n = Math.round(p.d / 1000 / dt), o = []; for (let i = 0; i * dt < 1.5; i++) { h.push([q, v]); const [a, b] = h[Math.max(0, i - n)]; const u = i < n ? p.kp : p.kp * (1 - a) - p.kd * b; v += u / .15 * dt; q += v * dt; if (i % 10 === 0) o.push([i * dt, q]); if (Math.abs(q) > 9) break; } return o; },
    draw(g, p) { g.frame(0, 1.5, -.5, 2.5, 'seconds', 'position'); g.line([[0, 1], [1.5, 1]], SC, 1.5, [6, 4]); g.line(this.sim(p), BR, 2.6); g.text('target', g.X(1.49), g.Y(1) + 11, SC, 'right'); },
    read(p) { const z = p.kd / (2 * Math.sqrt(p.kp * .15)), o = this.sim(p), e = o.slice(-30).reduce((m, x) => Math.max(m, Math.abs(x[1] - 1)), 0); return `Damping ratio ${f(z, 2)} before delay. ` + (o.length < 290 || e > .6 ? 'With this delay the loop is unstable: it corrects an error that has already changed sign.' : z < .5 ? 'It overshoots and rings.' : z > 1.4 ? 'It crawls to the target.' : 'It arrives quickly with little overshoot.'); }
  },
  heat: {
    ctrls: [['k', 'Torque, × continuous rating', .5, 4, 2, v => f(v, 2) + '×'], ['r', 'Heat path to air', .5, 2, 1, v => v < .8 ? 'good heatsink' : v > 1.3 ? 'buried in plastic' : 'as rated']],
    lim(p) { const q = p.k * p.k * p.r; return q <= 1 ? Infinity : -60 * p.r * Math.log(1 - 1 / q); },
    draw(g, p) { g.frame(0, 240, 20, 220, 'seconds', 'winding, °C'); const L = this.lim(p), a = []; for (let t = 0; t <= 240; t += 2) a.push([t, Math.min(260, 25 + 100 * p.k * p.k * p.r * (1 - Math.exp(-t / (60 * p.r))))]); g.line([[0, 125], [240, 125]], SC, 1.5, [6, 4]); g.text('insulation limit, 125 °C', g.X(238), g.Y(125) - 10, SC, 'right'); g.line(a, BR, 2.6); if (L < 240) g.dot(g.X(L), g.Y(125), 6, WH); },
    read(p) { const L = this.lim(p); return `Torque ${f(p.k, 1)}× means copper loss ${f(p.k * p.k, 1)}×, because loss goes with current squared. ` + (Number.isFinite(L) ? `The winding hits its limit after ${f(L, 0)} s.` : 'It can hold this for ever.') + ' Example motor: 60 s time constant.'; }
  },
  gear: {
    ctrls: [['n', 'Gear ratio N', 1, 100, 10, v => f(v, 0) + ':1', 'log'], ['j', 'Load inertia', .005, .2, .05, v => f(v, 3) + ' kg m²', 'log']],
    draw(g, p) { const J = 1e-4, T = .5, a = n => n * T / (n * n * J + p.j), top = a(Math.sqrt(p.j / J)) * 1.15; g.frame(0, 2, 0, top, 'gear ratio, log scale (0 is 1:1, 2 is 100:1)', 'joint acceleration, rad/s²', [16, 14, 34, 52]); const o = []; for (let s = 0; s <= 2; s += .02) o.push([s, a(10 ** s)]); g.line(o, BR, 2.6); const s = Math.log10(p.n); g.line([[s, 0], [s, a(p.n)]], SC, 1.5, [6, 4]); g.dot(g.X(s), g.Y(a(p.n)), 6, WH); },
    read(p) { const J = 1e-4, r = p.n * p.n * J; return `Best ratio for this load: ${f(Math.sqrt(p.j / J), 0)}:1. At ${f(p.n, 0)}:1 the motor's rotor feels like ${f(r, 3)} kg m² at the joint, ${f(100 * r / (r + p.j), 0)}% of everything you would push against.`; }
  },
  arm: {
    ctrls: [['a', 'Shoulder', 0, 120, 35, v => f(v, 0) + '°'], ['b', 'Elbow', 2, 170, 70, v => f(v, 0) + '°']],
    draw(g, p) { const c = g.c, S = Math.min(g.w * .36, g.h * .42), x0 = g.w * .42, y0 = g.h - 28, a = p.a / 57.2958, b = a + p.b / 57.2958, x1 = x0 + S * Math.cos(a), y1 = y0 - S * Math.sin(a), x2 = x1 + S * Math.cos(b), y2 = y1 - S * Math.sin(b);
      c.beginPath(); c.arc(x0, y0, 2 * S, Math.PI, 0); c.strokeStyle = DIM; c.lineWidth = 1; c.stroke(); g.raw([[12, y0], [g.w - 12, y0]], DIM, 1);
      const J = [[-Math.sin(a) - Math.sin(b), -Math.sin(b)], [Math.cos(a) + Math.cos(b), Math.cos(b)]], e = []; for (let t = 0; t <= 6.3; t += .1) { const u = Math.cos(t), v = Math.sin(t); e.push([x2 + S * .32 * (J[0][0] * u + J[0][1] * v), y2 - S * .32 * (J[1][0] * u + J[1][1] * v)]); }
      g.raw(e, BR, 2, 'rgba(226,171,63,.22)'); g.raw([[x0, y0], [x1, y1], [x2, y2]], SC, 9); [[x0, y0], [x1, y1]].forEach(q => g.dot(...q, 7, '#26318c')); g.dot(x2, y2, 6, WH); },
    read(p) { const s = Math.sin(p.b / 57.2958); return `The ellipse shows how fast the tip can go in each direction for the same joint speeds. Manipulability ${f(Math.abs(s), 2)} of its best. ` + (Math.abs(s) < .2 ? 'Near a singularity: almost no motion along the arm, yet it can push hard that way.' : 'Long axis: fast but weak. Short axis: slow but strong.'); }
  },
  friction: {
    ctrls: [['m', 'Friction coefficient', .1, 1.2, .5, v => f(v, 2)], ['n', 'Squeeze', 2, 30, 12, v => f(v, 0) + ' N'], ['w', 'Weight held by this finger', 1, 15, 4, v => f(v, 1) + ' N']],
    draw(g, p) { const x = g.w * .34, y = g.h * .46, s = Math.min(8, g.w * .5 / 30), a = Math.atan(p.m), L = Math.min(g.w * .56, 260), ok = p.w <= p.m * p.n, c = g.c; g.raw([[x, 14], [x, g.h - 14], [x - 70, g.h - 14], [x - 70, 14]], null, 0, '#313da2'); g.text('finger', x - 35, 28, SC, 'center'); g.raw([[x, y], [x + L * Math.cos(a), y - L * Math.sin(a)], [x + L * Math.cos(a), y + L * Math.sin(a)]], null, 0, ok ? 'rgba(95,208,160,.25)' : 'rgba(226,171,63,.25)'); g.arrow(x, y, p.n * s, 0, SC); g.arrow(x, y, 0, -p.w * s, SC); g.arrow(x, y, p.n * s, -p.w * s, ok ? GR : BR, 4); g.text('squeeze', x + p.n * s + 8, y + 2); g.text('friction needed', x + 8, Math.max(14, y - p.w * s - 10)); },
    read(p) { const r = p.w / (p.m * p.n); return r <= 1 ? `Holds. Friction is using ${f(100 * r, 0)}% of what the cone allows.` : `Slips. It needs at least ${f(p.w / p.m, 1)} N of squeeze at this friction.`; }
  },
  kalman: {
    ctrls: [['r', 'Sensor noise you assume', .05, 5, .8, v => f(v, 2) + ' m', 'log'], ['s', 'Real sensor noise', .1, 2, .8, v => f(v, 2) + ' m']],
    run(p) { let x = 0, v = 0, P = [1, 0, 1], o = [], e = 0, dt = .1; for (let i = 0; i < 120; i++) { const t = i * dt, tr = 3 * Math.sin(t * .7), z = tr + p.s * noise[i]; x += v * dt; const [a, b, c] = P, q = .6; let A = a + 2 * b * dt + c * dt * dt + q * dt ** 3, B = b + c * dt + q * dt * dt, C = c + q * dt; const S = A + p.r * p.r, k1 = A / S, k2 = B / S, y = z - x; x += k1 * y; v += k2 * y; P = [A * (1 - k1), B * (1 - k1), C - k2 * B]; o.push([t, tr, z, x]); if (i > 20) e += (x - tr) ** 2; } return { o, e: Math.sqrt(e / 99) }; },
    draw(g, p) { const { o } = this.run(p); g.frame(0, 12, -7, 7, 'seconds', 'position, metres', [40, 14, 34, 44]); o.forEach(q => g.dot(g.X(q[0]), g.Y(q[2]), 2.2, 'rgba(207,214,255,.65)')); g.line(o.map(q => [q[0], q[1]]), WH, 1.6); g.line(o.map(q => [q[0], q[3]]), BR, 2.6); g.text('dots: sensor   white: truth   brass: estimate', g.w - 14, 13, SC, 'right'); },
    read(p) { const { e } = this.run(p), k = p.r / p.s; return `Average error ${f(e, 2)} m; the raw sensor manages ${f(p.s, 2)} m. ` + (k < .5 ? 'You trust the sensor too much, so the estimate copies its noise.' : k > 2.5 ? 'You trust it too little, so the estimate lags behind.' : 'Your assumption is close to the truth.'); }
  },
  mpc: {
    ctrls: [['h', 'Horizon', 2, 40, 6, v => f(v, 0) + ' steps', 'int'], ['u', 'Actuator limit', .5, 6, 2, v => f(v, 1) + ' m/s²']],
    run(p) { const H = Math.round(p.h), d = .05; let x = 2, v = 0, o = [], U = Array(H).fill(0); for (let i = 0; i < 100; i++) { const it = 60, lr = .9 / (1 + H * H * H * d ** 4 * .7 + .01); for (let k = 0; k < it; k++) { const X = [], V = []; let a = x, b = v; for (let j = 0; j < H; j++) { b += U[j] * d; a += b * d; X.push(a); V.push(b); } let gx = 0, gv = 0; for (let j = H - 1; j >= 0; j--) { gx += 2 * X[j]; gv += gx * d + .1 * V[j]; const gu = gv * d + .004 * U[j]; U[j] = Math.max(-p.u, Math.min(p.u, U[j] - lr * 6 * gu / d / 2)); } } const u = U[0]; v += u * d; x += v * d; o.push([i * d, x, u]); U = [...U.slice(1), 0]; } return o; },
    draw(g, p) { const o = this.run(p); g.frame(0, 5, -2.2, 2.4, 'seconds', 'distance from target, metres'); g.line([[0, 0], [5, 0]], SC, 1.5, [6, 4]); g.line(o.map(q => [q[0], q[1]]), BR, 2.6); g.line(o.map(q => [q[0], -1.6 + .5 * q[2] / p.u]), WH, 1.6); g.text('push', g.X(4.95), g.Y(-1.6) - 12, WH, 'right'); },
    read(p) { const o = this.run(p), m = Math.min(...o.map(q => q[1])); return `It plans ${f(p.h * .05, 2)} s ahead. ` + (m < -.15 ? `It overshoots by ${f(-m, 2)} m, because by the time it sees the target coming it can no longer brake.` : 'It starts braking early enough to stop on the target.'); }
  },
  impedance: {
    ctrls: [['k', 'Stiffness K', 50, 2000, 500, v => f(v, 0) + ' N/m', 'log'], ['x', 'Target, beyond the wall', 0, 40, 15, v => f(v, 0) + ' mm']],
    draw(g, p) { const kw = 20000, m = 2, D = 2 * Math.sqrt(m * p.k); let x = -.05, v = 0, o = []; for (let t = 0; t < 1; t += .0002) { const fw = x > 0 ? kw * x + 60 * v : 0; v += (p.k * (p.x / 1000 - x) - D * v - Math.max(0, fw)) / m * .0002; x += v * .0002; if (Math.round(t / .0002) % 20 === 0) o.push([t, Math.max(0, fw)]); } const top = Math.max(10, ...o.map(q => q[1])) * 1.15; g.frame(0, 1, 0, top, 'seconds', 'contact force, newtons', [16, 14, 34, 50]); g.line(o, BR, 2.6); },
    read(p) { return `It settles at about ${f(p.k * p.x / 1000 * 20000 / (20000 + p.k), 1)} N: stiffness times the distance the wall refuses to give. A position controller is this with K very large.`; }
  },
  capstan: {
    ctrls: [['a', 'Total bend', 0, 720, 180, v => f(v, 0) + '°'], ['m', 'Friction coefficient', .03, .4, .15, v => f(v, 2)]],
    draw(g, p) { g.frame(0, 720, 0, 100, 'total bend, degrees', 'tension that arrives, %'); const o = []; for (let a = 0; a <= 720; a += 10) o.push([a, 100 * Math.exp(-p.m * a / 57.2958)]); g.line(o, BR, 2.6); g.dot(g.X(p.a), g.Y(100 * Math.exp(-p.m * p.a / 57.2958)), 6, WH); },
    read(p) { const e = Math.exp(-p.m * p.a / 57.2958); return `Pull with 100 N and ${f(100 * e, 0)} N arrives. Release and it takes just as much to come back, so the joint also has a dead zone of about ${f(100 / e - 100 * e, 0)} N.`; }
  },
  backlash: {
    ctrls: [['b', 'Gap', 0, 4, 1, v => f(v, 1) + '°'], ['a', 'Size of the movement', .5, 10, 3, v => '±' + f(v, 1) + '°']],
    draw(g, p) { const T = Math.max(1, p.a * 1.2); g.frame(0, 2, -T, T, 'cycles', 'degrees', [40, 14, 34, 44]); let y = 0; const i = [], o = []; for (let t = 0; t <= 2; t += .005) { const u = p.a * Math.sin(6.2832 * t); if (u - y > p.b / 2) y = u - p.b / 2; if (u - y < -p.b / 2) y = u + p.b / 2; i.push([t, u]); o.push([t, y]); } g.line(i, 'rgba(207,214,255,.8)', 1.8); g.line(o, BR, 2.6); g.text('pale: motor   brass: output', g.w - 14, 13, SC, 'right'); },
    read(p) { return p.b / 2 >= p.a ? 'The motor moves inside the gap. The output never notices.' : `The output reaches ±${f(p.a - p.b / 2, 1)}° and stands still for a part of every reversal. An encoder on the motor sees none of this.`; }
  },
  stereo: {
    ctrls: [['b', 'Distance between cameras', 20, 300, 60, v => f(v, 0) + ' mm'], ['z', 'Distance to object', .3, 10, 2, v => f(v, 1) + ' m']],
    draw(g, p) { const E = z => z * z / (700 * p.b / 1000) * .5 * 100, top = Math.max(5, E(10) * 1.05); g.frame(0, 10, 0, top, 'distance, metres', 'depth error, cm', [16, 14, 34, 50]); const o = []; for (let z = .1; z <= 10; z += .1) o.push([z, E(z)]); g.line(o, BR, 2.6); g.dot(g.X(p.z), g.Y(E(p.z)), 6, WH); },
    read(p) { const e = p.z * p.z / (700 * p.b / 1000) * .5; return `Half a pixel of matching error becomes ${f(e * 100, 1)} cm at ${f(p.z, 1)} m, and four times that at twice the distance. Assumes a 700-pixel focal length.`; }
  },
  timestep: {
    ctrls: [['k', 'Floor stiffness', 1000, 1000000, 50000, v => f(v / 1000, 0) + ' kN/m', 'log'], ['d', 'Time step', .1, 10, 2, v => f(v, 1) + ' ms', 'log']],
    draw(g, p) { const dt = p.d / 1000; let y = .5, v = 0, o = [], hi = .5; for (let t = 0; t < 2; t += dt) { const a = -9.81 + (y < 0 ? -p.k * y : 0); const vn = v + a * dt; y += (v + vn) / 2 * dt; v = vn; o.push([t, y]); hi = Math.max(hi, y); if (y > 40) break; } const top = Math.min(3, Math.max(1, hi * 1.1)); g.frame(0, 2, -.1, top, 'seconds', 'height, metres'); g.line([[0, .5], [2, .5]], SC, 1.5, [6, 4]); g.text('dropped from here', g.X(1.99), g.Y(.5) - 10, SC, 'right'); g.line(o, BR, 2.4); this.hi = hi; },
    read(p) { const c = 2 / Math.sqrt(p.k) * 1000; return `The ball should never rise above 0.5 m. In this run it reached ${this.hi > 40 ? 'the ceiling and kept going' : f(this.hi, 2) + ' m'}. The rule of thumb for this floor is a step under ${f(c, 1)} ms, and contact needs a margin well below it.`; }
  },
  beam: {
    ctrls: [['D', 'Outer diameter', 10, 60, 25, v => f(v, 0) + ' mm'], ['w', 'Wall', 1, 8, 2, v => f(v, 1) + ' mm'], ['L', 'Length', 100, 500, 250, v => f(v, 0) + ' mm']],
    d(p, E) { const D = p.D / 1000, i = Math.max(0, D - 2 * p.w / 1000), I = Math.PI / 64 * (D ** 4 - i ** 4); return 10 * (p.L / 1000) ** 3 / (3 * E * I) * 1000; },
    draw(g, p) { const x0 = 40, s = (g.w - 70) / 500, y0 = g.h * .3; g.raw([[0, 0], [x0, 0], [x0, g.h], [0, g.h]], null, 0, '#313da2'); [[2.3e9, BR, 'PLA or nylon print'], [69e9, SC, 'aluminium']].forEach(([E, c]) => { const d = this.d(p, E), o = []; for (let q = 0; q <= 1; q += .04) o.push([x0 + q * p.L * s, y0 + Math.min(g.h * .62, d * 6) * (3 * q * q - q ** 3) / 2]); g.raw(o, c, Math.max(3, p.D * s * .35)); }); g.arrow(x0 + p.L * s, 8, 0, y0 - 26, WH); g.text('10 N', x0 + p.L * s - 10, 16, WH, 'right'); g.text('brass: printed plastic   pale: aluminium   bending drawn 6 times too large', 48, g.h - 12); },
    read(p) { return `Printed tip drops ${f(this.d(p, 2.3e9), 2)} mm, aluminium ${f(this.d(p, 69e9), 3)} mm. ` + 'Diameter counts to about the third power for a thin tube, wall only once.'; }
  }
};

export function mount(box) {
  const d = M[box.dataset.id]; if (!d || box.dataset.on) return; box.dataset.on = 1;
  const cv = box.querySelector('canvas'), ctr = box.querySelector('.ctrls'), read = box.querySelector('.read'), p = {}; let q = 0;
  d.ctrls.forEach(([k, label, lo, hi, v, show, kind], i) => {
    const l = kind === 'log' ? log(lo, hi) : null; p[k] = v;
    const id = `${box.dataset.id}-${k}-${i}`, inp = Object.assign(document.createElement('input'), { type: 'range', id, min: l ? 0 : lo, max: l ? 1 : hi, step: kind === 'int' ? 1 : l ? .001 : +((hi - lo) / 300).toPrecision(4) });
    inp.value = l ? l.from(v) : v; const out = document.createElement('output'), lab = document.createElement('label'); lab.htmlFor = id;
    const set = () => { p[k] = l ? l.to(+inp.value) : +inp.value; if (k === 'e' && Math.abs(p[k]) < .003) p[k] = 0; out.textContent = show(p[k]); inp.setAttribute('aria-valuetext', out.textContent); if (!q) q = requestAnimationFrame(draw); };
    inp.addEventListener('input', set); const s = document.createElement('span'); s.textContent = label; lab.append(s, out, inp); ctr.append(lab); out.textContent = show(v);
  });
  function draw() { q = 0; const r = cv.getBoundingClientRect(), dpr = Math.min(devicePixelRatio || 1, 2.5); if (!r.width) return; if (cv.width !== Math.round(r.width * dpr)) { cv.width = Math.round(r.width * dpr); cv.height = Math.round(r.height * dpr); } const c = cv.getContext('2d'); c.setTransform(dpr, 0, 0, dpr, 0, 0); c.clearRect(0, 0, r.width, r.height); d.draw(new G(c, r.width, r.height), p); read.textContent = d.read(p); }
  new ResizeObserver(() => { if (!q) q = requestAnimationFrame(draw); }).observe(cv); document.fonts.ready.then(draw);
}
