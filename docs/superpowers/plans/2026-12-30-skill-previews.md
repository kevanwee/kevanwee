# Skill previews: design and plan

**Goal:** Bring the project cards up to date and show `word-redline` and `tabular-review` working.

**Design (approved 30 Dec 2026)**
- Add `tabular-review` to the site and README. Correct Somnoire to 18 workflows and 18 component plugins.
- Refresh `pmd-agents`: its 29 Dec tour as the preview, its website link, ten dungeons and 57 Friend Areas.
- Brag previews for `word-redline` and `tabular-review`: plain product demo, silent, short factual captions, no hype lines, legible at 480px wide.
- Approach: real tool output, with the files drawn by Word and Excel. Rebuilding Word and Excel in HTML was rejected because it would not show the product. Screen recording was rejected because it is hard to repeat.

**Constraints:** 1920x1080 at 30fps, 15 to 25s, published at 960x540 without audio and under 1 MB. Invented parties only. Every number on screen comes from `evidence/`. Existing preview files stay.

**Review focus**
- A quotation or count on screen that the tool did not print.
- README card text that no longer fits its three lines (the build raises an error).
- A new README resident already used on another card.
- A poster that cannot be read at card size.
- The scheduled README regrow failing on the new card.

## Tasks
- [x] 1. Evidence: `portfolio/demos/<skill>/evidence/make.py` writes the contracts, runs the tool and saves its output. Check: rerunning gives the same text apart from the times.
- [x] 2. Compositions: `portfolio/demos/<skill>/` in the layout of `scrum-skill`. Check: `hyperframes check` reports no errors, then look at frames from every scene.
- [x] 3. Render, scale and publish to `portfolio/public/previews/`, with `pmd-agents-v3`. Check: size, duration, no audio stream.
- [x] 4. Data: `portfolio/src/data/index.ts`, `project-list.ts`, `readme_art/projects.json`, `cast.py`, README and its cards. Check: type check, terminal and overworld tests, build, regrow dry run.
- [x] 5. Browser: preview test covering the three new videos; screenshots on desktop and phone.
