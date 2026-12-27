#!/usr/bin/env python3
"""Make one issue: choose a paper, read it, write the report, write the notes and the essay, check everything, save."""
import argparse, datetime as dt, json, random, re, sys, time, traceback, urllib.error, urllib.parse
from pathlib import Path
from zoneinfo import ZoneInfo
from . import checks, paper, sources
from .llm import LLM, OutOfModels

ROOT = Path(__file__).parent.parent
CFG = json.loads((ROOT / "config.json").read_text())
MODELS = json.loads((ROOT / "plan/models.json").read_text())
FIELDS = list(CFG["fields"])
ORDER = ["aim", "before", "attempt", "method", "new", "evidence", "breaks", "conclusion", "build"]
VISUAL = ("figure", "bars", "flow", "model", "eq", "video")
LOG = []


def log(s): print(s, flush=True); LOG.append(s)
def fill(name, **k):
    t = (ROOT / f"prompts/{name}.md").read_text()
    for a, b in k.items(): t = t.replace("{" + a + "}", b if isinstance(b, str) else json.dumps(b, ensure_ascii=False))
    return t
def dump(o): return json.dumps(o, ensure_ascii=False)
def words(o): return sum(len(re.sub(r"\$[^$]*\$", "x", s).split()) for s in checks.strings(o, ("src", "id", "t", "url", "tex", "expr", "calc", "alt", "credit", "legend")))
def past(): return [json.loads(p.read_text()) for p in sorted((ROOT / "issues").glob("20*.json"))]


# ---------- the report ----------
def shape(d, figs):
    """Is the draft something the site can render? Returns the first problem, or None."""
    for k in ("title", "deck", "sections", "recall"):
        if not d.get(k): return f'"{k}" is missing'
    if [s.get("id") for s in d["sections"]] != ORDER: return f"sections must be exactly, in order: {', '.join(ORDER)}"
    if len(d["title"]) > 95: return "the title is longer than 95 characters"
    need = {"p": ["text"], "h": ["text"], "list": ["items"], "note": ["title", "text"], "eq": ["tex", "say"], "figure": ["src", "alt", "caption"], "bars": ["title", "series", "rows"], "flow": ["title", "nodes"], "model": ["id"], "attempt": ["prompt", "hint"]}
    blocks = [(s["id"], b) for s in d["sections"] for b in s.get("blocks") or []]
    for where, b in blocks + ([("lead", d["lead"])] if d.get("lead") else []):
        t = b.get("t")
        if t not in need: return f'unknown block type "{t}" in {where}'
        for k in need[t]:
            if not b.get(k): return f'{t} block in {where} has no "{k}"'
        if t == "figure" and b["src"] not in figs: return f'figure {b["src"]} does not exist; available: {", ".join(figs) or "none"}'
        if t == "model" and b["id"] not in MODELS: return f'model {b["id"]} does not exist'
        if t == "bars":
            if not 1 <= len(b["series"]) <= 3: return "a bars block needs one to three series"
            for r in b["rows"]:
                if len(r) != len(b["series"]) + 1 or not all(v is None or (isinstance(v, (int, float)) and v >= 0) for v in r[1:]): return f'bars "{b["title"]}": each row needs a label and {len(b["series"])} positive numbers'
        if t == "flow" and not (3 <= len(b["nodes"]) <= 5 and all(isinstance(n, list) and len(n) >= 2 for n in b["nodes"])): return "a flow needs three to five nodes, each [id, name, what it does]"
        if t == "flow" and b.get("back") and not {b["back"].get("from"), b["back"].get("to")} <= {n[0] for n in b["nodes"]}: return "flow back arrow points at a node that is not there"
        if t == "eq" and (re.search(r"\\q?quad", b["tex"]) or len(re.sub(r"\\[a-zA-Z]+|[{}_^\s]", "", max(b["tex"].split("\\\\"), key=len))) > 45): return f'equation "{b["tex"][:50]}" is too wide for a phone; one relation per eq block'
        if t == "eq" and any(not isinstance(x, list) or len(x) != 2 for x in b.get("legend") or []): return "each legend entry is [symbol, meaning]"
    if sum(b["t"] == "attempt" for _, b in blocks) != 1: return "exactly one attempt block is needed"
    if next(w for w, b in blocks if b["t"] == "attempt") != "attempt": return "the attempt block belongs in the attempt section"
    if any(not s.get("blocks") for s in d["sections"]): return "a section is empty"
    if any(not (isinstance(r, dict) and r.get("q") and r.get("a")) for r in d["recall"]): return "each recall item needs q and a"
    return None


