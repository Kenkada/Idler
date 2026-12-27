#!/usr/bin/env python3
"""Turn issues/*.json into the static site in _site/. Standard library only, plus node for the maths."""
import datetime as dt, html, json, os, re, shutil, subprocess, sys
from pathlib import Path

ROOT = Path(__file__).parent
OUT = ROOT / "_site"
FIELDS = {"mechanisms": "Mechanisms and actuators", "control": "Control", "perception": "Perception and sensing",
          "thermal": "Heat, energy and materials", "simulation": "Simulation and design tools",
          "field": "Robots at work", "foundations": "Foundations"}
MODELS = json.loads((ROOT / "plan/models.json").read_text())
esc = lambda s: html.escape(str(s), quote=True)
tex_map = {}


def collect(node, found):
    if isinstance(node, dict):
        if node.get("tex"): found.add((node["tex"], True))
        for sym in node.get("legend") or []: found.add((sym[0], False))
        for v in node.values(): collect(v, found)
    elif isinstance(node, list):
        for v in node: collect(v, found)
    elif isinstance(node, str):
        for t in re.findall(r"(?<!\\)\$([^$\n]+?)(?<!\\)\$", node): found.add((t, False))


def render_tex(found):
    items = sorted(found)
    js = ("const k=require(process.argv[1]);const a=JSON.parse(require('fs').readFileSync(0,'utf8'));"
          "console.log(JSON.stringify(a.map(([t,d])=>{try{return k.renderToString(t,{displayMode:d,throwOnError:true})}catch(e){return null}})))")
    r = subprocess.run(["node", "-e", js, str(ROOT / "site/katex/katex.min.js")], input=json.dumps(items), capture_output=True, text=True, check=True)
    for (t, d), h in zip(items, json.loads(r.stdout)):
        tex_map[(t, d)] = h or f"<code>{esc(t)}</code>"


def safe_url(u):
    return u if re.match(r"https?://[^\s\"'<>]+$", str(u or "")) else "#"


def inline(s):
    keep = []
    def stash(h): keep.append(h); return f"\x00{len(keep)-1}\x00"
    s = re.sub(r"(?<!\\)\$([^$\n]+?)(?<!\\)\$", lambda m: stash(tex_map.get((m[1], False), esc(m[1]))), str(s))
    s = re.sub(r"\[([^\]]+)\]\((https?://[^)\s]+)\)", lambda m: stash(f'<a href="{esc(safe_url(m[2]))}">{esc(m[1])}</a>'), s)
    s = html.escape(s.replace("\\$", "$"), quote=False)
    s = re.sub(r"\*\*(.+?)\*\*", r"<strong>\1</strong>", s)
    s = re.sub(r"(?<![\w*])\*(?!\s)(.+?)(?<!\s)\*(?![\w*])", r"<em>\1</em>", s)
    s = re.sub(r"(^|[\s(\[])\"", r"\1“", s).replace('"', "”")
    s = re.sub(r"(\w)'(\w)", r"\1’\2", s); s = re.sub(r"(^|[\s(])'", r"\1‘", s).replace("'", "’")
    return re.sub(r"\x00(\d+)\x00", lambda m: keep[int(m[1])], s)


def plain(s): return re.sub(r"[$*]", "", re.sub(r"\[([^\]]+)\]\([^)]+\)", r"\1", str(s)))
def nice(d, year=True):
    x = dt.date.fromisoformat(d); return f"{x.day} {x:%B}" + (f" {x.year}" if year else "")
def weekday(d): return f"{dt.date.fromisoformat(d):%A}"


def words(node):
    if isinstance(node, dict): return sum(words(v) for k, v in node.items() if k not in ("src", "alt", "id", "t", "tex", "url", "credit", "hint", "legend"))
    if isinstance(node, list): return sum(map(words, node))
    return len(node.split()) if isinstance(node, str) else 0


