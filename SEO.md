# Search plan: how this site earns its ranking

No one can guarantee first place on Google; anyone who promises it is selling something. What ranks a
research lab is (1) pages that answer the exact search well, (2) proof that the site is the genuine
source (links from UEA, NNUH, PubMed, ORCID, journals), and (3) freshness. The site is built for all three;
the off-site steps below are the part only Pankaj can do.

## Built into the site
- **One page per target search.** "Pankaj Garg" → `/pankaj-garg.html`; "4D flow MRI" → `/4d-flow-mri.html`;
  "cardiology Norwich" → `/cardiology-research-norwich.html`; patient questions → `/patients/*`.
  Each has a unique title, description and heading using the words people type.
- **Structured data (schema.org)** on every page: ResearchOrganization + MedicalOrganization for the lab,
  Person for Pankaj (ORCID, awards, affiliations, sameAs links), BlogPosting with ScholarlyArticle
  citations for each post. This is what feeds Google's knowledge panel and AI answers.
- **Freshness:** a new blog post every day and publication counts that change daily; the sitemap's
  `lastmod` dates update automatically, and IndexNow notifies Bing, Yandex, Seznam and Naver after each deploy.
- **`llms.txt`** summarises the lab for AI assistants (ChatGPT, Claude, Perplexity), which increasingly
  answer "who is the expert in X" questions.
- **Speed:** static pages on a global CDN, MRI clips as small MP4s instead of multi-megabyte GIFs.
- **Old Weebly addresses redirect** (301) so existing rank is kept.

## Off-site steps for Pankaj (do once, in this order)
1. **Google Search Console** (search.google.com/search-console): add `norwich4dlab.com` as a Domain
   property (verify with a DNS record in Cloudflare), submit `https://www.norwich4dlab.com/sitemap.xml`.
2. **Bing Webmaster Tools**: import from Search Console (one click). Bing also powers ChatGPT search.
3. **Ask for links from the pages Google already trusts** (most important single step):
   - UEA 4D Lab page and your UEA research-portal profile → link to norwich4dlab.com
   - NNUH cardiology / research pages, the NNUH 4D flow news story
   - ORCID: add the website under "Websites & social links"
   - Google Scholar profile: set the homepage to norwich4dlab.com/pankaj-garg.html
   - X bios of @Norwich4DLab and @HeartinMagnet, LinkedIn, ResearchGate, BSCMR board page
4. **Google Business Profile** is for places patients visit; the lab is not a clinic, so do not create one
   for "cardiology Norwich". For clinical searches, NNUH's own pages will (rightly) rank first; the lab
   page aims to sit directly beneath them and to win "cardiac MRI research Norwich" outright.
5. **Wikidata:** an entry for Pankaj Garg (with ORCID) and for the Norwich 4D Lab strengthens the knowledge panel.
6. Review Search Console monthly: queries where the site is in positions 4 to 15 are the ones to improve.

## What to expect
- "Pankaj Garg cardiologist", "Norwich 4D Lab", "4D flow MRI Norwich": achievable top results within weeks
  of the steps above.
- "4D flow MRI cardiologist" (UK): competitive with university pages; daily posts and inbound links matter most.
- "Cardiology Norwich": dominated by NNUH and private clinics; the realistic goal is first page, not first place.
