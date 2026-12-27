import { gear, localISO } from './gear.js';
import { mount } from './models.js';
const $ = (s, r = document) => r.querySelector(s), $$ = (s, r = document) => [...r.querySelectorAll(s)];
const store = {
  get(k, d) { try { return JSON.parse(localStorage.getItem('idler.' + k)) ?? d; } catch { return d; } },
  set(k, v) { try { localStorage.setItem('idler.' + k, JSON.stringify(v)); return true; } catch { return false; } }
};
const el = (t, p = {}, ...c) => { const n = Object.assign(document.createElement(t), p); n.append(...c); return n; };
const root = document.body.dataset.root, date = document.body.dataset.date;
const plus = (d, n) => new Date(Date.parse(d) + n * 864e5).toISOString().slice(0, 10);

// theme
const pick = $('#theme'); if (pick) { pick.value = store.get('theme', 'auto'); pick.onchange = () => { store.set('theme', pick.value); if (pick.value === 'auto') delete document.documentElement.dataset.theme; else document.documentElement.dataset.theme = pick.value; }; }

// wheel
const read = store.get('read', {}); let wheel = null;
const box = $('.gear');
if (box) fetch(root + 'issues.json').then(r => r.json()).then(issues => { wheel = gear(box, { issues, read, date, small: box.dataset.small === '1' }); if (box.dataset.small !== '1') wheel.arrive(); }).catch(() => { $('.gear-say', box).textContent = 'The list of issues did not load. Reload the page to try again.'; });

// finish button
const fin = $('#finish');
if (fin) {
  const part = fin.dataset.part, show = () => { const on = !!(read[date] || {})[part]; fin.textContent = on ? 'Read. Undo' : part === 'r' ? 'Mark the report as read' : 'Mark the essay as read'; fin.classList.toggle('plain', on); };
  fin.onclick = () => { read[date] ??= {}; if (read[date][part]) delete read[date][part]; else read[date][part] = Date.now(); store.set('read', read); show(); if (wheel) { wheel.redraw(); if (read[date][part]) wheel.click(); } };
  show();
}
$$('[data-read]').forEach(a => { const [d, p] = a.dataset.read.split('/'); if ((read[d] || {})[p]) a.classList.add('isread'); });

// progress rack
const rack = $('.rack i'), art = $('#read');
if (rack && art) { const f = () => { const r = art.getBoundingClientRect(), p = (innerHeight * .6 - r.top) / r.height; rack.style.setProperty('--p', Math.max(0, Math.min(1, p)) * 100 + '%'); }; addEventListener('scroll', f, { passive: true }); f(); }

// things that draw themselves once seen
const seen = new IntersectionObserver(es => es.forEach(e => { if (e.isIntersecting) { e.target.classList.remove('wait'); seen.unobserve(e.target); } }), { threshold: .3 });
$$('.rows,.flow').forEach(n => { n.classList.add('wait'); seen.observe(n); });
const lazy = new IntersectionObserver(es => es.forEach(e => { if (e.isIntersecting) { lazy.unobserve(e.target); mount(e.target); } }), { rootMargin: '300px' });
$$('.model[data-id]').forEach(n => lazy.observe(n));

// zoom
$$('.shot').forEach(b => b.onclick = () => { const src = $('img', b), d = el('dialog', { className: 'zoom' }, el('img', { src: src.src, alt: src.alt }), el('button', { textContent: 'Close', onclick: () => d.close() })); d.onclose = () => d.remove(); document.body.append(d); d.showModal(); });

// video, loaded only on request
$$('.video button').forEach(b => b.onclick = () => { const f = el('iframe', { src: `https://www.youtube-nocookie.com/embed/${b.dataset.id}?autoplay=1`, allow: 'autoplay; encrypted-media; picture-in-picture; fullscreen', title: b.getAttribute('aria-label') }); f.referrerPolicy = 'strict-origin-when-cross-origin'; b.replaceWith(f); });

// own attempt before the method, and the writing exercise
$$('textarea[data-key]').forEach(t => {
  const notes = store.get('notes', {}), msg = t.parentElement.querySelector('.saved'); t.value = notes[t.dataset.key]?.text || ''; let h;
  t.oninput = () => { clearTimeout(h); h = setTimeout(() => { const n = store.get('notes', {}); if (t.value.trim()) n[t.dataset.key] = { text: t.value, about: t.dataset.about, at: localISO() }; else delete n[t.dataset.key]; if (msg) msg.textContent = store.set('notes', n) ? 'Saved in this browser.' : 'This browser is blocking storage, so copy your text before you leave.'; }, 500); };
});
const held = $$('.held'), reveal = $('#reveal');
if (reveal) { const open = () => { held.forEach(h => h.classList.remove('held')); reveal.hidden = true; }; const done = store.get('open', []); if (done.includes(date) || location.hash.length > 1) open(); reveal.onclick = () => { open(); store.set('open', [...new Set([...done, date])]); $('#method')?.scrollIntoView({ behavior: matchMedia('(prefers-reduced-motion:reduce)').matches ? 'auto' : 'smooth' }); }; }

