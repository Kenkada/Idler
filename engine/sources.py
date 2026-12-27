"""Find new work: arXiv, open-access journals through Europe PMC, and news feeds. Nothing here needs a key."""
import datetime as dt, json, re, time, urllib.parse, urllib.request
import xml.etree.ElementTree as ET
from bs4 import BeautifulSoup

UA = {"User-Agent": "IdlerReader/1.0 (personal reading site; https://github.com/Kenkada/idler)"}
ATOM = "{http://www.w3.org/2005/Atom}"
squash = lambda s: re.sub(r"\s+", " ", s or "").strip()
OPEN = re.compile(r"creativecommons\.org/(licenses/(by(?:-nc)?(?:-sa|-nd)?)/([\d.]+)|publicdomain/zero/([\d.]+))", re.I)


def get(url, timeout=40, tries=3, binary=False, limit=30_000_000):
    for i in range(tries):
        try:
            with urllib.request.urlopen(urllib.request.Request(url, headers=UA), timeout=timeout) as r:
                b = r.read(limit); return b if binary else b.decode("utf-8", "replace")
        except Exception as e:
            code = getattr(e, "code", 0)
            if i == tries - 1 or code in (400, 401, 403, 404, 410): raise
            time.sleep(6 * (i + 1) if code == 429 else 3)


def licence(page):
    m = OPEN.search(page)
    if not m: return None
    if m[4]: return "CC0 1.0", f"https://creativecommons.org/publicdomain/zero/{m[4]}/"
    return f"CC {m[2].upper()} {m[3]}", f"https://creativecommons.org/licenses/{m[2].lower()}/{m[3]}/"


def arxiv(terms, since, n=80):
    q = "(cat:cs.RO OR cat:eess.SY OR cat:physics.app-ph) AND (" + " OR ".join(f'abs:"{t}"' for t in terms) + ") AND (abs:robot OR abs:robotic OR abs:actuator)"
    x = get("https://export.arxiv.org/api/query?" + urllib.parse.urlencode({"search_query": q, "sortBy": "submittedDate", "sortOrder": "descending", "max_results": n}), timeout=90)
    out = []
    for e in ET.fromstring(x).iter(ATOM + "entry"):
        t = lambda k: squash(e.findtext(ATOM + k)); day = t("published")[:10]
        if day < since: continue
        i = re.sub(r"v\d+$", "", t("id").split("/abs/")[-1])
        out.append({"id": "arxiv:" + i, "title": t("title"), "abstract": t("summary"), "authors": [squash(a.findtext(ATOM + "name")) for a in e.iter(ATOM + "author")], "date": day,
                    "url": f"https://arxiv.org/abs/{i}", "from": "arXiv", "kind": "Preprint, not yet peer reviewed", "note": squash(e.findtext("{http://arxiv.org/schemas/atom}comment"))})
    return out


def epmc(query, since, n=40):
    q = f"{query} AND OPEN_ACCESS:Y AND HAS_FT:Y AND SRC:MED AND FIRST_PDATE:[{since} TO {dt.date.today()}]"
    d = json.loads(get("https://www.ebi.ac.uk/europepmc/webservices/rest/search?" + urllib.parse.urlencode({"query": q, "format": "json", "resultType": "core", "pageSize": n})))
    out = []
    for r in d["resultList"]["result"]:
        lic = (r.get("license") or "").lower()
        if not r.get("pmcid") or not lic.startswith("cc") or not r.get("abstractText"): continue
        kind = "cc0" if "cc0" in lic else "-".join(re.findall(r"by|nc|sa|nd", lic))
        lic_url = "https://creativecommons.org/publicdomain/zero/1.0/" if kind == "cc0" else f"https://creativecommons.org/licenses/{kind}/4.0/"
        out.append({"id": "pmc:" + r["pmcid"], "title": squash(r["title"]).rstrip("."), "abstract": squash(BeautifulSoup(r["abstractText"], "lxml").get_text(" ")), "authors": [a.get("fullName", "") for a in r.get("authorList", {}).get("author", [])],
                    "date": r["firstPublicationDate"], "url": f"https://europepmc.org/article/PMC/{r['pmcid']}", "from": r.get("journalInfo", {}).get("journal", {}).get("title", "an open-access journal"),
                    "kind": "Peer reviewed", "licence": ("CC0 1.0" if kind == "cc0" else f"CC {kind.upper()} 4.0", lic_url), "note": ""})
    return out


def feeds(cfg, since):
    items, health = [], {}
    for name, url in cfg.items():
        try:
            root = ET.fromstring(get(url, timeout=25, tries=2, binary=True)); n = 0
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