def minutes(issue):
    r, e = issue.get("report"), issue.get("essay")
    rm = em = 0
    if r:
        w = words(r["sections"]); blocks = [b for s in r["sections"] for b in s["blocks"]]
        rm = round(w / 210 + sum({"model": 1.5, "figure": .4, "bars": .4, "flow": .4, "eq": .4, "video": 0, "attempt": 3}.get(b["t"], 0) for b in blocks))
    if e: em = max(2, round(words(e["paragraphs"]) / 200))
    return rm, em


def flow_svg(b):
    nodes, back = b["nodes"], b.get("back"); ids = [n[0] for n in nodes]; n = len(nodes); out = []
    def wrap(t, k):
        lines = [""]
        for w in str(t).split():
            if lines[-1] and len(lines[-1]) + len(w) + 1 > k: lines.append(w)
            else: lines[-1] = (lines[-1] + " " + w).strip()
        return lines
    uid = abs(hash(json.dumps(b))) % 99999
    # wide
    W, gap = 960, 34; bw = min(200, (W - gap * (n - 1)) / n); x0 = (W - bw * n - gap * (n - 1)) / 2
    bodies = [(wrap(nd[1], int(bw / 8.6)), wrap(nd[2] if len(nd) > 2 else "", int(bw / 7))) for nd in nodes]
    bh = max(len(a) * 19 + len(c) * 17 for a, c in bodies) + 24; top = 58 if back else 6; s = []
    for i, (nd, (a, c)) in enumerate(zip(nodes, bodies)):
        x = x0 + i * (bw + gap); s.append(f'<rect class="n" x="{x:.0f}" y="{top}" width="{bw:.0f}" height="{bh}"/>'); y = top + 25
        for l in a: s.append(f'<text x="{x+12:.0f}" y="{y}">{esc(l)}</text>'); y += 19
        for l in c: s.append(f'<text class="s" x="{x+12:.0f}" y="{y}">{esc(l)}</text>'); y += 17
        if i < n - 1:
            xa, ym = x + bw, top + bh / 2; s.append(f'<path class="w" pathLength="1" d="M{xa:.0f} {ym}H{xa+gap-9:.0f}"/><path class="hd" d="M{xa+gap-1:.0f} {ym}l-11-5v10z"/>')
    if back and back["from"] in ids and back["to"] in ids:
        cx = lambda k: x0 + ids.index(k) * (bw + gap) + bw / 2; a, z = cx(back["from"]), cx(back["to"])
        s.append(f'<path class="r" pathLength="1" d="M{a:.0f} {top}V26H{z:.0f}V{top-10}"/><path class="hr" d="M{z:.0f} {top-1}l-5-11h10z"/><text class="s" x="{(a+z)/2:.0f}" y="17" text-anchor="middle">{esc(back["label"])}</text>')
    wide = f'<svg class="wide" viewBox="0 0 {W} {top+bh+4}" role="img" aria-label="{esc(b["title"])}">{"".join(s)}</svg>'
    # tall
    s, y, pos = [], 4, {}; bw, W = 236, 330
    for i, nd in enumerate(nodes):
        a, c = wrap(nd[1], 26), wrap(nd[2] if len(nd) > 2 else "", 32); h = len(a) * 19 + len(c) * 17 + 20
        s.append(f'<rect class="n" x="2" y="{y}" width="{bw}" height="{h}"/>'); ty = y + 23; pos[nd[0]] = y + h / 2
        for l in a: s.append(f'<text x="14" y="{ty}">{esc(l)}</text>'); ty += 19
        for l in c: s.append(f'<text class="s" x="14" y="{ty}">{esc(l)}</text>'); ty += 17
        y += h
        if i < n - 1: s.append(f'<path class="w" pathLength="1" d="M{bw/2:.0f} {y}V{y+17}"/><path class="hd" d="M{bw/2:.0f} {y+26}l-5-11h10z"/>'); y += 27
    if back and back["from"] in pos and back["to"] in pos:
        a, z = pos[back["from"]], pos[back["to"]]
        s.append(f'<path class="r" pathLength="1" d="M{bw+2} {a}H{bw+26}V{z}H{bw+13}"/><path class="hr" d="M{bw+4} {z}l11-5v10z"/>')
        for i, l in enumerate(wrap(back["label"], 8)): s.append(f'<text class="s" x="{bw+32}" y="{(a+z)/2-6+i*16:.0f}">{esc(l)}</text>')
    return wide + f'<svg class="tall" viewBox="0 0 {W} {y+4}" aria-hidden="true">{"".join(s)}</svg>'