def faults(d, text, extra):
    """Everything code can object to. Hard faults block publication; soft ones are sent back for revision."""
    body = {k: v for k, v in d.items() if k in ("title", "deck", "lead", "sections", "recall")}
    hard = ["Number not in the paper and not calculated: " + x for x in checks.unsupported(body, text, extra)] + checks.copied(body, text)
    soft = checks.slop(body) + [f"in {s['id']}: {x}" for s in d["sections"] for x in checks.dense(s["blocks"])]; n = words(d["sections"]); v = sum(b["t"] in VISUAL for s in d["sections"] for b in s["blocks"])
    if n < 1500: hard.append(f"only {n} words; write at least 1,700")
    if n > 2800: soft.append(f"{n} words; cut to under 2,600")
    if v < 6: hard.append(f"only {v} visual blocks; at least 8 are needed")
    if not any(b.get("own") and b.get("calc") for s in d["sections"] for b in s["blocks"]): soft.append("no worked calculation of your own")
    return hard, soft


def prune(d, text, extra):
    """Last resort: remove whole sentences and blocks that still hold an unsupported number, instead of publishing them."""
    bad = lambda o: bool(checks.unsupported(o, text, extra) or checks.copied(o, text))
    for s in d["sections"]:
        keep = []
        for b in s["blocks"]:
            if bad(b):
                if b["t"] == "p": b["text"] = " ".join(x for x in re.split(r"(?<=[.!?])\s+(?=[A-Z$*])", b["text"]) if not bad(x))
                elif b["t"] == "list": b["items"] = [x for x in b["items"] if not bad(x)]
                else: continue
                if not (b.get("text") or b.get("items")): continue
            keep.append(b)
        s["blocks"] = keep
    d["recall"] = [r for r in d["recall"] if not bad(r)]
    return d


def proven(today): return today.weekday() == 6 or today.toordinal() % 2 == 0   # weekday fields swap between new and older work each week


def reusable(c): return bool(c.get("licence")) and "ND" not in c["licence"][0]


def shelf(field, seen):
    """Older work chosen by hand, not yet covered."""
    rows = [r for r in json.loads((ROOT / "plan/classics.json").read_text()) if field in r["fields"]]; why = {r["id"]: r["why"] for r in rows}
    out = [{**r, "abstract": r["why"], "url": r["id"][4:], "from": "the shelf", "kind": "Older work", "note": ""} for r in rows if r["id"].startswith("pdf:")]
    try: out += sources.arxiv_ids([r["id"][6:] for r in rows if r["id"].startswith("arxiv:")])
    except Exception as e: log(f"  shelf: {e}")
    for c in out: c["shelf"] = why[c["id"]]
    return [c for c in out if c["url"] not in seen]


def older(field, today, issues, llm):
    """Papers at least two years old that others kept using, plus the hand-picked shelf."""
    f = CFG["fields"][field]; seen = {i.get("report", {}).get("source", {}).get("url") for i in issues}; until = (today - dt.timedelta(days=730)).isoformat(); picks = shelf(field, seen); log(f"  shelf: {len(picks)} waiting"); found = []
    for name, call in (("arXiv, older", lambda: sources.arxiv(f["arxiv"], "2010-01-01", until, 100, "relevance")), ("Europe PMC, most cited", lambda: sources.epmc(f["epmc"], "2005-01-01", 30, until, True))):
        try: got = call(); found += got; log(f"  {name}: {len(got)} papers")
        except Exception as e: log(f"  {name} failed: {e}")
    found = [c for c in found if c["url"] not in seen and c["id"] not in {p["id"] for p in picks}]
    try: sources.citations(found + picks)
    except Exception as e: log(f"  citation counts unavailable: {e}")
    rate = lambda c: (c.get("cited") or 0) / max(1, (today - dt.date.fromisoformat(c["date"])).days / 365)
    found = sorted([c for c in found if (c.get("cited") or 0) >= 30], key=rate, reverse=True)[:10]; pool = picks[:8] + found
    if not pool: return []
    recent = "; ".join(i["report"]["title"] for i in issues[-20:] if i.get("report")) or "none"
    pick = llm.ask("clerk", fill("pick", reader=CFG["reader"], field=f["brief"], recent=recent) + "\n\nTonight is for older work that has lasted. Judge how much the idea is still used, and how much a young engineer loses by not knowing it. Fame alone is not enough.",
                   "\n\n".join(f"id: {c['id']}\n{c['title']} ({c['date'][:4]}, cited {c.get('cited', 'unknown')} times)\n{c.get('shelf', '')} {c['abstract'][:1200]}" for c in pool), lambda d: None if any(r.get("id") in {c["id"] for c in pool} for r in d.get("ranking", [])) else "no id from the list", .2)
    by = {c["id"]: c for c in pool}; out = [by[r["id"]] for r in pick["ranking"] if r.get("id") in by]; out += [c for c in pool if c not in out]
    for c in out[:4]:
        c["older"] = True
        if "licence" not in c and c["id"].startswith("arxiv:"):
            try: c["licence"] = sources.licence(sources.get(c["url"])); time.sleep(3)
            except Exception: c["licence"] = None
        c["kind"] = "Peer reviewed" if c["kind"].startswith("Peer") else "Older work"
    return out[:4]


