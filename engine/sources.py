"""Find new work: arXiv, open-access journals through Europe PMC, and news feeds. Nothing here needs a key."""
import datetime as dt, gzip, json, re, time, urllib.error, urllib.parse, urllib.request
import xml.etree.ElementTree as ET
from bs4 import BeautifulSoup

UA = {"User-Agent": "IdlerReader/1.0 (personal reading site; https://github.com/Kenkada/Idler)"}
ATOM = "{http://www.w3.org/2005/Atom}"
squash = lambda s: re.sub(r"\s+", " ", s or "").strip()
OPEN = re.compile(r"creativecommons\.org/(licenses/(by(?:-nc)?(?:-sa|-nd)?)/([\d.]+)|publicdomain/zero/([\d.]+))", re.I)


def get(url, timeout=40, tries=3, binary=False, limit=30_000_000):
    for i in range(tries):
        try:
            with urllib.request.urlopen(urllib.request.Request(url, headers=UA), timeout=timeout) as r:
                b = r.read(limit); b = gzip.decompress(b) if b[:2] == b"\x1f\x8b" else b; return b if binary else b.decode("utf-8", "replace")
        except Exception as e:
            code = getattr(e, "code", 0)
            if i == tries - 1 or code in (400, 401, 403, 404, 410): raise
            time.sleep(6 * (i + 1) if code == 429 else 3)


def licence(page):
    m = OPEN.search(page)
    if not m: return None
    if m[4]: return "CC0 1.0", f"https://creativecommons.org/publicdomain/zero/{m[4]}/"
    return f"CC {m[2].upper()} {m[3]}", f"https://creativecommons.org/licenses/{m[2].lower()}/{m[3]}/"


def _entries(x, since="0", until="9"):
    out = []
    for e in ET.fromstring(x).iter(ATOM + "entry"):
        t = lambda k: squash(e.findtext(ATOM + k)); day = t("published")[:10]
        if not since <= day <= until: continue
        i = re.sub(r"v\d+$", "", t("id").split("/abs/")[-1])
        out.append({"id": "arxiv:" + i, "title": t("title"), "abstract": t("summary"), "authors": [squash(a.findtext(ATOM + "name")) for a in e.iter(ATOM + "author")], "date": day,
                    "url": f"https://arxiv.org/abs/{i}", "from": "arXiv", "kind": "Preprint, not yet peer reviewed", "note": squash(e.findtext("{http://arxiv.org/schemas/atom}comment"))})
    return out


def arxiv(terms, since, until="9", n=80, sort="submittedDate"):
    q = "(cat:cs.RO OR cat:eess.SY OR cat:physics.app-ph) AND (" + " OR ".join(f'abs:"{t}"' for t in terms) + ") AND (abs:robot OR abs:robotic OR abs:actuator)"
    if until != "9": q += f" AND submittedDate:[{since.replace('-', '')}0000 TO {until.replace('-', '')}2359]"
    return _entries(get("https://export.arxiv.org/api/query?" + urllib.parse.urlencode({"search_query": q, "sortBy": sort, "sortOrder": "descending", "max_results": n}), timeout=90), since, until)


def arxiv_ids(ids): return _entries(get("https://export.arxiv.org/api/query?" + urllib.parse.urlencode({"id_list": ",".join(ids), "max_results": len(ids)}), timeout=90)) if ids else []


S2 = "https://api.semanticscholar.org/graph/v1/paper/"


def citations(cands):
    """How often each arXiv paper has been cited, from Semantic Scholar. Free, no key, sometimes busy."""
    ids = [c for c in cands if c["id"].startswith("arxiv:")]
    req = urllib.request.Request(S2 + "batch?fields=citationCount", json.dumps({"ids": ["ARXIV:" + c["id"][6:] for c in ids]}).encode(), {**UA, "Content-Type": "application/json"})
    for i in range(3):
        try:
            with urllib.request.urlopen(req, timeout=40) as r: got = json.load(r)
            break
        except urllib.error.HTTPError as e:
            if e.code != 429 or i == 2: raise
            time.sleep(15)
    for c, g in zip(ids, got):
        if g: c["cited"] = g.get("citationCount") or 0


def later_work(c, n=8):
    """The best-known papers that cite this one, so a report can say what came of it."""
    if not c["id"].startswith("arxiv:"): return later_by_title(c)
    return _citing("ARXIV:" + c["id"][6:], n)


def _citing(pid, n=8):
    d = json.loads(get(S2 + f"{pid}/citations?fields=title,year,abstract,citationCount&limit=500", timeout=40))["data"]
    p = [x["citingPaper"] for x in d if x.get("citingPaper", {}).get("abstract")]
    return sorted(p, key=lambda x: -(x.get("citationCount") or 0))[:n]


