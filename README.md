# Norwich 4D Lab website

A fast static website that keeps itself up to date. Every morning it reads Pankaj Garg's
[My NCBI bibliography](https://www.ncbi.nlm.nih.gov/myncbi/1NQJa8wIuyFQa/bibliography/public/),
pulls citations (OpenAlex) and attention (Altmetric), publishes the next blog post, rebuilds and deploys.

## Folders
| Path | What it holds |
|---|---|
| `content/pages/` | Page text. Each file starts with a JSON comment (title, description, path). Edit freely. |
| `content/blog/queue/` | Posts waiting to be published, one a day, lowest number first. |
| `content/blog/posts/` | Published posts (`YYYY-MM-DD-slug.html`). |
| `data/site.yaml` | Team, awards, funding, videos, press, social accounts. **Edit this for people and awards.** |
| `data/publications.json` | Written daily by the pipeline. Do not edit by hand. |
| `data/metrics_history.csv` | One row a day of running totals: the record of growth over time. |
| `static/` | CSS, JS, photos, MRI clips (`static/media`). |
| `pipeline/` | The scripts below. |
| `site/` | The built website (not committed; rebuilt each run). |

## Scripts
```
python pipeline/fetch_scholar.py        # Google Scholar citations (total, by year, top 100 papers)
python pipeline/fetch_publications.py   # My NCBI + PubMed + OpenAlex (+ Altmetric if ALTMETRIC_API_KEY set)
python pipeline/publish_next_post.py    # move the next queued post to posts/ with today's date
python pipeline/check_content.py        # guard: real PMIDs, valid clips, house style
python pipeline/build.py                # write site/
python pipeline/import_media.py         # talk GIFs -> small looping MP4s; photos -> web size
python pipeline/draft_blog_posts.py     # Claude drafts posts from uncovered papers (needs ANTHROPIC_API_KEY)
python -m http.server 8765 --directory site   # preview at http://localhost:8765
python pipeline/screenshot.py           # desktop + mobile screenshots into _shots/
```

Shortcodes usable in any page: `[[pmid:123]]` citation chip, `[[clip:name]]` MRI animation,
`[[stat:citations]]` live number, `[[papers:4D flow:6]]`, `[[team]]`, `[[awards]]`, `[[videos]]`, `[[press]]`, `[[blog:3]]`.

## Leaving Weebly (what Weebly allows)
- **The domain can leave.** If `norwich4dlab.com` was bought through Weebly/Square, it can be transferred
  to another registrar once it is more than 60 days since registration or the last contact change. In the
  Weebly/Square dashboard: Domains → the domain → set **Registrar Lock** to *Disable*, then copy the
  **authorisation (EPP) code**. Start the transfer at the new registrar (recommended: Cloudflare Registrar,
  sold at cost, about £8 a year) and approve the confirmation email. Changing the registrant's contact
  details first triggers a fresh 60-day lock, so do not edit them before transferring. If the menu does not
  offer the lock, Square support can unlock it. Users report this step sometimes needs a phone call.
- **Simpler alternative:** keep the domain at Weebly for now and only point its DNS at the new host
  (Weebly lets you change nameservers). Transfer later.
- **The site itself cannot be moved as a working site.** Weebly offers a one-way ZIP archive (Settings →
  General/Archive) that excludes blog posts and store items. Nothing from Weebly is needed here: all text,
  images and team details were rebuilt from the live site, the CV and the talk files.
- **Cancel the Weebly plan only after** the new site is live on the domain and the transfer has finished,
  otherwise the domain can lapse. Old addresses (`/mres-programme.html`, `/news.html`) redirect permanently
  to the new pages (`site/_redirects`), so existing search rankings carry over.

## Going live (one-off, about 30 minutes)
1. Create a private GitHub repository `norwich4dlab` and push this folder.
2. Create a free Cloudflare account → Workers & Pages → Create → Pages → *Direct upload* project named
   `norwich4dlab` (the workflow deploys into it).
3. In the GitHub repository → Settings → Secrets → Actions, add:
   - `CLOUDFLARE_API_TOKEN` (Cloudflare → My Profile → API Tokens → "Edit Cloudflare Workers" template)
   - `CLOUDFLARE_ACCOUNT_ID` (Cloudflare dashboard sidebar)
   - `OPENALEX_MAILTO` (an email address, for OpenAlex's faster "polite" queue)
   - `ALTMETRIC_API_KEY` (optional; Altmetric has required a key for every API call since 10 Nov 2025.
     Apply at altmetric.com/solutions/altmetric-api. Without it the badges still work; only the daily
     total of attention is not recorded.)
   - `ANTHROPIC_API_KEY` (optional; lets the pipeline draft new blog posts for review when the queue runs low)
4. Run the workflow once (Actions → Daily update → Run workflow).
5. In Cloudflare Pages → Custom domains, add `www.norwich4dlab.com` and `norwich4dlab.com`, then either
   transfer the domain to Cloudflare or set the nameservers at Weebly to the two Cloudflare gives you.
6. Do the search-engine steps in `SEO.md`.

## Still to confirm (Pankaj)
- Year and category of the **second NNUH Staff Award** (shown as 2025 in `data/site.yaml`).
- **BBC links** (Look East or BBC News) to embed on the Media page: paste them under `media.broadcast`.
- **Photographs** you want used (the home page uses you at the Siemens scanner; the portrait headshot
  is low resolution). Drop new photos into `D:\My Drive\PG MAIN\Norwich\UEA\4dlab website\` and re-run
  `import_media.py`, or tell Claude which to use.
- Any **other X accounts** (only @Norwich4DLab and @HeartinMagnet are linked).
- Whether Chris Sawh and Alisdair Ryding should stay as collaborators; Mike Shemko, Bahman Kasmai,
  Hilmar Spohr, Hosam Assadi and Zia Mehmood were on the old site and are now listed only as alumni or not at all.
- The UK HFpEF Registry involvement mentioned on the heart-failure patient page.
- Tom Newman's and Sam Jenkins's award entries come from the CV; check the wording.
- **Gareth Matthews's CV** (a Gmail draft asking for it is waiting in pankajvic@gmail.com Drafts): his page
  states only what is confirmed (Associate Professor in Electrophysiology, former NIHR Clinical Lecturer, BSCMR
  Young Investigator Award 2023, research focus).
- Captions on the two new photos: the London Valves photo names Alex Gall; the evening photo is captioned only
  "Members of the 4D Lab" (tell me the event and names if you want them shown).

## Altmetric, collaborators and funders
- **Altmetric** figures on the Impact and Publications pages are read live, in the visitor's browser, from
  the official Altmetric badges (the same data each badge displays). On 28 Nov 2026: total score 7,699 across
  192 papers. A daily history needs an Altmetric API key (see Going live, step 3).
- **Collaborators** (globe, network, institutions) and **funders** (papers acknowledging each funder) are
  computed by `pipeline/collab.py` from PubMed affiliations and grant lists on every build.

## Citations
Citations shown on the site are Google Scholar's (profile sLtSJawAAAAJ), read once a day. Scholar's robots
rules allow the profile page but not paging, so per-paper counts come from Scholar for the 100 papers on the
profile page and from OpenAlex for the rest. If Google blocks a run, the previous figures are kept.
The site does not show an h-index or funding amounts (investigator's decision, 28 Nov 2026).

## Press and photos
- data/press.yaml holds every news story (linked, with a headline snapshot from pipeline/capture_press.py),
  the BBC and UEA films, and broadcast or print coverage recorded by the UEA press office (listed, not linked).
  Add a story there, then run capture_press.py and build.py.
- pipeline/photo_bokeh.py gives the team photo a portrait-lens look: nobody is removed or altered; only
  the background is blurred (bokeh) and the light warmed (investigator's choice, 28 Nov 2026). It needs rembg: python -m venv .venv-photo, then .venv-photo/Scripts/pip install "rembg[cpu]" opencv-python-headless.