def candidates(field, today, issues, llm):
    f = CFG["fields"][field]; seen = {i.get("report", {}).get("source", {}).get("url") for i in issues}; out = []
    span = 400 if field == "foundations" else 45
    since = (today - dt.timedelta(days=span)).isoformat()
    for name, call in (("arXiv", lambda: sources.arxiv(f["arxiv"], since)), ("Europe PMC", lambda: sources.epmc(f["epmc"], since))):
        try: got = call(); out += got; log(f"  {name}: {len(got)} papers")
        except Exception as e: log(f"  {name} failed: {e}")
    out = [c for c in out if c["url"] not in seen]
    learned = re.compile(r"vision-language|\bVLA\b|world model|foundation model|benchmark|dataset|large language|diffusion polic", re.I)
    hands = re.compile(r"hardware|prototype|experiment|stiffness|torque|friction|fabricat|bench|measured|mechanism|actuator|dynamics|thermal|N·?m|kg", re.I)
    def score(c):
        t = c["title"] + " " + c["abstract"]; age = (today - dt.date.fromisoformat(c["date"])).days
        return len(set(m.lower() for m in hands.findall(t))) - 4 * len(set(m.lower() for m in learned.findall(t))) + 3 * any(w in t.lower() for w in f["arxiv"]) - age / 20 + 1.5 * c["kind"].startswith("Peer")
    out.sort(key=score, reverse=True); open_ones = []
    for c in out[:45]:
        if "licence" not in c:
            try: c["licence"] = sources.licence(sources.get(c["url"])); time.sleep(3)
            except Exception as e: log(f"  licence check {c['id']}: {e}"); continue
        if reusable(c): open_ones.append(c)
        if len(open_ones) == 14: break
    log(f"  {len(open_ones)} with a licence that allows reuse")
    if not open_ones: return [], out
    recent = "; ".join(i["report"]["title"] for i in issues[-20:] if i.get("report")) or "none"
    pick = llm.ask("clerk", fill("pick", reader=CFG["reader"], field=f["brief"], recent=recent), "\n\n".join(f"id: {c['id']}\n{c['title']}\n{c['abstract'][:1600]}" for c in open_ones), lambda d: None if any(r.get("id") in {c["id"] for c in open_ones} for r in d.get("ranking", [])) else "no id from the list", .2)
    by = {c["id"]: c for c in open_ones}; ranked = [by[r["id"]] for r in pick["ranking"] if r.get("id") in by]
    return ranked + [c for c in open_ones if c not in ranked], out


