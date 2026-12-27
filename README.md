# Idler

One robotics paper explained properly and one well-made essay, every day.
Live at https://kenkada.github.io/Idler/

An idler gear passes motion between two others. *The Idler* was also Samuel Johnson's essay series, begun in 1758.

## Set up once

1. **Settings, Pages, Source:** choose "GitHub Actions".
2. **Settings, Secrets and variables, Actions, New repository secret:** `GEMINI_API_KEY`, free from https://aistudio.google.com.
3. **Actions, Daily issue, Run workflow** to make an issue now. Give a date to make one before `start` in `config.json`.

Optional secrets, each free: `OPENROUTER_API_KEY` (backup models), `GROQ_API_KEY` (backup for small jobs), `YOUTUBE_API_KEY` (YouTube Data API v3, finds videos for each paper).

Free Gemini requests may be used by Google to improve its products. Only published papers and encyclopaedia text are sent.

## How an issue is made

`.github/workflows/daily.yml` runs three times. At about 14:53 in India it writes tomorrow's issue, just after the free quota resets. At 00:17 it publishes that issue and fills in anything that failed, and 02:47 is a last attempt. An issue stays hidden until its own date.

1. `engine/sources.py` searches arXiv and Europe PMC for the day's field, and reads the news feeds in `config.json`.
   Sundays and every second day go to **older work that has lasted**: the hand-picked shelf in `plan/classics.json`, plus papers over two years old ranked by citations per year. The weekday fields swap between new and older each week. Most older papers don't allow their figures to be copied, so those reports use drawn diagrams and models.
2. On other days, only papers whose licence allows their figures to be reused go forward. A model ranks them.
3. `engine/paper.py` reads the whole paper. One model takes notes, each backed by a quotation that code finds in the text.
4. A writer drafts, a reviewer criticises, and `engine/checks.py` rejects numbers that are not in the paper, calculations that do not repeat, copied wording and stock phrases. Up to three rewrites.
5. If a paper fails, the next one is tried. If all fail, the essay goes out alone and the page says so.
6. The essay follows `plan/essays-2027.txt` (one subject a day) and `plan/craft.json` (one technique a week, six stages of difficulty), using facts found word for word in its sources.
7. `build.py` turns `issues/*.json` into the site.

`log/DATE.json` records scores, models and which feeds failed.

## Change things

| To change | Edit |
|---|---|
| Fields by weekday, search terms, feeds, model order | `config.json` |
| What the writer, reviewer and editor are told | `prompts/` |
| The shelf of older work | `plan/classics.json` |
| Essay subjects | `plan/essays-2027.txt`, line 1 is 1 January |
| Interactive models | `site/js/models.js` and `plan/models.json` |
| Look | `site/css/idler.css` |

Model names change often. If a run says it gave up on every model, put current names at the top of the lists in `config.json`.

Local preview: `python build.py && python -m http.server -d _site`

## Credits

Figures belong to the papers' authors and carry their licence beside them. Typefaces: Archivo and Libre Caslon (SIL Open Font Licence). Maths: KaTeX (MIT).