def bars(b):
    ser, rows, unit = b["series"], b["rows"], b.get("unit", ""); top = b.get("max") or (100 if unit == "%" else max(v for r in rows for v in r[1:] if v is not None))
    val = lambda v: "" if v is None else f"{v:g}{unit}"
    key = "" if len(ser) < 2 else '<ul class="key">' + "".join(f'<li><i style="--c:var(--c{i+1})"></i>{esc(x)}</li>' for i, x in enumerate(ser)) + "</ul>"
    rr = "".join(f'<div class="row"><div class="lab">{esc(r[0])}</div><div>' + "".join(
        f'<div class="bar" title="{esc(ser[i])}: {val(v)}"><i style="--c:var(--c{i+1});--v:{max(0, v)/top:.4f}"></i>{val(v)}</div>' for i, v in enumerate(r[1:]) if v is not None) + "</div></div>" for r in rows)
    table = "<table><tr><th></th>" + "".join(f"<th>{esc(x)}</th>" for x in ser) + "</tr>" + "".join(f"<tr><th>{esc(r[0])}</th>" + "".join(f"<td>{val(v)}</td>" for v in r[1:]) + "</tr>" for r in rows) + "</table>"
    return (f'<figure><div class="chart"><h4>{inline(b["title"])}</h4>' + (f'<p class="sub">{inline(b["note"])}</p>' if b.get("note") else "") +
            f'{key}<div class="rows">{rr}</div><details><summary>Show as a table</summary>{table}</details></div>' +
            (f'<figcaption>{inline(b["credit"])}.</figcaption>' if b.get("credit") else "") + "</figure>")


def model(mid, ask=None):
    m = MODELS[mid]
    return (f'<div class="model" data-id="{mid}"><h4>{esc(m["title"])}</h4><p class="ask">{inline(ask or m["ask"])}</p><canvas role="img" aria-label="{esc(m["title"])}, live plot"></canvas>'
            f'<div class="ctrls"></div><p class="read" aria-live="polite"><noscript>This model needs JavaScript.</noscript></p><div class="eqn">{tex_map.get((m["tex"], True), "")}</div></div>')


def block(b, issue, root):
    t, src = b["t"], issue.get("report", {}).get("source", {})
    if t == "p": return f"<p>{inline(b['text'])}</p>"
    if t == "h": return f"<h3>{inline(b['text'])}</h3>"
    if t == "list": return "<ul>" + "".join(f"<li>{inline(x)}</li>" for x in b["items"]) + "</ul>"
    if t == "note":
        return f'<aside class="note"><b class="t">{inline(b["title"])}</b>{inline(b["text"])}' + ('<span class="own">Our own working. It isn’t in the paper.</span>' if b.get("own") else "") + "</aside>"
    if t == "eq":
        return (f'<div class="eq"><div class="tex">{tex_map[(b["tex"], True)]}</div>' + (f'<p class="say">{inline(b["say"])}</p>' if b.get("say") else "") +
                ("<dl>" + "".join(f"<dt>{tex_map[(a, False)]}</dt><dd>{inline(c)}</dd>" for a, c in b["legend"]) + "</dl>" if b.get("legend") else "") + "</div>")
    if t == "figure":
        cred = b.get("credit", ""); lic = f'<span class="credit">{esc(cred)}, <a href="{esc(safe_url(src.get("license_url")))}">{esc(src.get("license"))}</a>.</span>' if cred else ""
        pad = " pad" if b["src"].endswith((".svg", ".png")) else ""
        return f'<figure><button class="shot{pad}" aria-label="Enlarge the figure"><img src="{root}media/{issue["date"]}/{esc(b["src"])}" alt="{esc(b["alt"])}" loading="lazy" decoding="async"></button><figcaption>{inline(b["caption"])} {lic}</figcaption></figure>'
    if t == "flow": return f'<figure><div class="flow"><h4>{inline(b["title"])}</h4>{flow_svg(b)}</div><figcaption>{inline(b.get("caption", ""))}</figcaption></figure>'
    if t == "bars": return bars(b)
    if t == "model": return model(b["id"], b.get("ask"))
    if t == "video":
        v = b["id"]; who = f', {esc(b["channel"])}' if b.get("channel") else ""
        return (f'<figure class="video"><button data-id="{esc(v)}" aria-label="Play: {esc(b["title"])}" style="background-image:url(https://i.ytimg.com/vi/{esc(v)}/hqdefault.jpg)"><span>Play video</span></button>'
                f'<figcaption><b>{esc(b["title"])}</b>{who}. {inline(b["why"])} <a href="https://www.youtube.com/watch?v={esc(v)}">Open on YouTube</a></figcaption></figure>')
    if t == "attempt":
        hint = f'<details style="margin-top:1rem"><summary>A hint</summary><p style="margin-top:.5rem">{inline(b["hint"])}</p></details>' if b.get("hint") else ""
        return (f'<div class="try"><p>{inline(b["prompt"])}</p><textarea data-key="{issue["date"]}/try" data-about="{esc(plain(issue["report"]["title"]))}" aria-label="Your approach" placeholder="Rough is fine. A sketch on paper counts too."></textarea><p class="saved" aria-live="polite"></p>{hint}'
                '<div class="btnrow"><button class="btn" id="reveal">Show me the method</button></div></div>')
    raise ValueError(f"unknown block {t}")