def report(c, llm, folder):
    log(f"reading: {c['title']}")
    p = paper.load(c); text = p["text"]
    if len(text.split()) < 2200: raise ValueError("too short to teach from")
    text = text[:170_000]; figs = {f["key"]: f for f in p["figures"] if f["caption"]} if reusable(c) else {}
    if len(figs) < 2 and not c.get("older"): raise ValueError("fewer than two usable figures")
    after = []
    if c.get("older"):
        try: after = sources.later_work(c)
        except Exception as e: log(f"  later work unavailable: {e}")
    first = c["authors"][0].split()[-1] if c["authors"] else "Authors"
    listing = "\n".join(f'{k}: {f["label"]}. {f["caption"][:350]}' for k, f in figs.items()) or "None may be reused. Explain with flow, bars, eq and model blocks, and set lead to null."
    later = "\n".join(f"{x['title']} ({x['year']}, cited {x.get('citationCount')} times): {x['abstract'][:700]}" for x in after)
    whole = f"TITLE: {c['title']}\nAUTHORS: {', '.join(c['authors'][:8])}\nSTATUS: {c['kind']}\nABSTRACT: {c['abstract']}\n\nFULL TEXT\n{text}\n\nFIGURES\n{listing}" + (f"\n\nLATER WORK THAT CITES IT\n{later}" if later else "")
    notes = llm.ask("critic", fill("dossier"), whole, lambda d: None if d.get("evidence") and d.get("idea") else "evidence and idea are required", .3)
    kept = [e for e in notes["evidence"] if checks.in_source(str(e.get("quote", "")), text)]
    log(f"  evidence: {len(kept)} of {len(notes['evidence'])} quotations found in the paper"); notes["evidence"] = kept
    if len(kept) < 5: raise ValueError("too little verifiable evidence")
    good = []
    for q in notes.get("own_calculations") or []:
        try: q["value"] = float(f"{checks.compute(q['expr']):.4g}"); good.append(q)
        except Exception: pass
    notes["own_calculations"] = good
    sample = json.loads((ROOT / "issues/2026-12-27.json").read_text())["report"]; sample = {k: sample[k] for k in ("title", "deck", "lead", "sections", "recall")}
    for s in sample["sections"]: s["blocks"] = [b for b in s["blocks"] if b["t"] != "video"]
    sysm = fill("report", reader=CFG["reader"], models="\n".join(f'{k}: {m["title"]}. Teaches {m["teaches"]}. The reader can change only: {"; ".join(m["controls"])}.' for k, m in MODELS.items()), figures=listing, example=sample)
    years = " ".join(re.findall(r"\b(?:19|20)\d\d\b", p["refs"]))
    extra = f"{years} {c['date']} {' '.join(c['authors'])} {c['title']} {c['abstract']} {listing} {later}"
    if c.get("older"): sysm += f"""

THIS IS AN OLDER PAPER ({c['date'][:4]}). He reads it because the idea lasted, so write for that:
- "aim": what people did before it and what that cost them. Say the year.
- "new": what was new then. Then what became of it, using only the LATER WORK list below; if there is no list, say what the paper itself expected and stop there. Never supply history from memory.
- "breaks": what the authors could not do with the parts, motors or computers they had, as well as what is wrong with the idea.
- "build": the first item recreates the core result with something he could afford today.
- Never call it seminal, classic or influential. Show why it is worth his evening."""
    ok = lambda d: shape(d, figs)
    d = llm.ask("writer", sysm, f"NOTES\n{dump(notes)}\n\n{whole}\n\nWrite the report. Credit figures as \"{first} et al., Fig. n\".", ok)
    best = None
    for turn in range(4):
        d = checks.undash(d); hard, soft = faults(d, text, extra); log(f"  draft {turn + 1}: {words(d['sections'])} words, {len(hard)} hard faults, {len(soft)} soft")
        review = llm.ask("critic", fill("review", reader=CFG["reader"]), f"{whole}\n\nDRAFT\n{dump(d)}", lambda r: None if "score" in r else "score is required", .3)
        if review.get("verdict") == "reject" and turn == 0: raise ValueError("the reviewer rejected the paper")
        stuck = turn >= 2 and best is not None and not hard and float(review.get("score") or 0) <= best[3]
        rank = float(review.get("score") or 0) - 2 * min(len(hard), 4) - .2 * len(soft); log(f"  reviewer: {review.get('score')}/10")
        if best is None or rank > best[0]: best = (rank, d, hard, float(review.get("score") or 0))
        if (not hard and len(soft) < 3 and float(review["score"]) >= 8) or turn == 3 or stuck: break
        d = llm.ask("writer", sysm, f"{whole}\n\nYOUR DRAFT\n{dump(d)}\n\nREVIEWER'S FIXES\n{dump(review.get('fixes'))}\n\nFAULTS FOUND BY CODE (all must go)\n" + "\n".join((hard + soft)[:40]) + "\n\nReturn the whole corrected report as JSON. Keep what was good.", ok, .5)
    _, d, hard, score = best
    if hard: d = prune(d, text, extra); hard, _ = faults(d, text, extra); log(f"  pruned; {len(hard)} hard faults left")
    if hard or score < 6: raise ValueError(f"did not reach the standard (score {score}, faults {hard[:3]})")
    if shape(d, figs): raise ValueError("pruning broke the layout")
    d = {k: d.get(k) for k in ("title", "deck", "lead", "sections", "recall")}; used = {}
    def place(b):
        if b.get("t") != "figure": return True
        try: used.setdefault(b["src"], None); used[b["src"]] = used[b["src"]] or paper.save_figure(figs[b["src"]], folder); b["credit"] = f'{first} et al., {figs[b["src"]]["label"]}'; b["src"] = used[b["src"]]; return True
        except Exception as e: log(f"  figure {b['src']}: {e}"); return False
    if d["lead"] and not place(d["lead"]): d["lead"] = None
    for s in d["sections"]: s["blocks"] = [b for b in s["blocks"] if place(b)]
    if figs and not any(used.values()) and not c.get("older"): raise ValueError("no figure could be downloaded")
    d["source"] = {"title": c["title"], "authors": c["authors"], "labs": [x for x in p["institutes"] if 3 < len(x) < 70 and "@" not in x][:3], "url": c["url"], "kind": c["kind"] + ("" if c["from"] in ("arXiv", "the shelf") else f", {c['from']}"), "published": c["date"]}
    if reusable(c): d["source"] |= {"license": c["licence"][0], "license_url": c["licence"][1]}
    if c.get("older"): d["source"] |= {"older": True} | ({"cited": c["cited"]} if c.get("cited") else {})
    videos(d, p, notes, llm); return d, score


