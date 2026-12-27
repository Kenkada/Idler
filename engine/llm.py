"""One small client for several free, OpenAI-compatible model services. Falls through a ladder when a model is busy, retired or out of quota."""
import json, os, re, time, urllib.error, urllib.request


class OutOfModels(RuntimeError): pass


def find_json(text):
    text = re.sub(r"^\s*```(?:json)?|```\s*$", "", (text or "").strip(), flags=re.M)
    start = text.find("{")
    if start < 0: raise ValueError("no JSON object in the reply")
    body = text[start:]
    for candidate in (body, re.sub(r'\\(?!["\\/bfnrtu])', r"\\\\", body)):   # second try repairs single backslashes from TeX
        try: return json.JSONDecoder(strict=False).raw_decode(candidate)[0]
        except json.JSONDecodeError as e: err = e
    raise ValueError(f"broken JSON: {err}")


def mend_tex(o):
    """JSON turns \\t in \\tau into a tab, \\f in \\frac into a form feed and so on. Put them back."""
    if isinstance(o, dict): return {k: mend_tex(v) for k, v in o.items()}
    if isinstance(o, list): return [mend_tex(v) for v in o]
    if isinstance(o, str):
        for bad, good in (("\t", "\\t"), ("\f", "\\f"), ("\b", "\\b"), ("\r", "\\r")): o = re.sub(re.escape(bad) + r"(?=[a-zA-Z])", lambda _: good, o)
        return re.sub(r"\n(?=(u|abla|eq|eg|otin|ot|leq|geq)\b)", lambda _: "\\n", o)
    return o


class LLM:
    def __init__(self, cfg, log, call=None, sleep=time.sleep):
        self.cfg, self.log, self.dead, self.last, self.used = cfg, log, {}, {}, []
        self.call, self.sleep = call or self._http, sleep
        self.ready = {n for n, p in cfg["providers"].items() if os.environ.get(p["key"])}
        if not self.ready and call is None: raise OutOfModels("No model key is set. Add GEMINI_API_KEY under Settings, Secrets and variables, Actions.")

    def _http(self, provider, payload):
        p = self.cfg["providers"][provider]
        req = urllib.request.Request(p["base"] + "/chat/completions", json.dumps(payload).encode(), {"Content-Type": "application/json", "Authorization": "Bearer " + os.environ[p["key"]]})
        with urllib.request.urlopen(req, timeout=420) as r: return json.load(r)["choices"][0]["message"]["content"]

    def ask(self, role, system, user, check=None, temperature=.7):
        last = "no model tried"
        for name in self.cfg["models"][role]:
            provider, model = name.split(":", 1)
            if self.dead.get(name, 0) > time.time() or (self.ready and provider not in self.ready): continue
            extras = {"response_format": {"type": "json_object"}, "reasoning_effort": "low" if role == "clerk" else "high"}
            nudge = ""; tries = 0
            while tries < 4:
                tries += 1
                wait = self.cfg["providers"][provider]["gap"] - (time.time() - self.last.get(provider, 0))
                if wait > 0: self.sleep(wait)
                self.last[provider] = time.time()
                try:
                    out = mend_tex(find_json(self.call(provider, {"model": model, "temperature": temperature, "messages": [{"role": "system", "content": system}, {"role": "user", "content": user + nudge}], **extras})))
                    if check:
                        problem = check(out)
                        if problem: raise ValueError(problem)
                    self.used.append(name); self.log(f"  {role}: {model}")
                    return out
                except urllib.error.HTTPError as e:
                    body = e.read().decode(errors="replace")[:600]; last = f"{model}: HTTP {e.code} {body[:160]}"
                    if e.code == 400 and extras: extras.pop("reasoning_effort", None) or extras.clear(); continue
                    if e.code == 429 and not re.search(r"per ?day|PerDay|daily|limit: 0", body, re.I) and tries < 3: self.sleep(65); continue
                    if e.code >= 500 and tries < 3: self.sleep(25 * tries); continue
                    self.dead[name] = time.time() + (600 if e.code >= 500 else 86400); break   # busy models get another chance
                except (urllib.error.URLError, TimeoutError, ConnectionError) as e:
                    last = f"{model}: {e}"; self.sleep(10)
                except (ValueError, KeyError, TypeError) as e:
                    last = f"{model}: {e}"; nudge = f"\n\nYour previous reply was rejected: {str(e)[:900]}\nReturn one complete, valid JSON object that fixes this."
                    if tries >= 3: break
            self.log(f"  gave up on {last[:200]}")
        raise OutOfModels(last)