def epmc(query, since, n=40, until=None, cited=False):
    q = f"{query} AND OPEN_ACCESS:Y AND HAS_FT:Y AND SRC:MED AND FIRST_PDATE:[{since} TO {until or dt.date.today()}]"
    d = json.loads(get("https://www.ebi.ac.uk/europepmc/webservices/rest/search?" + urllib.parse.urlencode({"query": q, "format": "json", "resultType": "core", "pageSize": n, **({"sort": "CITED desc"} if cited else {})})))
    out = []
    for r in d["resultList"]["result"]:
        lic = (r.get("license") or "").lower()
        if not r.get("pmcid") or not lic.startswith("cc") or not r.get("abstractText"): continue
        kind = "cc0" if "cc0" in lic else "-".join(re.findall(r"by|nc|sa|nd", lic))
        lic_url = "https://creativecommons.org/publicdomain/zero/1.0/" if kind == "cc0" else f"https://creativecommons.org/licenses/{kind}/4.0/"
        out.append({"id": "pmc:" + r["pmcid"], "title": squash(r["title"]).rstrip("."), "abstract": squash(BeautifulSoup(r["abstractText"], "lxml").get_text(" ")), "authors": [a.get("fullName", "") for a in r.get("authorList", {}).get("author", [])],
                    "date": r["firstPublicationDate"], "url": f"https://europepmc.org/article/PMC/{r['pmcid']}", "from": r.get("journalInfo", {}).get("journal", {}).get("title", "an open-access journal"),
                    "kind": "Peer reviewed", "licence": ("CC0 1.0" if kind == "cc0" else f"CC {kind.upper()} 4.0", lic_url), "note": "", "cited": r.get("citedByCount") or 0})
    return out


def feeds(cfg, since):
    items, health = [], {}
    for name, url in cfg.items():
        try:
            raw = get(url, timeout=25, tries=2, binary=True)
            if b"<html" in raw[:3000].lower():   # a normal page: follow the feed it advertises
                s = BeautifulSoup(raw, "lxml"); a = s.find("link", type=re.compile("rss|atom")) or s.find("a", href=re.compile(r"rss", re.I))
                raw = get(urllib.parse.urljoin(url, a["href"]), timeout=25, tries=2, binary=True)
            root = ET.fromstring(raw.strip()); n = 0
            for e in [x for x in root.iter() if x.tag.split("}")[-1] in ("item", "entry")][:25]:
                v = {c.tag.split("}")[-1]: c for c in e}
                link = squash(v["link"].text) or v["link"].get("href") if "link" in v else ""
                raw = next((squash(v[k].text) for k in ("pubDate", "published", "updated", "date") if k in v), "")
                try: day = (dt.datetime.fromisoformat(raw[:10]) if re.match(r"\d{4}-", raw) else dt.datetime.strptime(raw[5:16].strip(), "%d %b %Y")).date().isoformat()
                except ValueError: day = ""
                body = next((v[k].text for k in ("description", "summary", "content", "encoded") if k in v and v[k].text), "")
                if day >= since and link.startswith("http"):
                    n += 1; items.append({"id": link, "title": squash(v["title"].text), "abstract": squash(BeautifulSoup(body, "lxml").get_text(" "))[:1500], "date": day, "url": link, "from": name})
            health[name] = f"ok, {n} new"
        except Exception as e: health[name] = f"failed: {type(e).__name__} {getattr(e, 'code', '')}".strip()
    return items, health


def article(url):
    """The readable paragraphs of a news page, so a note can rest on more than a headline."""
    s = BeautifulSoup(get(url, timeout=25, tries=1, limit=3_000_000), "lxml")
    for x in s.select("script, style, nav, footer, aside, form"): x.decompose()
    ps = [squash(p.get_text(" ")) for p in (s.find("article") or s.find("main") or s).find_all("p")]
    return " ".join(p for p in ps if len(p) > 60)[:3500]


def later_by_title(c):
    """Find a paper that is not on arXiv by its title, for its citation count and what followed."""
    d = json.loads(get(S2 + "search/match?" + urllib.parse.urlencode({"query": c["title"], "fields": "title,citationCount"}), timeout=40))["data"][0]
    same = lambda s: re.sub(r"\W", "", s.lower())
    if same(d["title"])[:40] != same(c["title"])[:40]: return []
    c["cited"] = d.get("citationCount") or 0; time.sleep(2)
    return _citing(d["paperId"])


def wiki(titles, log):
    """Plain text of Wikipedia articles, with a search when a title is not exact."""
    api, out = "https://en.wikipedia.org/w/api.php?", []
    for t in titles:
        try:
            for title in (t, None):
                if title is None:
                    hits = json.loads(get(api + urllib.parse.urlencode({"action": "query", "list": "search", "srsearch": t, "srlimit": 1, "format": "json"})))["query"]["search"]
                    if not hits: break
                    title = hits[0]["title"]
                page = next(iter(json.loads(get(api + urllib.parse.urlencode({"action": "query", "prop": "extracts|pageimages", "piprop": "name", "explaintext": 1, "redirects": 1, "titles": title, "format": "json"})))["query"]["pages"].values()))
                if len(page.get("extract", "")) > 800:
                    out.append({"title": page["title"], "url": "https://en.wikipedia.org/wiki/" + urllib.parse.quote(page["title"].replace(" ", "_")), "text": page["extract"][:45000], "image": page.get("pageimage")}); break
        except Exception as e: log(f"  wikipedia {t}: {e}")
        time.sleep(1)
    return out


def wiki_image(name):
    """The article's main picture, only if Commons says it is free to reuse."""
    p = next(iter(json.loads(get("https://commons.wikimedia.org/w/api.php?" + urllib.parse.urlencode({"action": "query", "titles": "File:" + name, "prop": "imageinfo", "iiprop": "url|extmetadata", "iiurlwidth": 1200, "format": "json"})))["query"]["pages"].values()))
    info = p["imageinfo"][0]; meta = info["extmetadata"]; txt = lambda k: squash(BeautifulSoup(meta.get(k, {}).get("value", ""), "lxml").get_text(" "))
    lic = txt("LicenseShortName")
    if not re.match(r"(public domain|pd|cc0|cc by)", lic, re.I): return None
    return {"url": info["thumburl"], "credit": f"{txt('Artist')[:80] or 'Wikimedia Commons'}, {lic}", "about": txt("ImageDescription")[:300]}