def video_info(v):
    try: j = json.loads(sources.get("https://www.youtube.com/oembed?format=json&url=" + urllib.parse.quote(f"https://www.youtube.com/watch?v={v}"), tries=1)); return {"title": j["title"], "channel": j["author_name"]}
    except Exception: return None


def videos(d, p, notes, llm):
    """Only videos that exist. Ids come from the paper, its project page, YouTube search if a key is set, or our own list."""
    import os
    yt = re.compile(r"(?:youtu\.be/|youtube(?:-nocookie)?\.com/(?:watch\?v=|embed/))([\w-]{11})"); ids = {}
    for u in p["links"]:
        for v in yt.findall(u): ids[v] = "from the authors"
    for u in [u for u in dict.fromkeys(p["links"]) if re.search(r"github\.io|sites\.google|\.edu/", u)][:3]:
        try:
            for v in yt.findall(sources.get(u, timeout=20, tries=1)): ids[v] = "from the authors' project page"
        except Exception: pass
    key = os.environ.get("YOUTUBE_API_KEY")
    if key:
        for q in (notes.get("video_searches") or [])[:4]:
            try:
                for it in json.loads(sources.get("https://www.googleapis.com/youtube/v3/search?" + urllib.parse.urlencode({"part": "snippet", "type": "video", "videoEmbeddable": "true", "maxResults": 5, "q": q, "key": key}), tries=1))["items"]: ids.setdefault(it["id"]["videoId"], f"search: {q}")
            except Exception as e: log(f"  video search failed: {type(e).__name__}")
    for v, topics in json.loads((ROOT / "plan/videos.json").read_text()): ids.setdefault(v, "teaches " + topics)
    known = {v: dict(i, note=n) for v, n in list(ids.items())[:45] if (i := video_info(v))}; log(f"  videos: {len(known)} of {len(ids)} exist")
    if not known: return
    try: pick = llm.ask("clerk", fill("videos"), f"REPORT: {d['title']}. {d['deck']}\nPREREQUISITES: {dump(notes.get('prerequisites'))}\n\nVIDEOS\n" + "\n".join(f"{v}: {i['title']} | {i['channel']} | {i['note']}" for v, i in known.items()), temperature=.2)
    except OutOfModels: return
    for x in (pick.get("videos") or [])[:3]:
        sec = next((s for s in d["sections"] if s["id"] == x.get("section")), None)
        if x.get("id") in known and sec and x.get("why"): sec["blocks"].append({"t": "video", "id": x["id"], "title": known[x["id"]]["title"], "channel": known[x["id"]]["channel"], "why": checks.undash(x["why"])})


