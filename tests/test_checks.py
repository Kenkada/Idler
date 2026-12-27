import copy, json, unittest
from pathlib import Path
from engine import checks, run
from engine.llm import LLM, find_json, mend_tex

ROOT = Path(__file__).parent.parent
SAMPLE = json.loads((ROOT / "issues/2026-12-27.json").read_text())["report"]


class Checks(unittest.TestCase):
    def test_invented_number_is_caught(self):
        self.assertTrue(checks.unsupported({"t": "p", "text": "It saved 47% of the energy."}, "It saved 31% of the energy."))
        self.assertFalse(checks.unsupported({"t": "p", "text": "It saved 31%."}, "It saved 31% of the energy."))
    def test_calculation_is_repeated(self):
        good = {"t": "note", "text": "That is 0.092 m.", "calc": [{"expr": "0.53*sin(radians(10))", "value": 0.092}]}
        self.assertFalse(checks.unsupported(good, "0.53")); bad = copy.deepcopy(good); bad["calc"][0]["value"] = 0.2
        self.assertTrue(checks.unsupported(bad, "0.53"))
    def test_calculator_refuses_code(self):
        for e in ("__import__('os').system('id')", "open('x')", "9**9**9"):
            with self.assertRaises(Exception): checks.compute(e)
    def test_copying_and_slop(self):
        t = "the quick brown fox jumps over the lazy dog near the old river bank today"
        self.assertTrue(checks.copied({"text": t}, "Yes, " + t)); self.assertTrue(checks.slop({"text": "It's not just a gripper, it's a revolution."})); self.assertTrue(checks.slop({"text": "We delve into it."}))
    def test_tex_survives_json(self):
        self.assertEqual(mend_tex(find_json('{"a":"$\\tau = \\frac{1}{2} \\omega$"}'))["a"], "$\\tau = \\frac{1}{2} \\omega$")
    def test_sample_has_the_right_shape(self):
        d = copy.deepcopy(SAMPLE)
        for s in d["sections"]: s["blocks"] = [b for b in s["blocks"] if b["t"] != "video"]
        figs = {b["src"] for s in d["sections"] for b in s["blocks"] if b["t"] == "figure"} | {d["lead"]["src"]}
        self.assertIsNone(run.shape(d, figs)); d["sections"].pop(2); self.assertIn("sections must be", run.shape(d, figs))
    def test_plan_covers_the_year(self):
        rows = [l.split(" | ") for l in (ROOT / "plan/essays-2027.txt").read_text().splitlines()]
        self.assertEqual(len(rows), 365); self.assertTrue(all(len(r) == 2 for r in rows)); c = json.loads((ROOT / "plan/craft.json").read_text()); self.assertEqual(len(c["weeks"]), 53)
    def test_dense_writing_is_caught(self):
        self.assertTrue(checks.dense([{"t": "p", "text": "Values were 11, 12, 13, 14, 15, 16 and 17 N."}])); self.assertTrue(checks.dense([{"t": "p", "text": "word " * 130}])); self.assertFalse(checks.dense([{"t": "p", "text": "It fell from 36 mm to 15 mm."}]))
        self.assertTrue(checks.crowded(["In 1740 and 1762 and 1764 and 1766 and 1768 things happened."]))
    def test_quote_survives_bad_pdf_spacing(self):
        self.assertTrue(checks.in_source("the efficient spring stores energy", "the e\ufb03cientspring stores ener gy"))
    def test_new_and_older_alternate(self):
        import datetime as dt
        days = [dt.date(2027, 1, 1) + dt.timedelta(d) for d in range(364)]; old = [d for d in days if run.proven(d)]
        self.assertTrue(190 < len(old) < 215); self.assertTrue(all(run.proven(d) for d in days if d.weekday() == 6))
        for w in range(6): self.assertEqual(sum(run.proven(d) for d in days if d.weekday() == w), 26)
    def test_shelf_is_well_formed(self):
        for r in json.loads((ROOT / "plan/classics.json").read_text()):
            self.assertTrue(r["why"] and set(r["fields"]) <= set(run.FIELDS)); self.assertTrue(r["id"].startswith("arxiv:") or all(r.get(k) for k in ("title", "authors", "date")))
    def test_busy_model_falls_through(self):
        import io, urllib.error
        cfg = {"models": {"writer": ["a:one", "a:two"]}, "providers": {"a": {"base": "", "key": "X", "gap": 0}}}
        def call(p, body):
            if body["model"] == "one": raise urllib.error.HTTPError("", 429, "", {}, io.BytesIO(b"quota PerDay exceeded"))
            return '```json\n{"ok": 1}\n```'
        self.assertEqual(LLM(cfg, lambda s: None, call, lambda s: None).ask("writer", "", ""), {"ok": 1})


if __name__ == "__main__": unittest.main()
