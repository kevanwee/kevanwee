# Phone nav: gliding pill and push drawer

Status: approved and built, 30 Dec 2026

## Why
The phone nav works but feels flat. The owner wants some dynamism, combining two effects from reference images: a side drawer that pushes the page away, and a tab bar whose dark pill glides between tabs.

## Goals
- The current-section marker moves instead of switching colour.
- Opening the menu feels physical: the page itself slides aside.
- The bar stays the main way around. One tap still reaches any section.

**Not included:** the desktop nav, section content, new sections, a bottom bar.

**It fails if** scrolling becomes less smooth, the page loses its place, or a visitor has to open the drawer to get around.

## Approaches
- **A. Keep the bar, add a drawer. Chosen.** Adds motion to the nav that exists. Most work, because the page must hold its place while tilted.
- **B. Everything in the drawer.** More room for content, but an extra tap for every jump and no current-section marker.
- **C. Floating bar at the bottom.** Closest to the reference, but cramped with six tabs, and it covers content and the Pokémon.

## The bar
```
[≡]  Kevan Wee                 [CV]
 About (Experience) Research Projects …
```
- One dark pill sits behind the labels and moves to the current section in about 0.35s, stretching slightly on the way. Labels lighten exactly where it covers them. Tabs lose their individual outlines, as in the reference.
- It follows scrolling. After a tap it goes straight to the chosen tab and ignores the sections that scroll past.
- The row still scrolls sideways to keep the current tab in view.
- ≡ is new, on the left. The ◀ Adventure Record button moves into the drawer. CV stays, and the name still appears only after the big heading scrolls away.

## The drawer
```
┌──────────────┬───────
│ (chibi)      │╭──────
│ Kevan Wee    ││ page,
│ Computing &  ││ tilted
│ Law          ││ and
│ ◦ About      ││ rounded
│ ● Experience ││
│ ◦ Research … ││
│ ◀ Adventure  ││
│ >_ SSH       │╰──────
│ in gh ig ✉   │
└──────────────┴───────
```
- Dark warm background. The page slides right about 72% of the screen (320px at most, for tablets), shrinks a little, turns in 3D so its far edge swings towards the viewer, and gets rounded corners, in about 0.5s.
- Items fade in one after another, about 0.05s apart: picture and name, six sections with icons, Adventure Record, SSH, then LinkedIn, GitHub, Instagram and email.
- The picture is the cloud chibi already beside the name.
- Choosing a section slides the page back, then scrolls to it.
- It closes by tapping the page, tapping ×, swiping left or pressing Escape.

## Behaviour that must hold
- The page returns to the exact scroll position it left.
- The Pokémon pause while the drawer is open and stay on their cards.
- Keyboard focus stays in the drawer and returns to ≡ when it closes. The page behind cannot be used or read by a screen reader.
- With reduced motion on, the pill and drawer switch instantly with no slide or tilt.
- Shown below 1024px, as now. Widening the window past that closes the drawer.
- The drawer scrolls if a short screen cannot fit it.

## How it is built
- CSS transforms and opacity only. No new package.
- The page's outer element is pinned to the screen and moved as one card, while a spacer keeps the document's height. The browser's scroll position therefore never changes. The fixed Pokémon layer is inside that element, so it moves with the card.
- The drawer sits outside that element and is marked as a modal dialog, which already pauses the overworld and smooth scrolling.
- The cursor and pop-up windows must also sit outside the card, or they would be tilted with it.
- Files: `MobileNav.tsx`, a new `MobileDrawer.tsx` with its own stylesheet, and small changes to `page.tsx`. `PokemonOverworld.tsx` and `TeddiursaRoamer.tsx` hold still while the page is aside. Icons shared with `LeftPanel.tsx` move to one file.

## Checks
- New browser test at 390px and 768px: the pill lands on each tab; the drawer opens and closes each way; scroll position is unchanged; focus is kept and returned; reduced motion is instant; nothing scrolls sideways.
- Existing navigation, overworld and responsive tests still pass.
- Screenshots partway through both movements, and a check for dropped frames with the processor slowed down.

## Calls made here, not by the owner
The chibi as the picture, moving ◀ into the drawer, no icons in the bar (six would not fit), and the exact timings and angles.