def briefs(pool, llm):
    outside = [c for c in pool if c["from"] not in ("arXiv",) and c["id"].startswith("http")][:16]
    for c in outside:
        try: c["abstract"] = (c["abstract"] + " " + sources.article(c["url"]))[:3800]
        except Exception: pass
    by = {c["id"]: c for c in pool if len(c["abstract"]) > 350}; other = sum(c["from"] != "arXiv" for c in by.values()); log(f"  notes: {other} of {len(by)} items are from labs, journals or news")
    news = {k for k, c in by.items() if c["id"].startswith("http")}
    def ok(d):
        b = d.get("briefs") or []
        if len(news) >= 3 and not any(x.get("id") in news for x in b): return "at least one note must come from a lab, company or news item: " + ", ".join(sorted(news)[:12])
        if len(b) < 3: return "four briefs are needed"
        for x in b:
            c = by.get(x.get("id"))
            if not c: return f'id {x.get("id")} is not in the list'
            if not all(x.get(k) for k in ("title", "body", "look")): return "each brief needs title, body and look"
            if sum(by[y["id"]]["from"] == "arXiv" for y in b if y.get("id") in by) > max(2, 4 - other): return "at most two notes may come from arXiv; use the labs, journals and news too"
            if x.get("field") not in FIELDS: return f'field must be one of {FIELDS}'
            y = {k: x[k] for k in ("title", "body", "look")}; bad = checks.unsupported(y, c["title"] + " " + c["abstract"]) + checks.copied(y, c["abstract"]) + checks.slop(y)
            if bad: return f'in "{x["title"]}": {"; ".join(bad[:4])}'
    d = llm.ask("critic", fill("briefs", reader=CFG["reader"]), "\n\n".join(f"id: {k}\nsource: {c['from']}\n{c['title']}\n{c['abstract'][:1700]}" for k, c in by.items()), ok, .5)
    return [{"title": x["title"], "field": x["field"], "body": x["body"], "look": x["look"], "url": by[x["id"]]["url"], "from": by[x["id"]]["from"]} for x in checks.undash(d["briefs"][:4])]