def shell(title, body, root, date="", desc="", cur="", cls="", bar=False):
    nav = "".join(f'<a href="{root}{h}"' + (' aria-current="page"' if cur == n else "") + f">{n}</a>" for n, h in (("Today", "index.html"), ("Issues", "issues.html"), ("Models", "models.html"), ("Notebook", "notebook.html")))
    top = f'<header class="top wrap"><a class="name" href="{root}index.html">Idler</a><nav aria-label="Main">{nav}</nav></header>'
    foot = (f'<footer class="foot"><div class="wrap"><p>An idler gear passes motion between two others. Every day, one report on robotics and one essay on anything else. Research and drafts are made by AI models and checked by code against their sources, so follow the links before you rely on a claim.</p>'
            f'<label>Theme <select id="theme"><option value="auto">Auto</option><option value="light">Light</option><option value="dark">Dark</option></select></label><a href="{root}feed.xml">RSS</a></div></footer>')
    return (f'<!doctype html><html lang="en"><head><meta charset="utf-8"><meta name="viewport" content="width=device-width,initial-scale=1"><title>{esc(title)}</title><meta name="description" content="{esc(desc)}">'
            f'<meta name="theme-color" content="#26318c"><link rel="icon" href="{root}icon.svg" type="image/svg+xml"><link rel="alternate" type="application/rss+xml" href="{root}feed.xml" title="Idler"><link rel="stylesheet" href="{root}katex/katex.min.css"><link rel="stylesheet" href="{root}css/idler.css?v={VER}">'
            "<script>document.documentElement.classList.add('js');try{var t=JSON.parse(localStorage.getItem('idler.theme'));if(t&&t!='auto')document.documentElement.dataset.theme=t}catch(e){}</script>"
            f'<script type="module" src="{root}js/app.js?v={VER}"></script></head><body class="{cls}" data-root="{root}" data-date="{date}"><a class="skip" href="#main">Skip to the text</a>' + ('<div class="rack" aria-hidden="true"><i></i></div>' if bar else "") + body.replace("{{top}}", top) + foot + "</body></html>")


def gear(root, small=False):
    return f'<div class="gear" data-root="{root}"' + (' data-small="1"' if small else "") + '><canvas></canvas><p class="gear-say" aria-live="polite"></p></div>'


