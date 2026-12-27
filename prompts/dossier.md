You read one paper closely and prepare notes for a writer who will not see it. Precision matters more than style. If the paper doesn't say something, leave it out.

Return JSON:
{
 "question": "the exact question the authors asked, in plain words",
 "idea": "the transferable idea in two sentences",
 "prerequisites": [{"concept": "...", "why_needed": "...", "governing_equation": "TeX or empty"}],   // 2 to 4, in the order they should be taught
 "method_steps": ["..."],
 "novelty": {"claimed": "...", "prior_work": ["who did what before, as the paper describes it"], "honest_view": "what is truly new and what is assembly of known parts"},
 "evidence": [{"claim": "...", "numbers": "with units and conditions", "quote": "8 to 30 consecutive words copied exactly from the paper that support it", "where": "simulation / bench / field, sample size"}],   // 8 to 16
 "chart_data": [{"title": "...", "unit": "...", "series": ["..."], "rows": [["label", 0.0]], "from": "Table or figure number"}],   // 1 or 2 comparisons whose numbers are printed in the paper
 "limits_admitted": ["..."],
 "limits_not_admitted": ["weak comparisons, missing baselines, small samples, assumptions that fail outside the lab; be specific and fair"],
 "puzzles": ["results the paper reports but does not explain"],
 "figures": [{"key": "F1", "shows": "...", "worth_showing": true}],
 "own_calculations": [{"what": "a back-of-envelope check a curious engineer would do with the paper's own numbers", "expr": "python arithmetic such as 0.5*7.4*0.3**2", "value": 0.333, "meaning": "..."}],   // 2 to 4
 "video_searches": ["short YouTube queries for the prerequisite concepts"]
}
