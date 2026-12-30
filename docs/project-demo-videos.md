# Project story previews

Six hover/focus videos are built with [Brag](https://github.com/latent-spaces/brag) and Hyperframes. Each identifies the intended user, demonstrates a specific task, and shows the result or decision. The earlier Scrum preview (`scrum-skill-v2`, no longer used on the site) was the reference for this story structure.

| Preview | Story | Provenance and boundary |
| --- | --- | --- |
| LegalQuants Plugins · 25s | Compare a claim with its supplied source; map Fees to Charges; block a scope mismatch; explain a gated statutory hand-off | Real report-renderer and term-map/adaptation outputs from the public source on fictional inputs. Semantic assessments and equivalence judgments were supplied explicitly for the demonstration; lawyer review remains pending. The cite-check → regulatory hand-off is a **proposal**, not an automatic capability claimed to ship. Credit is review and contribution to citation-checking and contract-playbook workflows, not sole authorship. |
| BART · 22s | Scan inside Word; inspect the version flag and source excerpt; find the Accept/Reject decision | Authentic project screenshots already published in the portfolio case study, with a deterministic inspection pan. Recorded case-study walkthrough, **not a live Word session** or fresh legal-currentness check. Team project attribution is retained. |
| SAL Citation · 22s | Enter a source; cite it again; change a pinpoint; inspect Ibid/Id in the preview | A recording of the actual local app with fictional case details. Presentation-only framing collapses the masthead and scrolls the source panel independently so both panels remain visible; citation logic and controls are unchanged. Formatting is not authority verification. |
| scrum-skill v3 · 25s | A goal becomes story cards; a different agent uses the page and it fails; the fix is checked again and proof saved; the records command refuses Done without proof; the retrospective adds a rule | Screenshots, records-command output and burndown came from running scrum-skill 0.6.0 scripts on an invented tool library. The project and its records were written for the video, **not produced by a live agent run**. The command output is shortened on screen; the full text is in `portfolio/demos/scrum-skill/evidence/`. |
| word-redline · 22s | Ask for three changes; Word shows them tracked; the reply's three changes are listed; a fourth, untracked change is found | The pages are the tool’s own .docx files, drawn by Word. The counts and the untracked change are its real output, shortened: `account` prints “3 changes: 2 in 2 positions, 1 cosmetic, 0 unaccounted”. The words “2 to answer” are ours. All parties are invented. |
| tabular-review · 22s | Ask four contracts the same questions; a misquotation stops the table; the Excel table; the clause and quotation behind an answer | The table and the Evidence sheet are the tool’s own .xlsx, drawn by Excel with columns narrowed for the video. The refusal is real output, shortened. The four document cards are drawn for the video. All parties are invented. |

All six retain the current cream/sage portfolio visual language and use local assets. Videos are muted in the portfolio's hover previews. With reduced motion, the existing component displays the selected poster instead. Keyboard focus and Escape dismissal use the same existing preview behavior.

No Pokemon sprites occur inside these six products' demo screens. The portfolio's native resident sprites remain in the host and are checked for loaded sprite sheets, advancing animation frames and no preview-related regression. They are not replaced with generated approximations.

## Authoring and reproduction

Editable compositions and storyboards are under `portfolio/demos/`. Run the preparation helper there with a Brag installation to copy its bundled music/SFX and the existing local fonts into each ignored composition asset folder. The SAL source recording is retained as a small fictional-data fixture. BART reads the public case-study images already in this repository.

Each film has a `brag-plan.md`, `composition-brief.md`, `SPEC.md` and `REVIEW.md`. Hyperframes checks run before render; selected settled posters are baked into frame zero. Public MP4/JPG pairs live under `portfolio/public/previews/`, and `src/data/index.ts` attaches them to the project cards. Existing previews are preserved.

Audio: Brag's bundled Happy Beats / Business Moves vol-12 by ende.app, with CC0 Kenney UI clicks. Music: Sascha Ende, ende.app (CC BY 4.0). No voiceover. Audio is measured for presence and peaks; perceptual listening is not claimed.