def source_line(s):
    a = s["authors"]; who = ", ".join(a[:4]) + (f" and {len(a)-4} others" if len(a) > 4 else ""); labs = f" ({', '.join(s['labs'])})" if s.get("labs") else ""
    return f'From <a href="{esc(safe_url(s["url"]))}">{esc(s["title"])}</a>, by {esc(who)}{esc(labs)}, {s["published"][:4] if s.get("older") else nice(s["published"])}. ' + (f'Older work, chosen because it has lasted{", cited " + format(s["cited"], ",") + " times" if s.get("cited") else ""}.' if s.get("older") else f'{esc(s["kind"])}.')


def report_page(iss):
    r, d, root = iss["report"], iss["date"], "../../"; rm, em = minutes(iss); secs, held = [], False
    for s in r["sections"]:
        secs.append(f'<section class="sec{" held" if held else ""}" id="{esc(s["id"])}"><h2>{inline(s["title"])}</h2><div class="body">' + "".join(block(b, iss, root) for b in s["blocks"]) + "</div></section>")
        if any(b["t"] == "attempt" for b in s["blocks"]): held = True
    items = esc(json.dumps(r["recall"], ensure_ascii=False).replace("$", ""))
    lead = block(r["lead"], iss, root) if r.get("lead") else ""
    body = (f'<div class="rhead">{{{{top}}}}<div class="wrap"><h1 style="view-transition-name:r{d}">{inline(r["title"])}</h1><p class="deck">{inline(r["deck"])}</p><p class="who">{source_line(r["source"])}</p><p class="who">{FIELDS[iss["field"]]}. About {rm} minutes with the models and your own attempt.</p></div></div>'
            f'<main id="main"><article id="read" class="wrap"><div class="lead">{lead}</div>' + "".join(secs) +
            f'<section class="sec{" held" if held else ""}" id="recall"><h2>Say it back</h2><div class="body"><p>Answer out loud or on paper first. Questions you mark come back on the front page after 1, 7, 30 and 90 days.</p><ol class="recall" data-items="{items}"></ol></div></section></article>'
            f'<div class="done"><div class="wrap"><h2>That’s the report</h2><p>It turns today’s tooth halfway. The essay does the other half.</p><div class="btnrow"><button class="go" id="finish" data-part="r">Mark the report as read</button>' + (f'<a class="go plain" href="essay.html">Read the essay, {em} min</a>' if iss.get("essay") else "") + f'</div></div>{gear(root, True)}</div></main>')
    return shell(plain(r["title"]) + " | Idler", body, root, d, plain(r["deck"]), bar=True)


def essay_page(iss):
    e, d, root = iss["essay"], iss["date"], "../../"; rm, em = minutes(iss); out = []; c = e["craft"]; n = 0
    for i, p in enumerate(e["paragraphs"]):
        h, notes = inline(p), []
        for s in c["spots"]:
            q = inline(s["quote"])
            if q in h: h = h.replace(q, f'<span class="spot">{q}</span>', 1); notes.append(f'<div class="cnote"><div><p>{inline(s["note"])}</p></div></div>')
        out.append(f"<p>{h}</p>" + "".join(notes)); f = e.get("figure")
        if f and f.get("after") == i:
            cred = f' <span class="credit">{esc(f["credit"])}.</span>' if f.get("credit") else ""
            out.append(f'<figure><button class="shot pad" aria-label="Enlarge the picture"><img src="{root}media/{d}/{esc(f["src"])}" alt="{esc(f["alt"])}" loading="lazy"></button><figcaption>{inline(f["caption"])}{cred}</figcaption></figure>')
    wl = "".join(f'<li><b>{esc(w["word"])}</b><button data-word="{esc(json.dumps(w, ensure_ascii=False))}">Keep</button><p>{inline(w["sense"])}</p><p class="l">{inline(w["line"])}</p></li>' for w in e["words"])
    src = "".join(f'<p><a href="{esc(safe_url(s["url"]))}">{esc(s["title"])}</a></p>' for s in e["sources"])
    body = (f'<div class="essay">{{{{top}}}}<main id="main"><article class="wrap"><header class="ehead"><h1 style="view-transition-name:e{d}">{inline(e["title"])}</h1><p class="deck">{inline(e["deck"])}</p>'
            f'<div class="etool"><button class="btn quiet" id="craft" aria-pressed="false">Show the craft</button><span>{em} minutes. Read it once clean, then again with the craft showing.</span></div></header><div class="prose" id="read">{"".join(out)}</div>'
            f'<div class="after"><section><h2>What to notice: {esc(c["name"][0].lower() + c["name"][1:])}</h2><p>{inline(c["note"])}</p></section><section><h2>Words worth keeping</h2><ul class="words">{wl}</ul></section>'
            f'<section class="try"><h2>Your turn</h2><p>{inline(e["exercise"])}</p><textarea data-key="{d}/write" data-about="{esc(plain(e["title"]))}" aria-label="Your writing"></textarea><p class="saved" aria-live="polite"></p></section>'
            f'<section class="src"><h2 style="color:var(--ink)">Where the facts come from</h2>{src}</section></div></article>'
            f'<div class="done"><div class="wrap"><h2>That’s the essay</h2><div class="btnrow"><button class="go" id="finish" data-part="e">Mark the essay as read</button>' + (f'<a class="go plain" href="report.html">Read the report, {rm} min</a>' if iss.get("report") else "") + f'</div></div>{gear(root, True)}</div></main></div>')
    return shell(plain(e["title"]) + " | Idler", body, root, d, plain(e["deck"]), bar=True)


