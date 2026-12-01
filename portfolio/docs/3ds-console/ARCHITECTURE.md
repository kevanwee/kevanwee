# 3DS console: architecture

The red 3DS XL in the left panel opens a pop-up console. Its playable cartridge, **Sapphire**, is a Pokémon game
written in TypeScript: a canvas engine inside the Next.js portfolio, with no game engine or emulator. The player
(Seofon) walks Rustboro City, where the buildings' hosts present the portfolio's sections. Hoopa rings lead to
58 legendary rooms with Gen 3 battles, and the Pokédex fills as you go.

The game's art, maps, music and sounds are not redrawn. Python exporters decode them from the pret decompilation
projects at pinned revisions, and the browser plays the results. So the work splits in two:

| Half | Where | Runs | Language |
| --- | --- | --- | --- |
| **Asset pipeline** | `portfolio/scripts/worlds/` | On the owner's machine, by hand | Python |
| **Game runtime** | `portfolio/src/components/console/` | In the visitor's browser | TypeScript (React for the shell only) |

They meet at committed files: PNG/MP3 under `public/rustboro/` and JSON under `src/data/`. Vercel only bundles
them; the build never runs Python.

See also [C4 diagrams](C4.md) and [How everything works](HOW-IT-WORKS.md).

## The big picture

```mermaid
flowchart LR
    subgraph upstream["Upstream (GitHub, pinned commits)"]
        pret["pret decomps<br/>pokeemerald · pokeruby · pokefirered ·<br/>pokered · pokediamond · pokebw2"]
        exp["pokeemerald-expansion<br/><i>species after Gen 3</i>"]
    end
    subgraph pipeline["Asset pipeline · Python · run by hand"]
        export["scripts/worlds/export-*.py<br/>decode graphics, maps, music, SFX"]
        cache[(".cache/<br/>fetched sources")]
    end
    subgraph repo["Repository (committed output)"]
        pub["public/rustboro/**<br/>PNG · MP3 · paths.json · shiny.json"]
        data["src/data/*.json<br/>maps · UI layouts · Pokédex · battle"]
        content["data/index.ts<br/><i>the portfolio's own content</i>"]
    end
    subgraph browser["Visitor's browser"]
        shell["Console3DS<br/><i>React pop-up</i>"]
        game["RustboroGame + modules<br/><i>canvas 240×160, 60 fps</i>"]
        ls[("localStorage<br/>save · Pokédex · cartridge · mute")]
    end
    pret & exp -->|raw files| export
    export <--> cache
    export --> pub & data
    data -->|bundled| game
    content -->|hosts' lines| game
    pub -->|fetched at runtime| game
    shell --> game
    game <--> ls
    game -->|Read more| page["Portfolio page<br/><i>scrolls to the section</i>"]
```

## Runtime modules

All in `portfolio/src/components/console/` (about 2,600 lines).

| Module | Role |
| --- | --- |
| `Console3DS.tsx` | The pop-up: opening animation, boot, cartridge menu, keyboard and on-screen buttons. Loaded on demand (`next/dynamic`) when the 3DS is pressed. |
| `RustboroGame.tsx` | The game: state, the frame loop, movement and collision, rooms, townsfolk and wild Pokémon, rings, doors, ledges, surfing, menus (Start, Pokémon, Bag, Trainer Card, Pokédex) and drawing. |
| `battle.ts` | Legendary battles: transition, intro, FIGHT / BAG / POKéMON / RUN, Poké Ball throw and the Gen 3 catch check. |
| `title.ts` | Sapphire's title screen. |
| `rustboro-content.ts` | What people say, read from `data/index.ts` so the game matches the page; the party. |
| `gen3-text.ts` | The Gen 3 fonts, text boxes, windows and menus. |
| `music.ts` / `gen3-audio.ts` | Web Audio: looping area music; sound effects and cries. Both follow the mute toggle. |
| `shiny.ts` | Shiny odds (Shiny Charm, 3/4096) and recolouring sprites to their shiny palette. |

## Asset pipeline

All in `portfolio/scripts/worlds/`. Each exporter fetches only the files it needs from a pinned commit, caches
them, decodes them with the decomp's own data (tiles, palettes, metatile behaviours, song scripts) and writes a
`sources.json` with every input's URL and SHA-256.

| Exporter | Produces |
| --- | --- |
| `export-rustboro.py` | Rustboro, its routes and interiors: ground/above layers, collision, water, ledges, grass, people, follower sprites for every species |
| `export-ds-maps.py` (+ `ds_nitro.py`, `ds_glb.py`, `ds_raster.py`) | Diamond/Pearl and Black 2/White 2 legendary maps, rendered top-down from their 3D models |
| `export-dp-legends.py` | Sinnoh legendaries' DP overworld sprites |
| `export-gen3-ui.py` | Fonts, text boxes, Start menu, Pokémon and Bag screens |
| `export-dex-card.py` | Pokédex and Trainer Card art, each era's front sprites, species info |
| `export-extras.py` | Door animations, Pokédex text, Sapphire's title screen and song |
| `export-battle.py` | Battle backgrounds, text boxes, healthboxes, balls, and throw/shake paths simulated from the decomp's own maths |
| `export-music.py` (+ `gb_music.py`, `ds_music.py`) | Area and legendary music, rendered through re-implemented GBA, Game Boy and DS sound engines |
| `export-sfx.py` | Sound effects and every species' cry |
| `export-shiny.py` | Normal-to-shiny colour maps (and exact shiny PNGs where a palette repeats a colour) |
| `tileset_anims.py` | Tileset animation (water, flowers) read from `tileset_anims.c` |

## Key decisions

- **Decode, don't redraw.** Every sprite, map, sound and timing comes from the decomps, so the game looks and
  sounds like the originals and each asset can be traced to its source commit.
- **Commit the output.** The pipeline's results are committed, so deploys don't depend on GitHub, Python or the
  decomps being available.
- **One canvas, plain TypeScript.** React draws only the console shell. The game is a single
  `requestAnimationFrame` loop over a state object, in the GBA's own 240×160 resolution, scaled with
  nearest-neighbour filtering.
- **Content comes from the site.** The hosts' lines are built from `data/index.ts`, and *Read more* scrolls the
  real page to that section. The game never duplicates the portfolio's text.
- **No server.** Saves live in the visitor's `localStorage`. The Pokédex has its own key, so changes to the game
  save never wipe it.
- **Loaded on demand.** Nothing of the console is downloaded until the 3DS is pressed. Maps, sprites and sounds
  are fetched as each area needs them.
