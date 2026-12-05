## Project Map

This is the GitHub profile repo (`kevanwee/kevanwee`). It contains three generations of portfolio plus profile assets:

- `portfolio/` — **the live site** (Next.js 16 + Tailwind + three.js), deployed to https://kevanwee.vercel.app via Vercel. This is the only site under active development.
- Root `*.html` + `styles.css` — legacy static site, still served at https://kevanwee.github.io/kevanwee/ via GitHub Pages. Do not extend it; treat as frozen/legacy.
- `ssh-portfolio/` — Go/Bubble Tea SSH portfolio (see its `DEPLOY.md`).
- `readme/` — assets for the GitHub profile README. `archive/`, `genpokemon/`, `debug_tiles/` — generators and old versions.

### Key facts
- Resume lives in **two places that must stay in sync**: `portfolio/public/resume.pdf` (served by the Resume / CV button / ResumeModal) and `docs/Kevan_Wee_Resume.pdf`. Update both together. The full CV lives at `portfolio/public/cv.pdf`; document labels and descriptions are in `careerDocuments` in `portfolio/src/data/index.ts`.
- `portfolio/vercel.json` sets `no-cache` on `/resume.pdf` and `/cv.pdf` so updated PDFs go live immediately after deploy.
- Site content (experience, projects, media, links) is centralised in `portfolio/src/data/index.ts` — edit content there, not in components.
- `portfolio/public/` is deployed verbatim. **Never let personal or unrelated files sit there**, even untracked — one `git add -A` publishes them.
- Pokémon sprite/cursor conventions are in `tasks/lessons.md` — read it before touching cursor/sprite code.
- Live map work is limited to Route 111/Mauville and their focus mode. The user rejected broader cursor, navigation and document viewer changes; preserve the original portfolio UI. World logic lives in `portfolio/src/lib/pokemon-world.ts`; run `npm run test:world` in `portfolio/`. Export map assets with `python portfolio/scripts/export_worlds.py`; item provenance is in `portfolio/public/worlds/items/sources.json`.
- The card collection outside the gallery binders lives in `portfolio/scripts/worlds/collection/`: `collection.json` (the source of truth), `sorter.py` (sorts it into 3x3 pages, writes `pages.json`), `admin.py` (local-only editor at http://127.0.0.1:8765, never deployed) and `images.json` (where each scan in `public/rustboro/museum/` came from). After changing it, run `python portfolio/scripts/worlds/export-seofon.py` to rebuild the museum (behind the ring on Seofon's House 2F).
- Deploys happen automatically on push to `main` (Vercel watches the repo).

## Workflow Orchestration

### 1. Plan Mode Default
- Enter plan mode for ANY non-trivial task (3+ steps or architectural decisions)
- If something goes sideways, STOP and re-plan immediately — don't keep pushing
- Use plan mode for verification steps, not just building
- Write detailed specs upfront to reduce ambiguity

### 2. Subagent Strategy
- Use subagents liberally to keep main context window clean
- Offload research, exploration, and parallel analysis to subagents
- For complex problems, throw more compute at it via subagents
- One task per subagent for focused execution

### 3. Self-Improvement Loop
- After ANY correction from the user: update `tasks/lessons.md` with the pattern
- Write rules for yourself that prevent the same mistake
- Ruthlessly iterate on these lessons until mistake rate drops
- Review lessons at session start for relevant project

### 4. Verification Before Done
- Never mark a task complete without proving it works
- Diff behavior between main and your changes when relevant
- Ask yourself: "Would a staff engineer approve this?"
- Run tests, check logs, demonstrate correctness

### 5. Demand Elegance (Balanced)
- For non-trivial changes: pause and ask "is there a more elegant way?"
- If a fix feels hacky: "Knowing everything I know now, implement the elegant solution"
- Skip this for simple, obvious fixes — don't over-engineer
- Challenge your own work before presenting it

### 6. Autonomous Bug Fixing
- When given a bug report: just fix it. Don't ask for hand-holding
- Point at logs, errors, failing tests — then resolve them
- Zero context switching required from the user
- Go fix failing CI tests without being told how