def home(iss):
    d = iss["date"]; rm, em = minutes(iss); p = f"d/{d}/"; r, e = iss.get("report"), iss.get("essay")
    left = (f'<div><h1 style="view-transition-name:r{d}"><a href="{p}report.html">{inline(r["title"])}</a></h1><p>{inline(r["deck"])}</p><a class="go" href="{p}report.html">Read the report, {rm} min</a></div>' if r else
            f'<div><h1>No report today</h1><p>{esc(iss.get("skipped", "No paper passed the checks last night."))} The essay and short notes are here as usual.</p></div>')
    right = f'<div><h2 style="view-transition-name:e{d}"><a href="{p}essay.html">{inline(e["title"])}</a></h2><p>{inline(e["deck"])}</p><a class="go plain" href="{p}essay.html">Read the essay, {em} min</a></div>' if e else ""
    note = " This is a sample issue. The daily ones begin on 1 January 2027." if iss.get("sample") else ""
    briefs = "".join(f'<article class="brief"><h3>{inline(b["title"])}</h3><p>{inline(b["body"])}</p><p class="look">{inline(b["look"])}</p><p><a href="{esc(safe_url(b["url"]))}">Read it on {esc(b["from"])}</a></p></article>' for b in iss.get("briefs", []))
    body = (f'<div class="hero">{{{{top}}}}<main id="main"><div class="wrap"><p class="date">{weekday(d)}, {nice(d)}.{note}</p><div class="pair">{left}{right}</div></div>{gear("")}</main></div>'
            '<section class="wrap" id="due" hidden style="padding-top:3rem"><h2 class="plainh">Do you still have it?</h2><ol class="recall" style="margin-top:1rem"></ol></section>' +
            (f'<section class="briefs wrap"><h2>Also worth ten minutes</h2><div class="brieflist">{briefs}</div></section>' if briefs else ""))
    return shell("Idler, a daily report and an essay", body, "", d, "One robotics paper explained properly and one well-made essay, every day.", "Today")


def listing(issues):
    rows = "".join(f'<li class="issue" data-field="{i["field"]}"><time datetime="{i["date"]}">{nice(i["date"])}</time><div class="r">' + (f'<a data-read="{i["date"]}/r" href="d/{i["date"]}/report.html">{inline(i["report"]["title"])}</a>' if i.get("report") else "No report") + "</div>" +
                   (f'<div class="e"><a data-read="{i["date"]}/e" href="d/{i["date"]}/essay.html">{inline(i["essay"]["title"])}</a></div>' if i.get("essay") else "") + "</li>" for i in issues)
    used = [f for f in FIELDS if any(i["field"] == f for i in issues)]
    fl = '<div class="filters"><button data-f="all" aria-pressed="true">Everything</button>' + "".join(f'<button data-f="{f}" aria-pressed="false">{FIELDS[f]}</button>' for f in used) + "</div>" if len(used) > 1 else ""
    return shell("All issues | Idler", f'{{{{top}}}}<main id="main" class="page"><div class="wrap"><h1>All issues</h1>{fl}<ul style="list-style:none;padding:0;margin-top:2rem">{rows}</ul></div></main>', "", cur="Issues")