// craft marks
const craft = $('#craft'); if (craft) craft.onclick = () => { const on = document.body.classList.toggle('showcraft'); craft.setAttribute('aria-pressed', on); craft.textContent = on ? 'Hide the craft' : 'Show the craft'; };

// words
const words = store.get('words', {});
$$('.words button').forEach(b => { const w = JSON.parse(b.dataset.word), show = () => { const on = !!words[w.word]; b.setAttribute('aria-pressed', on); b.textContent = on ? 'Kept' : 'Keep'; }; b.onclick = () => { if (words[w.word]) delete words[w.word]; else words[w.word] = { ...w, at: localISO() }; store.set('words', words); show(); }; show(); });

// recall: right answers come back after 1, 7, 30 and 90 days
const gaps = [1, 7, 30, 90];
function card(item, key, done) {
  const cards = store.get('recall', {}), a = el('p', { className: 'ans', textContent: item.a, hidden: true }), row = el('div', { className: 'btnrow' }), li = el('li', {}, el('p', { textContent: item.q }), a, row);
  const mark = ok => { const c = cards[key] || { level: 0 }, all = store.get('recall', {}); c.level = ok ? Math.min((c.level || 0) + 1, gaps.length) : 0; all[key] = { ...item, level: c.level, due: plus(localISO(), ok ? gaps[c.level - 1] : 1) }; store.set('recall', all); row.replaceChildren(el('span', { className: 'saved', textContent: `Back on ${new Date(all[key].due + 'T00:00Z').toLocaleDateString('en-GB', { day: 'numeric', month: 'long', timeZone: 'UTC' })}.` })); done?.(); };
  row.append(el('button', { className: 'btn quiet', textContent: 'Show the answer', onclick() { a.hidden = false; row.replaceChildren(el('button', { className: 'btn', textContent: 'I had it', onclick: () => mark(true) }), el('button', { className: 'btn quiet', textContent: 'I missed it', onclick: () => mark(false) })); } }));
  return li;
}
$$('.recall[data-items]').forEach(n => JSON.parse(n.dataset.items).forEach((it, i) => n.append(card(it, `${date}/${i}`))));
const due = $('#due'); if (due) { const list = Object.entries(store.get('recall', {})).filter(([, c]) => c.due <= localISO()); if (list.length) { due.hidden = false; const ol = $('ol', due); list.slice(0, due.dataset.max || 3).forEach(([k, c]) => ol.append(card({ q: c.q, a: c.a }, k))); } }

// all issues
const filt = $('.filters'); if (filt) $$('button', filt).forEach(b => b.onclick = () => { $$('button', filt).forEach(x => x.setAttribute('aria-pressed', x === b)); $$('.issue').forEach(i => i.hidden = b.dataset.f !== 'all' && i.dataset.field !== b.dataset.f); });

// notebook
if ($('.nb')) {
  const fill = (id, items, empty) => { const s = $(id); s.append(...(items.length ? items : [el('p', { className: 'src', textContent: empty })])); };
  fill('#nb-words', Object.values(words).map(w => el('div', { className: 'entry' }, el('b', { textContent: w.word }), `\n${w.sense}`, el('small', { textContent: w.line }))), 'No words kept yet. Press Keep beside a word at the end of any essay.');
  const notes = Object.entries(store.get('notes', {}));
  const show = p => notes.filter(([k]) => k.endsWith(p)).reverse().map(([, n]) => el('div', { className: 'entry' }, el('small', { textContent: `${n.about}, ${n.at}` }), n.text));
  fill('#nb-try', show('/try'), 'Nothing yet. Each report asks for your own approach before it shows the method.');
  fill('#nb-write', show('/write'), 'Nothing yet. Each essay ends with a short writing exercise.');
  $('#export').onclick = () => { const all = {}; ['read', 'words', 'notes', 'recall', 'open'].forEach(k => all[k] = store.get(k, null)); const a = el('a', { href: URL.createObjectURL(new Blob([JSON.stringify(all, null, 1)], { type: 'application/json' })), download: 'idler-notebook.json' }); a.click(); };
  $('#import').onchange = async e => { const m = $('#nb-msg'); try { const o = JSON.parse(await e.target.files[0].text()); let n = 0; for (const k of ['read', 'words', 'notes', 'recall']) if (o[k] && typeof o[k] === 'object') { store.set(k, { ...store.get(k, {}), ...o[k] }); n++; } if (!n) throw 0; location.reload(); } catch { m.textContent = 'That file is not an Idler notebook. Choose the idler-notebook.json you saved from this page.'; } };
}
