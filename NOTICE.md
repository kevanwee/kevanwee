# Third-party material

This repository contains material that Kevan Wee did not make. It is **not** covered by
[LICENSE](LICENSE): each item belongs to its owners and is used under their terms, as below.
Nothing here grants you rights in it.

## Pokémon

Pokémon, and all related names, characters, sprites, maps, music and logos, are owned by
Nintendo, Creatures Inc., GAME FREAK inc. and The Pokémon Company. They appear in this
non-commercial personal project without affiliation with or endorsement by those companies.
This covers, among others, game sprites and maps, the Thunder Meadow friend area and Explorer
Rank badges (via the Mystery Dungeon Wiki), item sprites (via PokeAPI and WikiDex), the
Littleroot Town music, and the Squirtle from Pokémon Blue's title screen in the terminal's
welcome art.

## Sprites and art

| Material | Source | Terms |
| --- | --- | --- |
| Pokémon sprite sheets and portraits | [PMD SpriteCollab](https://sprites.pmdcollab.org/) contributors; each artist is credited on its sprite's page | [CC BY-NC 4.0](https://creativecommons.org/licenses/by-nc/4.0/) for community sprites (some are cropped, recoloured or combined here); Chunsoft originals remain Nintendo / Chunsoft material |
| Friend Area backgrounds (Transform Forest, Mushroom Forest, Mt. Moonview, Decrepit Lab, Seafloor Cave and Volcanic Pit) and stone frames | Toastypk and MYSTERY_DUNGEON / The Spriters Resource, via the [Pamtre Berry archive](https://pamtre-berry.neocities.org/articles/friendareas), which describes some scenery-layer reconstruction | Their owners' terms |
| Friend Area scenery (all Red Rescue Team areas, Explorers of Sky areas and the 404 caves) | Decoded from the [pret/pmd-red](https://github.com/pret/pmd-red) and [pret/pmd-sky](https://github.com/pret/pmd-sky) decompilations' map data at pinned revisions (Explorers maps with [skytemple-files](https://github.com/SkyTemple/skytemple-files)); no ROM is used. Receipts with SHA-256 hashes sit beside each map in `portfolio/public/friend-areas/` and `portfolio/public/lost-cave/` | Original game artwork of Nintendo, Creatures, GAME FREAK and Spike Chunsoft |
| Mystery dungeon floors, move effects, menu font (`RescueTeamMenu.ttf`) and button frames | Decoded from the [pret/pmd-red](https://github.com/pret/pmd-red) decompilation; no ROM is used. Sprites in the dungeons are from PMD SpriteCollab. `portfolio/public/dungeon/CREDITS.md` names the revisions and artists | Original game artwork of Nintendo, Creatures, GAME FREAK and Spike Chunsoft; sprites as above |
| Mega Evolution symbol pixel art | PixelTheCollector | Used with credit; the symbol itself is The Pokémon Company / Nintendo's |
| Item sprites | [PokeAPI sprites](https://github.com/PokeAPI/sprites), WikiDex | Game assets of The Pokémon Company / Nintendo |

## Media previews

SMU SCIS's Instagram internship photographs and the LegalQuants profile capture and
LQ icon illustrate the owner's linked appearances/profile. Original photography,
page design and branding retain their owners' rights. Source URLs and retrieval date
are recorded in `portfolio/public/media/SOURCES.md`.

## Fonts

| Font | Terms |
| --- | --- |
| Pixelify Sans | [SIL Open Font License 1.1](https://openfontlicense.org/); the licence ships beside the font (`portfolio/public/fonts/PixelifySans-OFL.txt`, `genpokemon/readme_art/fonts/OFL.txt`) |
| Inter, Playfair Display | SIL Open Font License 1.1, loaded through `next/font` |

## Data

| Data | Terms |
| --- | --- |
| NEA 24-hour and 2-hour weather forecasts, from data.gov.sg | [Singapore Open Data Licence v1.0](https://data.gov.sg/open-data-licence); the notice is shown beside the data |
| Open-Meteo weather (fallback) | [CC BY 4.0](https://creativecommons.org/licenses/by/4.0/); "Weather data by Open-Meteo.com" is shown beside the data |
| GitHub contribution counts | GitHub, via the public mirror at github-contributions-api.jogruber.de |

## Software

The portfolio's npm dependencies (listed in `portfolio/package.json` and pinned in
`portfolio/package-lock.json`) are not bundled in this repository's source and remain under
their own licences.

Full PC residents retain SpriteCollab source sheets, XML, contributor credits and CC BY-NC 4.0 in `portfolio/public/pokemon-pc`; see `resident-forms.json`, `resident-receipts.json`, `SpriteCollab-LICENSE.md` and `import-report.json`. Timing is converted to renderer units; absent actions reuse native Idle/Walk. Original game artwork retains its owners' rights.
