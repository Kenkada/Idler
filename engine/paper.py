"""Read a whole paper into plain text plus figures."""
import io, logging, re, urllib.parse
from bs4 import BeautifulSoup
from PIL import Image
from .sources import get, squash

Image.MAX_IMAGE_PIXELS = 80_000_000


def load(c):
    kind, i = c["id"].split(":", 1)
    if kind == "pdf": return pdf(i)
    if kind == "pmc": return pmc(i)
    try: return arxiv(i)
    except Exception: return pdf(f"https://arxiv.org/pdf/{i}")   # older papers have no web version


def table_text(t): return "\n".join(" | ".join(squash(c.get_text(" ")) for c in r.find_all(["td", "th"])) for r in t.find_all("tr"))


def arxiv(i):
    url = f"https://arxiv.org/html/{i}"; raw = get(url, timeout=60); s = BeautifulSoup(raw, "lxml"); art = s.find("article")
    if not art: raise ValueError("no HTML version")
    base = s.find("base"); base = urllib.parse.urljoin(url, base["href"]) if base and base.get("href") else url
    links = re.findall(r"https?://[^\s\"'<>)]+", " ".join(a.get("href", "") for a in art.find_all("a")))
    inst = [squash(x.get_text(" ")) for x in art.select(".ltx_affiliation_institution")]
    if not inst:
        for x in art.select(".ltx_role_affiliation, .ltx_role_institutetext"): inst += [squash(q).strip(" ,;") for q in re.split(r"\s*\d+\s+|;", re.sub(r"^\s*Affiliation:?", "", x.get_text(" ")))]
    inst = [q for q in dict.fromkeys(inst) if len(q) > 3 and not re.search(r"@|independent", q, re.I)]
    refs = " ".join(squash(x.get_text(" ")) for x in art.select(".ltx_bibliography"))
    for m in art.find_all("math"): m.replace_with(f" ${m.get('alttext', '')}$ ")
    figs = []
    for f in art.select("figure.ltx_figure"):
        cap = squash(f.figcaption.get_text(" ")) if f.figcaption else ""
        src = [x.get("src") or x.get("data") for x in f.find_all(["img", "object"])]
        src = [q for q in src if q and re.search(r"\.(png|jpe?g|svg|webp)$", q, re.I)]
        n = re.match(r"(?:Fig(?:ure)?\.?)\s*(\d+)", cap)
        for q in src[:2]: figs.append({"key": f"F{len(figs)+1}", "label": f"Fig. {n[1]}" if n else "figure", "caption": cap[:700], "url": urllib.parse.urljoin(base if "://" in q else "https://arxiv.org/html/" + q if re.match(r"\d{4}\.", q) else url + "/", q) if not re.match(r"\d{4}\.", q) else "https://arxiv.org/html/" + q})
    for t in art.select("table"): t.replace_with("\n" + table_text(t) + "\n")
    for x in art.select(".ltx_bibliography, nav, script, style"): x.decompose()
    text = re.sub(r"[ \t]+", " ", re.sub(r"\n\s*\n+", "\n\n", art.get_text(" ")))
    return {"text": text, "figures": figs, "links": links, "institutes": inst, "refs": refs}


def pdf(url):
    """Text only. Used for older papers, whose figures are not free to reuse anyway."""
    from pypdf import PdfReader; logging.getLogger("pypdf").setLevel(logging.ERROR)
    pages = [p.extract_text() or "" for p in PdfReader(io.BytesIO(get(url, timeout=120, binary=True))).pages[:130]]
    text = "\n".join(pages); text = re.sub(r"(\w)-\n(\w)", r"\1\2", text); text = re.sub(r"[ \t]+", " ", text)
    letters = sum(ch.isalpha() or ch.isspace() for ch in text) / max(1, len(text))
    if len(text.split()) < 1500 or letters < .7: raise ValueError("the PDF has no usable text")
    cut = max(text.rfind("\nReferences"), text.rfind("\nREFERENCES"), text.rfind("\nBibliography")); cut = cut if cut > len(text) * .5 else len(text)
    return {"text": text[:cut], "figures": [], "links": [], "institutes": [], "refs": text[cut:]}


def pmc(i):
    s = BeautifulSoup(get(f"https://www.ebi.ac.uk/europepmc/webservices/rest/{i}/fullTextXML", timeout=60), "lxml-xml"); body = s.find("body")
    if not body: raise ValueError("no full text")
    figs = []
    for f in s.find_all("fig"):
        g = f.find("graphic"); href = g and (g.get("xlink:href") or g.get("href"))
        if href: figs.append({"key": f"F{len(figs)+1}", "label": squash(f.label.get_text()) if f.label else "figure", "caption": squash(f.caption.get_text(" "))[:700] if f.caption else "", "url": f"https://europepmc.org/articles/{i}/bin/{href}" + ("" if re.search(r"\.\w{3,4}$", href) else ".jpg")})
    for t in body.find_all("table"): t.replace_with("\n" + table_text(t) + "\n")
    links = re.findall(r"https?://[^\s\"'<>)]+", " ".join(x.get("xlink:href", "") for x in s.find_all("ext-link")))
    return {"text": squash(s.abstract.get_text(" ") if s.abstract else "") + "\n\n" + re.sub(r"[ \t]+", " ", body.get_text(" ")), "figures": figs, "links": links, "institutes": [squash(a.get_text(" ")) for a in s.find_all("institution")][:4], "refs": squash(s.find("ref-list").get_text(" ")) if s.find("ref-list") else ""}


def save_figure(fig, folder):
    """Download one figure. SVG keeps its shape with scripts removed; pictures become WebP."""
    raw = get(fig["url"], timeout=60, binary=True); folder.mkdir(parents=True, exist_ok=True)
    if raw.lstrip()[:200].lower().find(b"<svg") >= 0 or fig["url"].lower().endswith(".svg"):
        if len(raw) > 2_500_000: raise ValueError("figure too heavy")
        t = raw.decode("utf-8", "replace"); t = re.sub(r"<(script|foreignObject)\b.*?</\1>", "", t, flags=re.S | re.I); t = re.sub(r"\son\w+\s*=\s*(\"[^\"]*\"|'[^']*')", "", t)
        p = folder / f"{fig['key'].lower()}.svg"; p.write_text(t); return p.name
    im = Image.open(io.BytesIO(raw)); im.load()
    if im.width < 330: raise ValueError("figure too small to read")
    if im.mode in ("RGBA", "LA", "P"): im = im.convert("RGBA"); bg = Image.new("RGB", im.size, "white"); bg.paste(im, mask=im.split()[-1]); im = bg
    im = im.convert("RGB"); im.thumbnail((1700, 2200)); p = folder / f"{fig['key'].lower()}.webp"; im.save(p, quality=82); return p.name
