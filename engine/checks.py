"""Rules a draft must pass before it is published. These run in code, so a persuasive model cannot argue with them."""
import ast, math, operator, re, unicodedata

NUM = re.compile(r"(?<![\w.])\d[\d,]*(?:\.\d+)?(?:k\b)?")
OPS = {ast.Add: operator.add, ast.Sub: operator.sub, ast.Mult: operator.mul, ast.Div: operator.truediv, ast.Pow: operator.pow, ast.USub: operator.neg, ast.UAdd: operator.pos}
FUN = {k: getattr(math, k) for k in ("sin", "cos", "tan", "asin", "acos", "atan", "sqrt", "exp", "log", "radians", "degrees")}


COMMON = {0.5, 0.9, 9.81, 57.3, 100, 180, 360, 1000}   # constants and round teaching examples


def compute(expr):
    def ev(n):
        if isinstance(n, ast.Expression): return ev(n.body)
        if isinstance(n, ast.Constant) and isinstance(n.value, (int, float)): return n.value
        if isinstance(n, ast.BinOp) and type(n.op) in OPS:
            a, b = ev(n.left), ev(n.right)
            if isinstance(n.op, ast.Pow) and (abs(b) > 20 or abs(a) > 1e6): raise ValueError("power too large")
            return OPS[type(n.op)](a, b)
        if isinstance(n, ast.UnaryOp) and type(n.op) in OPS: return OPS[type(n.op)](ev(n.operand))
        if isinstance(n, ast.Call) and isinstance(n.func, ast.Name) and n.func.id in FUN and len(n.args) == 1: return FUN[n.func.id](ev(n.args[0]))
        if isinstance(n, ast.Name) and n.id == "pi": return math.pi
        raise ValueError("only arithmetic is allowed")
    return float(ev(ast.parse(expr.strip(), mode="eval")))


def numbers(text):
    out = set()
    for m in NUM.findall(re.sub(r"\\[,;! ]|\{,\}", "", text)):
        k = m.endswith("k"); v = float(m.rstrip("k").replace(",", "")); out.add(round(v, 6))
        if k: out.add(round(v * 1000, 6))
    return out


def close(v, pool, tol=.006): return any(abs(v - p) <= max(1e-9, tol * abs(p)) for p in pool)


def strings(node, skip=("src", "id", "t", "url", "tex", "expr", "calc", "after")):
    if isinstance(node, dict):
        for k, v in node.items():
            if k not in skip: yield from strings(v, skip)
    elif isinstance(node, list):
        for v in node: yield from strings(v, skip)
    elif isinstance(node, str): yield node
    elif isinstance(node, (int, float)) and not isinstance(node, bool): yield str(node)


def unsupported(node, source_text, extra=""):
    """Numbers in the draft that are neither in the source nor in a calculation the draft shows and code has repeated."""
    pool, bad = numbers(source_text + " " + extra), []
    def visit(b, local):
        if isinstance(b, dict):
            if b.get("t") == "model": return
            calc, seen = set(), set()
            for c in b.get("calc") or []:
                try:
                    v = compute(c["expr"])
                    if not close(float(c["value"]), {v}, .03): bad.append(f"calculation {c['expr']} gives {v:.4g}, the draft says {c['value']}"); continue
                    calc |= {v, round(v, 1), round(v, 2), round(v)} | numbers(c["expr"])
                    for x in numbers(c["expr"]):
                        if x > 12 and not close(x, pool) and not close(x, seen) and x not in COMMON: bad.append(f"calculation uses {x:g}, which is not in the source")
                    seen.add(v)
                except (ValueError, SyntaxError, KeyError, TypeError, ZeroDivisionError, OverflowError) as e: bad.append(f"calculation could not be repeated: {str(e)[:80]}")
            for k, v in b.items():
                if k not in ("calc", "id", "t", "src", "url", "after"): visit(v, local | calc)
        elif isinstance(b, list):
            for v in b: visit(v, local)
        elif isinstance(b, (str, int, float)) and not isinstance(b, bool):
            for v in sorted(numbers(str(b))):
                if (v == int(v) and v <= 12) or v in COMMON or close(v, pool, 1e-6) or close(v, local, .02): continue
                bad.append(f"{v:g} in \"{str(b)[:110]}\"")
    visit(node, set()); return list(dict.fromkeys(bad))