# ---------- the essay ----------
def essay(today, issues, llm, folder):
    plan = [l.split(" | ") for l in (ROOT / "plan/essays-2027.txt").read_text().splitlines() if l.strip()]; craft = json.loads((ROOT / "plan/craft.json").read_text())
    day = (today - dt.date(today.year, 1, 1)).days; week = 1 if today.year < 2027 else min(53, day // 7 + 1) if today.year == 2027 else 53
    done = {i["essay"].get("topic") for i in issues if i.get("essay")}; at = 200 if today.year < 2027 else day % len(plan)
    topic, titles = next((p for p in plan[at:] + plan[:at] if p[0] not in done), plan[at]); stage = next(s for s in craft["stages"] if s["weeks"][0] <= week <= s["weeks"][1]); tech = craft["weeks"][week - 1]
    log(f"essay: {topic} (week {week}, {tech.split(':')[0]})")
    src = sources.wiki([t.strip() for t in titles.split(";")], log)
    if not src: raise ValueError("no sources for the essay")
    text = "\n\n".join(f"SOURCE {i}: {s['title']}\n{s['text']}" for i, s in enumerate(src))
    f = llm.ask("critic", fill("facts", topic=topic), text, lambda d: None if len(d.get("facts") or []) >= 8 and d.get("angles") else "at least 8 facts and the angles are needed", .4)
    facts = [x for x in f["facts"] if checks.in_source(str(x.get("quote", "")), text)]; log(f"  facts: {len(facts)} of {len(f['facts'])} verified")
    if len(facts) < 7: raise ValueError("too few verified facts")
    try: angle = f["angles"][int(f.get("best", 0))]
    except (ValueError, IndexError, TypeError): angle = f["angles"][0]
    spine = llm.ask("critic", fill("spine", topic=topic), dump({"facts": [dict(n=i, fact=x["fact"]) for i, x in enumerate(facts)], "angles": f["angles"]}), lambda d: None if d.get("claim") and 5 <= len(d.get("use") or []) <= 11 and all(isinstance(i, int) and 0 <= i < len(facts) for i in d["use"]) else "give a claim and the numbers of 6 to 10 facts to use", .7)
    facts = [facts[i] for i in spine["use"]]; angle = dump({k: spine.get(k) for k in ("claim", "open_on", "turn", "end_on")}); log(f"  claim: {spine['claim'][:140]}")
    old = [i["essay"] for i in issues if i.get("essay")]; ex = json.loads((ROOT / "issues/2026-12-27.json").read_text())["essay"]
    lo, hi = [int(x.replace(",", "")) for x in stage["length"].split(" to ")]
    sysm = fill("essay", topic=topic, angle=str(angle), stage=f"{stage['name']}. {stage['aim']}", craft=tech, craft_name=tech.split(":")[0], length=stage["length"], words=stage["words"], openings=" / ".join(o["paragraphs"][0][:110] for o in old[-6:]), example={k: ex[k] for k in ("title", "deck", "paragraphs", "craft", "words", "exercise")})
    def ok(d):
        for k in ("title", "deck", "paragraphs", "craft", "words", "exercise"):
            if not d.get(k): return f'"{k}" is missing'
        if not isinstance(d["paragraphs"], list) or len(d["paragraphs"]) < 5: return "paragraphs must be a list of at least five"
        if not all(isinstance(w, dict) and w.get("word") and w.get("sense") and w.get("line") for w in d["words"]): return "each word needs word, sense and line"
    def bad(d):
        body = {k: d[k] for k in ("title", "deck", "paragraphs")}; joined = " ".join(d["paragraphs"]); n = len(joined.split())
        h = ["Number not in the sources: " + x for x in checks.unsupported(body, text)] + checks.copied(body, text, 12)
        s = checks.slop(d) + checks.crowded(d["paragraphs"]) + [f'"{w["word"]}" does not occur in the essay' for w in d["words"] if w["word"].lower().split()[0][:5] not in joined.lower()] + [f'spot not found word for word: "{q["quote"][:60]}"' for q in d["craft"].get("spots", []) if not any(q["quote"] in p for p in d["paragraphs"])]
        for q in re.findall(r'"([^"]{12,})"', joined):
            if not checks.in_source(q, text): h.append(f'quotation not in the sources: "{q[:70]}"')
        if not lo * .8 <= n <= hi * 1.25: s.append(f"{n} words; aim for {stage['length']}")
        return h, s
    d = llm.ask("writer", sysm, "FACTS YOU MAY USE\n" + dump(facts), ok, .9); best = None
    for turn in range(4):
        d = checks.undash(d); h, s = bad(d); ed = llm.ask("critic", fill("edit", craft=tech), f"FACTS\n{dump(facts)}\n\nDRAFT\n{dump(d)}", lambda r: None if "score" in r else "score is required", .4)
        log(f"  draft {turn + 1}: editor {ed.get('score')}/10, {len(h)} hard faults, {len(s)} soft"); rank = float(ed.get("score") or 0) - 2 * min(4, len(h)) - .25 * len(s)
        stuck = turn >= 2 and best is not None and not h and float(ed.get("score") or 0) <= best[3]
        if best is None or rank > best[0]: best = (rank, d, h, float(ed.get("score") or 0))
        if (not h and len(s) < 2 and float(ed["score"]) >= 8) or turn == 3 or stuck: break
        d = llm.ask("writer", sysm, f"FACTS YOU MAY USE\n{dump(facts)}\n\nYOUR DRAFT\n{dump(d)}\n\nEDITOR\n{dump(ed.get('fixes'))}\n\nFAULTS FOUND BY CODE (all must go)\n" + "\n".join((h + s)[:30]) + "\n\nReturn the whole essay again as JSON, rewritten where needed. Rewrite whole paragraphs; don't patch phrases.", ok, .8)
    _, d, h, score = best
    if score < 7: log(f"  best essay scored only {score}; it goes out, and the log says so")
    if h:   # drop the offending sentences if enough of the essay survives
        wrong = lambda x: checks.unsupported(x, text) or checks.copied(x, text, 12) or any(not checks.in_source(q, text) for q in re.findall(r'"([^"]{12,})"', x))
        d["paragraphs"] = [q for q in (" ".join(x for x in re.split(r"(?<=[.!?])\s+(?=[A-Z\"*])", q) if not wrong(x)) for q in d["paragraphs"]) if q]; h, _ = bad(d); n = len(" ".join(d["paragraphs"]).split()); log(f"  pruned to {n} words; {len(h)} hard faults left")
        if h or n < lo * .75: raise ValueError(f"essay kept faults: {h[:3]}")
    d = {k: d[k] for k in ("title", "deck", "paragraphs", "craft", "words", "exercise")}
    d["craft"] = {"name": tech.split(":")[0], "week": week, "note": d["craft"].get("note", ""), "spots": [q for q in d["craft"].get("spots", []) if q.get("note") and any(q["quote"] in p for p in d["paragraphs"])]}
    d["topic"] = topic; d["words"] = d["words"][:5]; d["stage"] = stage["name"]; d["sources"] = [{"title": s["title"] + ", Wikipedia", "url": s["url"]} for s in src]
    for s in src:
        try:
            im = s["image"] and sources.wiki_image(s["image"])
            if im: d["figure"] = {"src": paper.save_figure({"key": "essay", "url": im["url"]}, folder), "alt": im["about"] or s["title"], "caption": f"{s['title']}.", "credit": im["credit"], "after": min(2, len(d["paragraphs"]) - 2)}; break
        except Exception as e: log(f"  essay picture: {e}")
    return d, score


def main():
    a = argparse.ArgumentParser(); a.add_argument("--date"); a.add_argument("--tomorrow", action="store_true"); a.add_argument("--force", action="store_true"); a = a.parse_args()
    today = dt.date.fromisoformat(a.date) if a.date else dt.datetime.now(ZoneInfo(CFG["timezone"])).date() + dt.timedelta(days=a.tomorrow); d = today.isoformat(); path = ROOT / f"issues/{d}.json"
    if path.exists() and not a.force: old = json.loads(path.read_text()); missing = [k for k in ("report", "essay", "briefs") if not old.get(k)]
    else: old, missing = {}, ["report", "essay", "briefs"]
    if d < CFG["start"] and not a.date: print(f"daily issues start on {CFG['start']}"); return 0
    if not missing: print(f"{d} is already complete"); return 0
    issues = [i for i in past() if i["date"] < d]; field = CFG["week"][today.weekday()]; llm = LLM(CFG, log); folder = ROOT / "media" / d; issue = {"date": d, "field": field, **{k: v for k, v in old.items() if v}}; scores = {}
    log(f"issue {d}, {field}; still to make: {', '.join(missing)}"); pool, health = [], {}
    if "report" in missing or "briefs" in missing:
        old_first = "report" in missing and proven(today); ranked = []
        if old_first:
            log("tonight: older work that has lasted")
            try: ranked = older(field, today, issues, llm)
            except Exception as e: log(f"  older work failed: {e}")
        if len(ranked) >= 2 and old_first:
            try: pool = sources.arxiv(CFG["fields"][field]["arxiv"], (today - dt.timedelta(days=21)).isoformat())
            except Exception as e: log(f"  new papers for the notes: {e}")
        else: more, pool = candidates(field, today, issues, llm); ranked += more
        if "report" in missing:
            for c in ranked[:4]:
                try: issue["report"], scores["report"] = report(c, llm, folder); issue.pop("skipped", None); break
                except OutOfModels as e: log(f"no model left: {e}"); issue["skipped"] = "The free models ran out of quota last night."; break
                except Exception as e: log(f"  passed over: {e}"); issue["skipped"] = "No paper passed the checks last night."
        if "briefs" in missing:
            try:
                news, health = sources.feeds(CFG["feeds"], (today - dt.timedelta(days=5)).isoformat()); used = {b["url"] for i in issues[-14:] for b in i.get("briefs", [])} | {issue.get("report", {}).get("source", {}).get("url")}
                random.seed(d); random.shuffle(news); issue["briefs"] = briefs([c for c in pool[:22] + [n for n in news if n["from"] != "arXiv robotics"][:28] if c["url"] not in used], llm)
            except Exception as e: log(f"briefs failed: {e}")
    if "essay" in missing:
        try: issue["essay"], scores["essay"] = essay(today, issues, llm, folder)
        except Exception as e: log(f"essay failed: {e}")
    if not (issue.get("report") or issue.get("essay")): log("nothing passed; the site keeps yesterday's issue"); code = 1
    else:
        folder.mkdir(parents=True, exist_ok=True); issue["made_by"] = ", ".join(dict.fromkeys(x.split(":", 1)[1] for x in llm.used)); path.write_text(json.dumps(issue, indent=1, ensure_ascii=False)); code = 0
    (ROOT / "log").mkdir(exist_ok=True); (ROOT / f"log/{d}.json").write_text(json.dumps({"scores": scores, "feeds": health, "models": llm.used, "log": LOG}, indent=1, ensure_ascii=False))
    print("\nFeeds:"); [print(f"  {k}: {v}") for k, v in health.items()]
    return code


if __name__ == "__main__":
    try: sys.exit(main())
    except OutOfModels as e: print(e); sys.exit(2)