def feed(issues, base):
    it = "".join(f"<item><title>{esc(plain(i[k]['title']))}</title><link>{base}d/{i['date']}/{k}.html</link><guid>{base}d/{i['date']}/{k}.html</guid><pubDate>{dt.date.fromisoformat(i['date']):%a, %d %b %Y} 00:30:00 +0000</pubDate><description>{esc(plain(i[k]['deck']))}</description></item>" for i in issues[:30] for k in ("report", "essay") if i.get(k))
    return f'<?xml version="1.0" encoding="utf-8"?><rss version="2.0"><channel><title>Idler</title><link>{base}</link><description>One robotics report and one essay a day</description>{it}</channel></rss>'


def main():
    global VER
    VER = dt.datetime.now(dt.timezone.utc).strftime("%y%m%d%H%M")
    today = (dt.datetime.now(dt.timezone.utc) + dt.timedelta(hours=5, minutes=30)).date().isoformat()   # India
    issues = sorted((i for i in (json.loads(p.read_text()) for p in (ROOT / "issues").glob("20*.json")) if i["date"] <= today), key=lambda i: i["date"], reverse=True)
    if not issues: sys.exit("no issues to build")
    found = {(m["tex"], True) for m in MODELS.values()}; collect(issues, found); render_tex(found)
    shutil.rmtree(OUT, ignore_errors=True); shutil.copytree(ROOT / "site", OUT, ignore=shutil.ignore_patterns("katex.min.js")); shutil.copytree(ROOT / "media", OUT / "media")
    site = os.environ.get("SITE_URL", "https://kenkada.github.io/Idler/"); base_path = "/" + site.split("//", 1)[1].split("/", 1)[1]
    w = lambda p, s: ((OUT / p).parent.mkdir(parents=True, exist_ok=True), (OUT / p).write_text(s))
    w("index.html", home(issues[0])); w("issues.html", listing(issues))
    for i in issues:
        if i.get("report"): w(f"d/{i['date']}/report.html", report_page(i))
        if i.get("essay"): w(f"d/{i['date']}/essay.html", essay_page(i))
    w("models.html", shell("Working models | Idler", '{{top}}<main id="main" class="page"><div class="wrap"><h1>Working models</h1><p>Every small model used in the reports, in one place. Each solves the equation printed under it while you drag.</p><div class="bench">' + "".join(model(m) for m in MODELS) + "</div></div></main>", "", cur="Models"))
    w("notebook.html", shell("Notebook | Idler", '{{top}}<main id="main" class="page nb"><div class="wrap"><h1>Your notebook</h1><p>Kept in this browser only. To move it to another device, save the file here and load it there.</p><div class="btnrow"><button class="btn" id="export">Save my notebook</button><label class="btn quiet">Load a notebook<input id="import" type="file" accept="application/json" style="position:absolute;opacity:0;width:1px"></label></div><p class="saved" id="nb-msg"></p>'
      '<section id="nb-words"><h2>Words you kept</h2></section><section id="nb-try"><h2>Your own approaches</h2></section><section id="nb-write"><h2>Your writing</h2></section></div></main>', "", cur="Notebook"))
    w("404.html", shell("Not here | Idler", '{{top}}<main id="main" class="page"><div class="wrap"><h1>No issue at this address</h1><p><a href="' + base_path + 'issues.html">See every issue</a></p></div></main>', base_path))
    w("issues.json", json.dumps([{"date": i["date"], "report": f"d/{i['date']}/report.html" if i.get("report") else None, "essay": f"d/{i['date']}/essay.html" if i.get("essay") else None} for i in issues]))
    w("feed.xml", feed(issues, site)); w(".nojekyll", "")
    print(f"built {len(issues)} issue(s); newest {issues[0]['date']}, {minutes(issues[0])} min")


if __name__ == "__main__": main()
