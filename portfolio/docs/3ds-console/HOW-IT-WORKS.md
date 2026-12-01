# 3DS console: how everything works

How the pieces in [Architecture](ARCHITECTURE.md) and the [C4 diagrams](C4.md) behave at runtime, and how
assets get from the decomps into the game.

- [1. From button to game](#1-from-button-to-game)
- [2. The frame loop](#2-the-frame-loop)
- [3. Drawing a frame](#3-drawing-a-frame)
- [4. Screens: the UI state machine](#4-screens-the-ui-state-machine)
- [5. The world: rooms, rings and doors](#5-the-world-rooms-rings-and-doors)
- [6. Portfolio content in the game](#6-portfolio-content-in-the-game)
- [7. Legendary battles](#7-legendary-battles)
- [8. Shiny Pokémon](#8-shiny-pokémon)
- [9. Saving](#9-saving)
- [10. Sound](#10-sound)
- [11. The asset pipeline](#11-the-asset-pipeline)

## 1. From button to game

The console's code isn't downloaded until the 3DS is pressed. The inserted cartridge is remembered, so the next
open skips the cartridge menu. The game's state lives at module level, so closing and reopening the console carries
on where you left off.

```mermaid
sequenceDiagram
    actor V as Visitor
    participant LP as LeftPanel
    participant C as Console3DS
    participant G as RustboroGame
    participant LS as localStorage

    V->>LP: presses the 3DS
    LP->>C: next/dynamic import, mount
    C->>C: phase closed → opening → boot
    C->>LS: kevan-3ds-cart?
    alt a cartridge is inserted
        C->>G: phase play: mount the game
    else none
        C->>C: phase menu: pick a cartridge (Sapphire playable, Red Rescue Team not yet)
        C->>G: phase game → play
    end
    G->>LS: load save and Pokédex (first open only)
    G->>G: title screen (once per page visit), then the field
    loop every key
        V->>C: arrows / A (X, K, Space) / B (Z, J) / Start (Enter) / Select (Backspace)
        C->>G: hold(dir) · press(button) · run(on)
    end
```

## 2. The frame loop

One `requestAnimationFrame` loop drives everything. Time is measured in GBA frames: `dt` is the elapsed time ×
60 fps, capped at 3, so a slow frame never teleports anything. A tile is 16 px. Walking takes 16 frames per tile,
running and surfing 8. Progress past a tile carries into the next step, so walking never pauses for a frame.
The follower shares Seofon's step clock and lands when he does.

```mermaid
flowchart TD
    raf(["requestAnimationFrame"]) --> dt["dt = elapsed × 60, max 3<br/>tick, play time"]
    dt --> music{"area or screen changed?"}
    music -->|yes| song["music.play(song for the map)"]
    music --> fade["advance fade<br/>(half-way: run its action)"]
    song --> fade
    fade --> field{"screen is field<br/>or dialogue?"}
    field -->|yes| move["advance Seofon's step<br/>arrival: doors, ledge hop, landing from surf"]
    move --> pet["follower: same step clock"]
    pet --> input{"idle?"}
    input -->|"held arrow or queued tap path"| step["step(dir): ledge? door? ring? water? folk? wall?"]
    input --> folk["update folk: wanderers, wild spawns,<br/>legendaries coming ashore"]
    step --> folk
    field -->|no| hold["menu key repeat<br/>(Pokédex / Bag lists)"]
    folk --> draw["draw the current screen"]
    hold --> draw
    draw --> raf
```

## 3. Drawing a frame

The field is drawn in the Gen 3 order (`field_camera.c`): the map's lower layer, animated tiles, sprites sorted by
their feet, then the map's upper layer, which covers anyone standing behind a roof or tree. The canvas is 240×160
and scaled with `image-rendering: pixelated`.

```mermaid
flowchart LR
    a["ground.png<br/><i>BG2/BG3</i>"] --> b["animated tiles<br/><i>water, flowers</i>"]
    b --> c["ripples, grass, door frame"]
    c --> d["sprites by y:<br/>folk · wild · legendary ·<br/>follower · Seofon + shadow"]
    d --> e["above.png<br/><i>BG1, clipped at open doors</i>"]
    e --> f["shiny sparkles"]
    f --> g["map-name pop-up ·<br/>text box · menus"]
    g --> h["fade to black"]
```

Menus, the Pokédex, the Trainer Card, the title screen and battles replace the field with their own full-screen
art.

## 4. Screens: the UI state machine

`s.ui` holds the current screen. Its `kind` decides what A, B and the arrows do and what is drawn.

```mermaid
stateDiagram-v2
    [*] --> title: first open per page visit
    title --> none: A / Start
    none --> talk: A on someone, a sign, water, a ring
    talk --> none: last page
    talk --> battle: talk to a legendary
    none --> start: Start
    start --> dex: POKéDEX
    start --> party: POKéMON
    start --> bag: BAG
    start --> card: SEOFON
    start --> none: EXIT / B
    party --> summary: A
    summary --> party: B
    dex --> start: B
    bag --> start: B
    card --> start: B
    battle --> none: caught / ran (fade)
    none: none (field)
```

## 5. The world: rooms, rings and doors

All maps are **rooms** of the same shape in `src/data/rustboro.json`. Each has ground and above layers, rows of
collision, water, ledges and grass, its people, and exits. There are three kinds:

- **Town:** Rustboro City stitched to Routes 104, 115 and 116, with wild Pokémon of every species roaming
  (legendaries excepted).
- **Interiors:** six buildings, each standing for a section of the portfolio.
- **Legendary rooms:** 58 rooms, one or more per legendary: Emerald's own maps, Red/Blue in Gen 1 style, FireRed,
  and Diamond/Pearl or Black 2/White 2 maps rendered top-down from their 3D models.

Each page visit places 2–3 **Hoopa rings** in town, each to a different legendary that hasn't been caught yet,
on tiles reachable from the start. A legendary that Seofon can't walk up beside (Groudon in lava) comes ashore
when he gets close.

```mermaid
sequenceDiagram
    actor V as Visitor
    participant G as RustboroGame
    participant A as gen3-audio

    V->>G: A facing a ring
    G->>V: "Step through the ring?" YES / NO
    V->>G: YES
    G->>A: SE warp in
    G->>G: fade out, switch room, place Seofon at the ring's arrival tile, spawn its folk
    G->>G: music: the legendary's battle theme · map-name pop-up
    Note over G: walking into a door instead: the door opens (field_door.c frames),<br/>Seofon steps in, then the same fade and room switch
```

Movement follows Gen 3:
- A tap turns Seofon on the spot; holding the arrow walks.
- Facing a ledge hops over it with an arc and a shadow.
- A on water asks to Surf.
- Tapping a tile on the screen walks there by the shortest path.

## 6. Portfolio content in the game

The game never copies the portfolio's text. `rustboro-content.ts` builds the hosts' lines from `src/data/index.ts`,
so editing the site updates the game. *Read more* closes the console and scrolls the page to that section.

```mermaid
sequenceDiagram
    actor V as Visitor
    participant G as RustboroGame
    participant RC as rustboro-content.ts
    participant D as data/index.ts
    participant C as Console3DS
    participant P as Portfolio page

    V->>G: talks to a building's host
    G->>RC: HOST_LINES[section]
    RC->>D: projects, experience, research, …
    G->>V: lines, then READ MORE / KEEP EXPLORING
    V->>G: READ MORE
    G->>C: onSection(section)
    C->>C: close the console
    C->>P: window event portfolio:navigate (section)
    P->>P: scroll to the section
```

## 7. Legendary battles

`battle.ts` is a small state machine. The field shows through the first two phases. After that a queue of steps
(messages, animations, actions) runs one at a time, pausing for the menu or for A.

```mermaid
stateDiagram-v2
    [*] --> flash: talk to the legendary (cry)
    flash --> wipe: 48 frames, grey ×3
    wipe --> intro: 24 frames
    intro --> run: strip opens, background halves and legendary slide in,<br/>cry, healthbox (a shiny one sparkles)
    state run {
        [*] --> appeared: "Wild X appeared!"
        appeared --> sendout: "Go! LEAD!" ball arc, grows out
        sendout --> menu
        menu --> moves: FIGHT
        moves --> menu: B
        moves --> hit: a move. HP drains, never below 1
        hit --> menu: "is watching carefully!"
        menu --> throw: BAG
        throw --> menu: broke free after 0–3 shakes
        throw --> caught: 4 checks passed
        menu --> fled: RUN
    }
    run --> [*]: caught → owned, saved, ring removed
```

The throw replays per-frame paths that `export-battle.py` simulated from the decomp's own fixed-point code: the
arc, the opening flash as the legendary is drawn in, four bounces and up to three shakes. The number of shakes
comes from Gen 3's capture formula (`Cmd_handleballthrow`), with catch rate 255 so a weakened legendary is
almost always caught.

## 8. Shiny Pokémon

Wild Pokémon and legendaries are shiny at the Shiny Charm's odds, 3/4096. Red/Blue rooms are excepted, since Gen 1
had no shinies. Sprites are indexed PNGs saved with the normal palette. `shiny.ts` recolours them with the
normal-to-shiny colour map from `public/rustboro/shiny.json`, or loads a ready shiny PNG where a palette repeats a
colour.

```mermaid
flowchart LR
    roll{"spawn: random < 3/4096"} -->|wild| ow["follower sprite recoloured<br/><i>sparkle + SE_SHINY on screen</i>"]
    roll -->|legendary| room["looks normal in its room"]
    room --> bt["battle: era's shiny front + sparkle"]
    ow & bt --> dex["Pokédex: shiny sighting saved;<br/>entry pages normal ↔ SHINY"]
```

## 9. Saving

Nothing is sent anywhere. Two `localStorage` keys hold the game, so changes to the game save can never wipe the
Pokédex. Seofon's position isn't restored inside a legendary room, because rings move each visit.

| Key | Holds |
| --- | --- |
| `kevan-3ds-sapphire-v2` | Map, position, facing, party order, surfing |
| `kevan-3ds-pokedex` | Species seen (with the eras of their sprites), shiny sightings, caught legendaries, play time |
| `kevan-3ds-cart` | The inserted cartridge |
| `kevan-3ds-music-muted` | Mute |

The game saves on room changes, new sightings and catches, and when the console closes. It also asks the browser to
keep the site's storage (`navigator.storage.persist`).

## 10. Sound

- **Music** (`music.ts`): one song per area from `rustboro-music.json`, so each building and legendary room has its
  own. Songs loop seamlessly between their loop points through Web Audio and crossfade on area changes. A capture
  silences the music for the jingle.
- **Sound effects and cries** (`gen3-audio.ts`): Emerald's own SEs and each species' cry. They're fetched the first
  time they're needed and kept.

All of it is rendered offline by the exporters:
- GBA songs and SEs go through a re-implementation of the m4a sound engine.
- Red/Blue songs go through the Game Boy engine.
- DS songs go through the Nitro sequence player.

## 11. The asset pipeline

```mermaid
flowchart LR
    pin["pinned commit URL<br/><i>raw.githubusercontent.com</i>"] --> get["get(): fetch once<br/>into scripts/worlds/.cache"]
    get --> decode["decode with the decomp's own data"]
    subgraph decode_kinds["what is decoded"]
        g["4bpp tiles + palettes → PNG<br/>metatiles + behaviours → collision, water, ledges, grass"]
        m["song scripts + instruments → audio engine → MP3"]
        d["DS 3D models → top-down raster → map PNG + collision"]
        t["C tables and functions → JSON<br/>(text, layouts, timings, simulated paths)"]
    end
    decode --> decode_kinds
    decode_kinds --> out["public/rustboro/** and src/data/*.json"]
    decode_kinds --> src["sources.json<br/>URL + SHA-256 of every input"]
    out --> commit["git commit → push → Vercel deploy"]
```

The owner runs each exporter by hand, for example `python scripts/worlds/export-sfx.py`. Usage checks keep them
honest: `export-sfx.py` confirms that each sound is played where it claims in the pinned source, and new battle
sounds get their own gain so existing sounds aren't re-encoded.