def shingles(t, n): w = re.findall(r"[a-z0-9]+", t.lower()); return {" ".join(w[i:i+n]) for i in range(len(w) - n + 1)}


def copied(node, source_text, n=10):
    src, out = shingles(source_text, n), []
    for s in strings(node):
        hit = shingles(re.sub(r"[\"“][^\"”]{1,110}[\"”]", " ", s), n) & src
        if hit: out.append(f"copied wording: \"{sorted(hit)[0]}\"")
    return out


SLOP = [(r"\b(delve|tapestry|testament to|pivotal|groundbreaking|game.chang\w+|revolutioni[sz]\w+|cutting.edge|seamless\w*|unlock\w* the|ever.evolving|rapidly evolving|paradigm shift|holistic|leverag\w+|showcas\w+|underscor\w+|bolster\w*|fostering|navigat\w+ the complex\w*|boasts?|intricate|vibrant|meticulous\w*|realm of|landscape of)\b", "stock phrase"),
        (r"\b(let'?s (dive|explore|take a look|unpack|break)|here'?s (the thing|what you need)|in (conclusion|summary)|in today'?s world|it('s| is) (worth noting|important to note)|at its core|the real question is|imagine a world|picture this)\b", "announces instead of saying"),
        (r"\b(is|was|are|were|it'?s|that'?s) not (just|only|merely|simply|about) [^.;]{3,80}?[,;.] ?(but|it'?s|it is|they'?re)\b", "not X but Y"), (r"\bnot (just|only|merely|simply)\b[^.]{3,90}\bbut\b", "not X but Y"),
        (r"(?:^|[.!?] )(This|That) (matters|changes everything|is the (point|key|lesson))[.!]", "empty one-line closer"),
        (r", (highlighting|underscoring|emphasi[sz]ing|reflecting|symboli[sz]ing|showcasing|paving) ", "trailing -ing comment"),
        (r"\b(experts (say|agree|believe)|studies show|many believe|some say)\b", "unnamed authority"), (r"—|\s–\s", "dash used as a connector")]


def slop(node):
    out = []
    for s in strings(node):
        for pat, why in SLOP:
            for m in re.finditer(pat, s, re.I): out.append(f"{why}: \"...{s[max(0, m.start()-25):m.end()+25]}...\"")
    return out


def undash(node):
    if isinstance(node, dict): return {k: undash(v) for k, v in node.items()}
    if isinstance(node, list): return [undash(v) for v in node]
    return re.sub(r"\s*—\s*|\s–\s", ", ", node) if isinstance(node, str) else node


def in_source(quote, text):
    n = lambda s: "".join(re.findall(r"[a-z0-9]+", unicodedata.normalize("NFKD", s).lower())); q = n(quote); return len(q) > 12 and q in n(text)


def dense(blocks):
    """Paragraphs that carry more than a reader can hold at once."""
    out = []
    for b in blocks:
        if b.get("t") not in ("p", "note"): continue
        s = b.get("text", ""); n, k = len(re.sub(r"\$[^$]*\$", "x", s).split()), len(NUM.findall(re.sub(r"\$[^$]*\$", lambda m: m[0] if re.search(r"\d\.\d|\d{2}", m[0]) else "x", s))); most = 9 if b["t"] == "note" else 5
        if n > 115: out.append(f"{n} words in one paragraph, split it or cut it (limit 115): \"{s[:60]}...\"")
        if k > most: out.append(f"{k} numbers in one paragraph, keep the {most} that matter: \"{s[:60]}...\"")
    return out


def crowded(paragraphs):
    """An essay that lists instead of telling."""
    t = " ".join(paragraphs); w = len(t.split()); k = len(NUM.findall(t)); out = []
    names = {m for m in re.findall(r"(?<![.!?\"] )(?<!^)\b[A-Z][a-zà-ÿ]{2,}\b", t)}
    if k > w / 60: out.append(f"{k} dates and figures in {w} words; keep at most {w // 60}")
    if len(names) > max(18, w // 45): out.append(f"{len(names)} different names and places; the reader can follow about {max(18, w // 45)}. Cut the minor ones")
    return out
