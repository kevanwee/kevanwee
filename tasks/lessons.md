# Lessons Learned

## Never pair git stash and pop blindly (2026-11-30)

- `git stash` with nothing to stash saves nothing, and the `git stash pop` that follows then applies an older, unrelated stash (here the owner's October refactor snapshot, which conflicted). To compare against the committed state, use a separate worktree or `git show HEAD:path`, never stash/pop. If a stash is applied by mistake, stop and ask before restoring files.

## Character identity (2026-11-30)

- Confirm a character's identity against the owner's own reference before building on a sprite. In the BW2 decompile (fuddlesworth/pokebw2, res/field/actors), IDs 1-6 are Black/White's Hilbert and Hilda; Rosa is 241-248 (247 walk cycle, 241 bicycle, 245/246/248 poses) and Nate 233-239. A pink-visor girl in IDs 1-6 is Hilda, not Rosa.

## Overlays and the Pokemon cursor (2026-11-29)

- On fine pointers the native cursor is hidden everywhere (`html.pokemon-cursor * { cursor: none }`) and the Pokemon cursor draws at z-index 80. Any full-screen overlay above 80 makes the page look cursorless and unclickable. Keep overlays below 80 (the Adventure Record uses 75); only effects meant to cover the cursor (Mega/fusion, 85) go above.
- Mobile CSS forces every `.portfolio-panel-footer button` to a 44px icon square. A text button there needs an explicit exemption, or it overflows at 360px.
- A hover handler that sets component state must not re-render a large grid: memoise the grid so hover only updates its caption (the contributions panel did 9s of scripting per 300 hover moves).

## Classic left panel, scaled to height; Yveltal removed (2026-10-13)

- Desktop keeps the classic left panel from late September: stacked name, 11px section links 16px apart, 36px social icons directly under the links (not pinned to the window bottom). Keep the green Resume action.
- Never switch layouts on short windows or browser zoom, and no inner scroll bar: the pinned panel scales to the window height (50–100%) and stays pinned. This supersedes the 12 Oct "compact typography / scrollable pinned frame" approach below.
- Yveltal and his egg are removed from the site: the awakening was too clunky.
- Dialogs keep their own type scale; section CSS rules exclude `[role="dialog"]` descendants.

## Laptop pinning, Yveltal and section landing correction (2026-10-12)

- Keep the left panel frozen on laptop/desktop views at 100% zoom. The owner rejected fit-based unpinning: it feels broken. Use slightly smaller type/spacing and a scrollable pinned frame only when contents genuinely exceed the available height.
- Never shrink Yveltal's whole awakening sheet into the egg-sized roost. Keep the authentic animation scale and reserve its required space during awakening.
- Section links must land on the visible heading, not the divider, resident ledge or padding above it. Apply this consistently to every section.

## Responsive panel correction (2026-10-12)

- The owner declined the further project-first / rearranged-page proposals. Preserve the approved composition and improve adaptation within it.
- Short viewports must never strand the lower left-panel controls. The initial fit-based unpinning approach was superseded by the laptop-pinning correction above.
- Do not use CSS zoom to squeeze the panel: it shrinks text and touch targets. Recompose the name/navigation and spacing for short desktop layouts instead.
- The owner explicitly requested Firebase deployment of the already merged Voracity refinements; a GitHub merge alone does not publish Voracity.

## Approved design corrections (2026-10-12)

- Resume/CV keeps its green prominence but must be the same height as SSH.
- Yveltal's egg must not block text. This supersedes the earlier SSH-top placement: use a dedicated roost beside the actions and fit the complete docked awakening there.
- Preserve the approved identity and Pokémon. Further drastic compositions stay proposals for owner review.

## Portfolio overworld corrections (2026-09-21)
- Shared ledge residents must be able to pass each other. Mutual collision waits can deadlock walkers and bonded followers. Keep landing checks for hops, but do not block ordinary walking past another resident.
- Bonded pairs must start with separate 44px tap targets; spawning both at one position makes one permanently inaccessible in reduced motion. Refresh event-only parent metadata when a sprite sheet finishes decoding.
- Giratina's supplied form is grounded. Mega Zeraora needs a 35% faster travel speed to match its footstep animation; apply the multiplier to every newly chosen walking speed.
- Prevent sprite-sheet transition flicker by keeping the previous complete pose until the next image has decoded. Late image completions must not replace a newer pose. Warm nearby Idle/Walk/Sleep/Hop sheets ahead of behavior changes.
- Eevee joins Vaporeon, Jolteon, Flareon, Umbreon and Sylveon in a dedicated Transform Forest base. Use the archived stone colour frames, record source/quality/timing limits, and define an explicit clearing boundary and obstacle around the stone. Test each movement segment, including waypoint corners.
- Yveltal's dormant egg belongs on top of the SSH button (formerly the 3D button, replaced 7 Oct 2026), centered on its top edge. Keep the egg's hit area above the button so awakening and opening the terminal remain separate actions.
- Rowlet's supplied sheets are walking poses, not flight. Keep Rowlet grounded on a separate surface. Do not stack flyers above a battle pair or occupied ground ledge when assigning habitats.
- Keep the Route 111 label close to its map (original small gap). Reserve the label's measured text footprint when choosing Silvally's walking range instead of lifting the label to create space.
- Fidough/Goomy should share the first project-card row and hop only to adjacent cards with matching top edges. Recompute adjacency on responsive reflow; never leap vertically through stacked mobile cards.
- Responsive hop cancellation must run before offscreen simulation culling. A resize can both stack the cards and move a jumping resident offscreen in the same frame.
- Yveltal awakens from Special2 via Special0, then flies in page-anchored whitespace near the awakening location. Never pin active flight to the viewport or let him cover text/components. Check the full sprite footprint and every path segment, not just destination points. Recheck obstacles after scrolling or responsive reflow.
- Inspect animation contact sheets before assigning behavior: PMD Hover can be a spin/action, not sustained flight. Use visually verified directional wingbeats and keep altitude independent of animation frame resets.
- Match apparent body sizes to species; a small Rowlet must not have the same target height as Corviknight. Compare ground and airborne silhouettes together.
- Latest placement correction: Silvally belongs on a real surface like the other residents, specifically the Route 111 map's top edge. He should wander, turn and rest there, not roam through blank left-panel space or remain pinned to a viewport corner. All non-battling residents need accessible click/touch/keyboard reactions like Teddiursa.
- Include Skills, other project cards and Media appearances as habitats. Randomize destinations, rests, glances and battle bouts; a random starting offset does not make a fixed repeating cycle feel alive.
- Occasional naps are part of the requested behavior. Use authentic Sleep sheets, varied timing and wake-on-click; flyers must land before sleeping.

## Playground scope

Map refinements: keep previews free of persistent white text bars; do not add resident-count slogans or pause controls. Use authentic Gen III reaction sprites, place berries on reachable tiles offset from every Pokémon, and clamp zoom to cover the map viewport. Terrain overrides must not turn cliff faces, walls or roofs into paths; verify sprite occlusion against elevation and structure depth.

Preserve the complete existing map rosters (32 Route 111, 12 Mauville) when changing renderers; optimize culling and scheduling rather than removing residents. Keep the original portfolio mouse behavior; restrict new pointer handling to focused maps. Newly introduced Pokémon item art must use authentic game assets with recorded provenance, not approximations or generated art.

## Lesson 1: Normalize sprite scales by target rendered height, not arbitrary values

**Rule:** When assigning a `scale` to pokemon sprites for the cursor, always compute it so that all pokemon produce a consistent rendered walk-frame height (≈ 96–101px, matching Diancie as the reference).

**Formula:** `scale = TARGET_HEIGHT / sprite.walk.frameHeight`

**Why:** Sprites from the PMD sprite project have wildly different base pixel dimensions (e.g. Ceruledge walk fH=56px vs Latios walk fH=80px). Picking an arbitrary scale like `2.2` for small sprites and `1.5` for large ones without checking the rendered output produces cursors that are visually 20–30% larger than the reference pokemon.

**How to apply:** Whenever adding a new pokemon cursor config, verify: `frameHeight × scale ≈ 100px` for the walk animation before committing.
# Scope correction: live maps only
- The user rejected the mouse, navigation, page layout and document viewer changes. Restore the pre-audit portfolio, including its original mouse behavior. Keep the previously requested Resume/CV feature. Restrict this task's UI changes to Route 111, Mauville and their focused playground.

## Lesson 2: Page-anchored sprites must model ink and neutralise sticky obstacles

**Rule:** For a roamer that holds a document position, (a) build its no-fly map from *inked* geometry, and (b) make that map scroll-invariant before trusting it.

**Why:** Yveltal's first version looked correct to its own tests yet failed both of the user's checks.
- Its obstacles were per-text-node line rectangles plus a short selector list, so every element box's internal whitespace counted as free air. He threaded between the lines of the `h1` and between the Resume/CV and 3D buttons — on a phone he sat inside that button row in 45 of 50 samples. A probe written from the same selector list agrees with the bug; it proves nothing.
- The perch lives in `aside.lg:sticky`. A sticky element's document-space rect moves on every scroll, so its obstacle boxes swept through the habitat and shepherded him down the page (docTop drifted 501→584 over one scroll). A viewport-anchored obstacle inside a document-anchored simulation reads to the user as "he follows my screen".

**How to apply:**
- Obstacle per element = the union of its direct text line rects (not per line — inter-line gaps are not blank space), or its border box when it is replaced/interactive or paints a background, border or shadow.
- For anything under a `sticky`/`fixed` ancestor, extend the box vertically over that ancestor's containing block. The map then stops depending on `scrollY`, which both kills the drag and lets you rebuild only on layout change (~1.1ms for 606 elements) instead of on a timer.
- Verify with a probe that does *not* share the implementation's model — sample `elementsFromPoint` across the sprite body and classify each hit as painted / replaced / inside a glyph rect.
- A whole-document habitat makes any full-bounds grid search (`settleFlight`) quadratic. Search outward in rings from the current position and prefilter obstacles to a window around the sprite.

**Also:** the committed `test:yveltal:browser` was already red before this task, and its Silvally block used `scrollIntoViewIfNeeded`, which can leave the map's top edge above the viewport — Silvally is hidden by design at that point, so the assertion then measured a stale transform. Pin the scroll explicitly. Run the suite before assuming a failure is yours.

## Cursor forms (2026-10-06)
- The owner explicitly asked to port Voracity's cursor forms (Soul Unison, Mega Evolution, cursor line-up) to the portfolio, so the earlier "keep the original cursor" scope does not block them. See `tasks/pokemon-forms.md`; keep it in step with Voracity.
- Client components here are server-rendered first: never read `window` or `localStorage` during render or in state initialisers; start from defaults and load saved choices after mount.


## Scroll audit (6 October 2026)
- The owner explicitly requested scroll/lag fixes on both sites. Preserve the visual design and all residents; reduce measured offscreen/style/layout work. See tasks/scroll-performance.md. Native smooth navigation must honour reduced motion.

## Regrow commits count on the graph (2026-10-06)
- The owner chose to author the README regrow commits as themselves (the account's noreply address) so the
  contribution graph shows the pipeline is alive, accepting about 12 commits a day and the inflated Explorer
  Rank. Don't switch them back to github-actions[bot] without asking. The push stays GITHUB_TOKEN's, so the
  message log still leaves them out.

## Castform's company (2026-10-07)
- A shiny Castform keeps Castform company on the portfolio, the README and Voracity, always in the same weather
  form (PMD SpriteCollab shiny sheets). Form changes already worked: rain/showers/thunder → Rainy, "Fair & Warm"/
  "Sunny" by day → Sunny, the usual "Partly Cloudy"/"Fair"/night → Normal. Change all three surfaces together.

## Attribution (2026-10-07)
- Weather data carries its licence notice beside it: NEA (data.gov.sg) needs the Singapore Open Data Licence notice and
  link; Open-Meteo needs "Weather data by Open-Meteo.com" (CC BY 4.0). SpriteCollab credit names its contributors,
  links CC BY-NC 4.0 and notes modifications. Credits state a non-commercial fan project, unaffiliated with Nintendo /
  The Pokémon Company. Keep the portfolio, the README and Voracity consistent (`WeatherCredit.tsx` in both apps).

## Terminal, Ask and media strip (2026-10-07)
- The terminal is a window over the page (7 Oct 2026): the ">_ SSH" button replaces 3D; the window drags by its title
  bar, maximises, minimises back into the button (keeping the session) and closes (fresh session next time), like
  the reference site. /terminal stays as a full-page version for direct links. The welcome is the owner's KEVAN
  banner (verbatim) and Squirtle from Pokémon Blue's title screen as block text art (owner: "the diancie looks bad").
- /terminal is the portfolio as a pretend SSH session. Its folders are the page's sections and its files are built
  from src/data at render time: never copy portfolio content into it (owner: "read off the current portfolio's
  content so it doesn't need separate updating"). Regenerate the art with scripts/build-terminal-art.py.
- A real SSH server (the untracked Go/Wish draft in ssh-portfolio/) needs a VPS; keep to free hosting unless the
  owner decides otherwise.
- "Ask about me" opens Claude or ChatGPT with a prompt built from `personal`. Media appearances scroll as a strip that
  pauses on hover/focus; its static frame keeps the media-card resident perch; reduced motion shows a scrollable row.

- Friend Areas (7 October 2026): random selection belongs in README regeneration; websites expand the existing Eevee garden with a dropdown. Preserve compact layout, native rosters, original scenery animation and collision boundaries. Show drafts and renders before merging. Distinguish verified game assets from reconstructed scenery, and hand-traced collision zones from extracted game data.

- Friend Area corrections (7 October 2026): Moonview stairs and the lab's dark floor corners are walkable. Add Kyogre's base and another legendary base; curate later-generation guests by habitat rather than treating them as original PMD assignments. Both Voracity and portfolio need visible arrows, clickable expansion, a map dropdown and saved choice; Left/Right works while the map is focused. The owner approved the original preview PRs for merge.
## Licence (2026-10-07)
- The owner chose "all rights reserved" for this public repo (replacing Apache 2.0, which let anyone reuse it).
  LICENSE reserves the owner's own work; NOTICE.md lists third-party material under its owners' terms. Keep NOTICE.md
  current when adding sprites, fonts, data or music, and never present third-party assets as the owner's.

- Diancie dialogue (8 October 2026): the owner wants activity close to live across Voracity, portfolio and README. Two-hour or thirty-minute refreshes are too slow. Separate the lightweight activity feed from the garden, poll frequently while visible, preserve private-repo redaction and distinguish scheduled polling from immediate push delivery.
- Pokémon PC (11 October 2026): one sprite set at one scale (Smogon box icons, PokeAPI 96px fronts; natural size times an integer, never fitted). The left bar lists boxes: Cursor companion, one per Friend Area (Transform Forest first) and Free roaming; opening a box lists its Pokémon like the in-game party panel. Fixed mascots, the search pair and bonded pairs are not listed. Apply to Voracity and the portfolio together.

- PC forms (11 October 2026): select a left-panel place, click a right-panel species, then pick its form; remove Use cursor/Choose. Import every available PMD form for residents. Usable here only applies to the supported custom cursors. Keep the native pointer visible over the PC and prevent sidebar clipping. Review, merge and redeploy both sites; skip Voracity CI for this release because private Actions minutes are exhausted.
- Explorer team (11 October 2026): the README card and Voracity show a non-shiny Mystery Dungeon pair, Squirtle leading and Treecko partnering (previously Charcadet and Fuecoco). Keep both surfaces identical.
- 12 October 2026: Crystal Crossing (Explorers of Sky map d17p11a, native palette animation via pret/pmd-sky + skytemple-files) is a Friend Area with Diancie and Carbink. The 404 page is just "404 / Looks like we're lost / map / Back home", no credits: a random one of Crystal Crossing, the starlit cave lake or the crystal lakeshore, with Diancie, three Carbink and a lost shiny Psyduck. Never source a ROM online; decompilation data or the owner's own dump only.

## Friend Area expansion (2026-10-12)

- Media design (15 October 2026): the owner disliked the image-washed glass cards. Start from the pre-glass compact editorial layout; preserve its character and apply restrained glass principles, with photos confined to the hover preview. Review, merge and verify the Vercel production deployment.
- Adding Friend Areas never removes or rewrites the Red Rescue Team ones the owner built; existing areas may only gain visitors.
- Voracity mirrors the portfolio's Friend Areas (same catalog and scripts); keep both on even footing in matching PRs.
- Later-generation Pokémon fill areas by family and habitat; species without a SpriteCollab sprite are kept in data and skipped.

- Media previews (15 October 2026): retrieve the actual Instagram post images using public embed metadata when needed. The Also featured on LegalQuants link should preview the owner's profile page and include the official LQ logo. Keep images local so previews do not depend on expiring CDN URLs.

- Architecture review (16 October 2026): run Fallow and verify its findings before cleanup; implement polymorphic classes where behaviour warrants a shared contract, retain runtime-neutral logic, and show implemented classes in C4/component and code-level diagrams. Distinguish completed refactors, remaining findings and validation failures.

- Refactor constraint (16 October 2026): preserve the existing user-facing appearance and interactions during code-quality cleanup; verify affected behaviour against the pre-refactor implementation and browser checks.

- Portfolio content (20 October 2026): current experience is PwC / NewLaw; retain the unconfirmed role/type and Something is brewing details. Keep Highlights curated, then group projects as Legal systems & data, Agent skills & workflows, and Other experiments. The Legal Engineering section opens the manifesto in a reader; allow embedding only from the production portfolio origin. Private skill repositories stay private and link to public guide descriptions.

- Experience label correction (20 October 2026): the current-role tab reads only PwC, without / NewLaw. Keep NewLaw in the experience details. Both PwC roles use the PwC tab label.

- Legal Engineering copy (20 October 2026): use the working paper discourse: open entry with substantive competence, engineering beyond a go-to-market role, and more than a lawyer with an interest in AI. Avoid manifesto in portfolio and README display labels; use Legal Engineering as a Discipline and Read more.
- Qualification clarification (20 October 2026): the entry barrier point concerns an LL.B. law degree, not an LL.M. or a large language model.

- Legal Engineer critique (20 October 2026): section heading Legal Engineer? and opening What is a legal engineer? Use academic, lawyerly prose: open entry without PQE/title gatekeeping, substantial competence beyond either profession's curiosity, and responsibility beyond adoption. Add a call to define the role beyond market forces to prevent dilution, and enclose the whole section content and button in one card.
- Guide rebrand (20 October 2026): the user chose Legal Engineering Defined for the guide, GitHub repository and public site address, with formal third-person prose and no biography or certification anecdote. Portfolio links and reader labels must follow the renamed guide.

- Section order (20 October 2026): Projects precedes the Legal Engineer? critique card. Keep the Friend Areas with Projects and match the left navigation and terminal folder order.

- PwC naming (20 October 2026): the current experience panel uses PricewaterhouseCoopers LLP in full; the tab remains PwC.

- Legal Engineer? conviction (22 October 2026): after the academic critique, a short first-person line (Am I a “legal engineer”? Maybe. ...) introduces Read more as the owner's work-in-progress attempt to reconcile law and technology and define the role. It sits inside the card above the button and in the terminal file.

- Gen 3 game screens (30 November 2026): lay out menus from the decomp's own numbers (window templates, sprite coords, palettes) and then measure the composed art before placing text; the owner spots 1-2px misalignment (Cancel pill, bag icon box). Sprites go in front of above-layer tiles on rows north of their feet: draw the above layer row by row, interleaved with sprites, never as one sheet over everything.
- Sapphire cartridge content (30 November 2026): portfolio content lives in the world (buildings, hosts, signs), not in the Start menu. The bag stays empty until the owner names items; the party is their Adventure Record lead six (Diancie first) at Lv100 on Smogon sets, with real ribbons and Mega Stones. The player is called Seofon, never Rosa, in anything visible.
- Gen 3 map layering (30 November 2026): the legacy genpokemon renderer gets metatile layers wrong. Follow field_camera.c: the top half of NORMAL and SPLIT metatiles is BG1 (over every sprite), the top of COVERED is BG2 (under). Don't patch clipping with draw-order hacks; fix the layer export.
- 3DS game state (30 November 2026): the game must survive closing the console and Read more. Keep it in module scope plus a small localStorage save, and boot straight back into the inserted cartridge. A tap in a new direction turns on the spot (Gen 3), so talking to the follower doesn't walk into it.
- In-game dialogue (30 November 2026): characters don't name the owner. Allude instead ("the owner of this dimension"). Keep keyboard shortcuts away from keys people press by accident (Shift); J/K mirror A/B.
- Gen 3 collision and animation (30 November 2026): the collision bits don't stop you walking on water. Block every behaviour the game marks surfable (metatile_behavior.c), and animate every map from the decomp's own tileset_anims.c, not a hand-copied subset. Follower-style Pokémon sprites always loop their two frames.
- Legendary rooms (30 November 2026): every legendary must be reachable from the ring (walk or Surf) and wait somewhere meaningful: its own map spot, else the far end of the walk on open ground, never mid-corridor. Check decomp formats per revision (pokeemerald uses INCGFX_U16, pokefirered INCBIN_U16) and verify generated frames actually differ.
- Patch scripts (30 November 2026): writing regexes through Python heredocs turned `\b` into a backspace character twice, silently breaking a replace. After patching code with escapes, scan for control characters (any char < 0x20 other than tab/newline) before committing.
- Branching (30 November 2026): `gh pr merge` doesn't update the local origin/main ref. Always `git fetch origin` before `git checkout -b <branch> origin/main`, or the new branch silently misses the PRs just merged (PR #115 had to be replaced by #116). If a rebased branch needs a force-push, push it under a new name instead.
- Seofon's museum (5 December 2026): the owner prefers real Gen 3 maps (Emerald/FireRed tiles) to DS 3D maps rasterised top-down. The BW2 Nacrene render looked rough next to the pixel art, so offer Gen 3 interiors first. Keep in-game titles and lines plain: a page is "KYOGRE", not "THE KYOGRE SEA", and the curator doesn't gush.
- Card scans (5 December 2026): match scans by artwork and set number, not by name, and record every source in collection/images.json. Limitless has no vintage Japanese prints or Chinese exclusives, so ask the owner for scans of those rather than shipping a stand-in. When the site's own audio and the 3DS's both play, the 3DS wins: pause the page's music while the console is open.
- Mystery dungeons (29 December 2026): Pokémon must never overlap, in Friend Areas or on the 404 page. Buttons that belong to the game world use the game's own menu frame and font.
- Game font (29 December 2026): dialogue boxes, the mail window and PMD cards use the Red Rescue Team menu font at the height the text had before. The owner found 24px too big; one pixel more than the old Pixelify Sans size gives the same height.
