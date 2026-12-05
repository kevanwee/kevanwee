import {
  aboutParagraphs, achievements, education, experiences, featuredProjects, mediaAppearances, otherProjects, personal, research,
} from "@/data/index";

/* What Rustboro's people say and Seofon's party; the town's lines are read from the site's own data (data/index.ts) so the game
   never drifts from the page. Lines are the portfolio's own words, not the game's script. */
const short = (s: string, n: number) => (s.length > n ? `${s.slice(0, n - 1).trimEnd()}…` : s);
const firstSentence = (s: string) => s.split(/(?<=\.)\s/)[0];
const ORG: Record<string, string> = {
  "PricewaterhouseCoopers LLP": "PwC", "SMU Yong Pung How School of Law": "SMU Law", "SMU School of Computing & Information Systems": "SMU SCIS",
  "Infocomm Media Development Authority": "IMDA", "State Courts · The Community Justice Centre": "CJC", "Rajah & Tann Technologies": "Rajah & Tann",
  "Tito Isaac & Co LLP": "Tito Isaac", "The Digital & Intelligence Service": "DIS", "Channel News Asia": "CNA",
  "SMU – School of Computing and Information Systems": "SMU SCIS", "Singapore Management University": "SMU", "Rajah & Tann Asia": "Rajah & Tann",
};
const org = (name: string) => ORG[name] ?? name;
const now = experiences[0];

/** The person inside each building who speaks for its section: pages of text, then Read more / Keep exploring. */
export const HOST_LINES: Record<string, string[]> = {
  projects: [
    "Welcome to DEVON CORPORATION! Today's showcase is KEVAN's projects.",
    `Featured: ${featuredProjects.slice(0, 3).map(p => p.title).join(", ")}.`,
    `${featuredProjects.length + otherProjects.length} projects in all, from legal AI to workflow tools.`,
  ],
  research: [
    "Class, today's lesson is KEVAN's research.",
    ...research.publications.map(p => `"${short(p.title, 64)}" at the ${short(p.venue, 48)}.`),
    `Research interests: ${research.tagline.replace(/ · /g, ", ")}.`,
  ],
  experience: [
    "I'm ROXANNE, the GYM LEADER. Here we study KEVAN's experience.",
    `KEVAN is now ${now.role} at ${org(now.company)}, since ${now.period.split(" – ")[0]}.`,
    `Before that: ${[...new Set(experiences.slice(1, 6).map(e => org(e.company)))].join(", ")}.`,
  ],
  contact: [
    "Welcome to the POKéMON CENTER!",
    "Would you like to send KEVAN a letter? PELIPPER delivers it to the team base.",
    `Or write to him at ${personal.email}.`,
  ],
  media: [
    "Welcome! KEVAN has been in the news lately.",
    ...mediaAppearances.slice(0, 2).map(m => `${org(m.outlet)}: "${short(m.title, 70)}"`),
    `${mediaAppearances.length} features on the shelves.`,
  ],
  about: [
    "Teddi! Ursa!",
    "TEDDIURSA hands over a sticky note. It's all about KEVAN!",
    `"${firstSentence(aboutParagraphs[0]).split(",")[0].replace(/^I am\b/, "He's")}."`,
    `"${education.degree}, ${education.secondMajor}, at ${education.institution}."`,
    `"He's into ${personal.tagline.replace(/ · /g, ", ")}." TEDDIURSA looks very proud.`,
  ],
};

/** Everyone else in town and indoors: one line each, picked by map and order. */
const FOLK_LINES: Record<string, string[]> = {
  town: [
    "RUSTBORO is where KEVAN keeps his portfolio. Every building is a section.",
    "The DEVON building up north is full of KEVAN's projects.",
    "Try the GYM if you want KEVAN's work history in one place.",
    "The TRAINERS' SCHOOL keeps his research papers on the board.",
    "I hear he studies Computing AND Law. Both at once!",
    "Press START to check on your POKéMON.",
    "The POKéMON CENTER has a mailbox for letters to KEVAN.",
    "The POKé MART stocks every article written about him.",
    "Hold B to run. SEOFON is quick!",
    "LegalTech, LegalOps, Legal AI… what does it all mean?",
    "SEOFON's house is the place to learn about KEVAN himself.",
    "Nice day for a walk around town, isn't it?",
  ],
  projects: ["Our engineers ship legal tools every week.", "The upper floors are for staff only, sorry!"],
  research: ["I'm reading about DeFi security.", "Legal NLP is harder than it looks.", "Evaluation first, then deployment!", "I wrote a paper too. Well, a draft.", "The teacher grades fairly."],
  experience: ["The GYM LEADER knows every job KEVAN has held.", "Rock-solid experience, right here.", "I'm training to be a consultant too!", "Talk to the LEADER at the back."],
  contact: ["The nurse sends letters on, quick as PELIPPER.", "I left KEVAN a note this morning.", "A good rest heals everything."],
  media: ["I collect clippings about KEVAN.", "That CNA piece was a good read.", "Is the news here free? Great."],
  about: [],
};
/** The Trainer Card's eight badges (Stone to Rain, left to right) stand for the owner's milestones. */
export const BADGES: string[] = [
  ...achievements.slice(0, 4),
  research.publications[0] ? `First-author paper: ${research.publications[0].title}` : achievements[4],
  "Member of LegalQuants",
  achievements[4] ?? "Teaching Assistant",
  `${education.degree}, ${education.institution}`,
];

/** Townsfolk with lines of their own, by sprite id. */
export const FOLK_SPECIAL: Record<string, string[]> = {
  // Seofon's House: LITTLE ICA, and Brendan and May visiting Cutter's House (lines to come).
  ica: ["BRRRR BRRRRRRR!"],
  // The museum through the ring on 2F, at its front desk.
  curator: [
    "Welcome to the MUSEUM!",
    "Every page in these cases is from the collection of the owner of this dimension.",
    "There's more upstairs, KYOGRE included.",
  ],
  brendan: ["…"],
  may: ["…"],
  // Elesa, the Nimbasa Gym Leader, out of place on purpose: a wink at a portfolio that mixes law, code and
  // consulting the way this town mixes Hoenn, Unova, Kalos and Paldea.
  elesa: [
    "Oh! A visitor! I'm ELESA. I'm supposed to be in UNOVA for an event…",
    "Have you noticed? Nothing here quite belongs. An UNOVA trainer in a HOENN town, with POKéMON from KALOS and PALDEA tagging along.",
    "It's like we all fell into a DISTORTION WORLD!",
    "It bears some parallels with the owner of this dimension.",
  ],
  dratini: ["Dra! Dratini!", "The floors here showcase the owner of this dimension's cards."],
  froakie: ["Froa! Froakie!", "FROAKIE is keeping watch over the house."],
  appletun: ["App…?", "I'm craving some apple pie…"],
  fidough: ["Fido…", "…is he from 86?"],
};

/** Residents who say one of their lines at random each time (Yangyang, on the rooftop of Seofon's House). */
export const FOLK_QUOTES: Record<string, string[]> = {
  yangyang: [
    "Protection takes many forms. It can be stepping up for the defenseless, lifting someone out of hardship, or simply offering a quiet ear for someone who's hurting. But whatever the case may be, you must be strong enough to support others.",
    "The wind has taught and guided me. Perhaps, it's up to me to search for the final answer. And I believe it lies within the wind.",
    "Follow the wind's lead.",
    "These wings will soar across the skies and the wilds, reach shores no one has set foot on before... and build a bridge that channels all voices of the world.",
    "Even if your journey takes you somewhere winds don't blow; even if the Streams no longer carry your voice... As long as you carry it and call my name, I will find my way back to you.",
  ],
};

export function folkLine(map: string, index: number) {
  const lines = FOLK_LINES[map] ?? FOLK_LINES.town;
  return lines[index % lines.length];
}

/** What the lead POKéMON is up to when Seofon talks to it: pokeemerald-expansion's generic happy follower
 *  messages (src/data/text/follower_messages.h, sHappyMsg*), with its name for {STR_VAR_1}. */
export const FOLLOWER_LINES = [
  "{NAME} is happy but shy.", "{NAME} is coming along happily.", "{NAME} is composed.",
  "{NAME} seems to be feeling great about walking with you!", "{NAME} is glowing with health.", "{NAME} looks very happy.",
  "{NAME} put in extra effort.", "{NAME} is smelling the scents of the surrounding air.", "{NAME} is jumping for joy!",
  "{NAME} is still feeling great!", "{NAME} looks like it wants to lead!", "{NAME} is doing its best to keep up with you.",
  "{NAME} is happily cuddling up to you!", "{NAME} is full of life!", "{NAME} seems to be very happy!",
];

/** The town's signs, by the map script that would show them. */
export function signLine(script: string) {
  if (script.includes("Gym")) return "RUSTBORO GYM · KEVAN's experience";
  if (script.includes("School")) return "TRAINERS' SCHOOL · KEVAN's research";
  if (script.includes("Pokemart")) return "POKé MART · KEVAN in the media";
  if (script.includes("PokemonCenter")) return "POKéMON CENTER · Get in touch with KEVAN";
  if (script.includes("Devon")) return "DEVON CORPORATION · KEVAN's projects";
  if (script.includes("Cutter")) return "CUTTER'S HOUSE";
  if (script.includes("Tunnel")) return "RUSTURF TUNNEL is closed for now. Come back later!";
  return "RUSTBORO CITY · KEVAN's portfolio. Walk into a building to look inside.";
}

/** Seofon's party: the owner's lead six from the Adventure Record, Diancie first, all at Lv100.
 *  Each is trained to a Smogon set (pkmn.github.io/smogon/data/sets/gen9.json: the format and set name are noted)
 *  for its EVs, IVs, nature and ability. Diancie, Greninja and Dragonite hold their Mega Stones; Smogon has a
 *  Mega set only for Diancie, so the other two keep their regular sets' spreads. Base stats are the species' own (PokéAPI). Ability descriptions
 *  are the games' short summary-screen text: pokeemerald's for Clear Body, pokeemerald-expansion's for abilities
 *  after Gen 3. Growth: "slow" = 5n³/4 EXP, "mediumSlow" = 6n³/5 - 15n² + 100n - 140. */
type Six = [hp: number, atk: number, def: number, spa: number, spd: number, spe: number];
export type Mon = { species: string; name: string; dex: number; gender: string; level: number; types: string[];
  ability: [string, string]; nature: Nature; item: string; base: Six; evs: Partial<Record<Stat, number>>; ivs?: Partial<Record<Stat, number>>;
  growth: "slow" | "mediumSlow"; set: string; ribbons?: [name: string, text: string, icon: string][] };
type Stat = "hp" | "atk" | "def" | "spa" | "spd" | "spe";
type Nature = keyof typeof NATURES;
/** Natures used here: the stat each raises and lowers by 10%. */
const NATURES = { HASTY: ["spe", "def"], QUIET: ["spa", "spe"], NAIVE: ["spe", "spd"], ADAMANT: ["atk", "spa"], TIMID: ["spe", "atk"], CALM: ["spd", "atk"] } as const;
const ORDER: Stat[] = ["hp", "atk", "def", "spa", "spd", "spe"];
export const PARTY: Mon[] = [
  { species: "diancie", name: "DIANCIE", dex: 719, gender: "", level: 100, types: ["rock", "fairy"], ability: ["CLEAR BODY", "Prevents ability reduction."],
    nature: "HASTY", item: "DIANCITE", base: [50, 100, 150, 100, 150, 50], evs: { hp: 108, spa: 184, spe: 216 },
    growth: "slow", set: "National Dex Ubers · Lead (Mega)",
    // Everything she can earn since X/Y: the Champion ribbon of each game whose Hall of Fame she can enter
    // (X/Y, Omega Ruby/Alpha Sapphire, Sun/Moon/Ultra), plus Effort and Best Friends. Text: serebii.net/swordshield/ribbons.shtml
    ribbons: [
      ["KALOS CHAMPION", "A Ribbon awarded for beating the Kalos Champion and entering the Kalos Hall of Fame.", "kaloschampionribbon"],
      ["HOENN CHAMPION", "A Ribbon awarded for beating the Hoenn Champion and entering the Hoenn Hall of Fame.", "hoennchampionribbon"],
      ["ALOLA CHAMPION", "A Ribbon awarded for becoming the Alola Champion and entering the Alola Hall of Fame.", "alolachampionribbon"],
      ["EFFORT", "A Ribbon awarded for being an exceptionally hard worker.", "effortribbon"],
      ["BEST FRIENDS", "A Ribbon that can be given to a Pokémon with which you share a close and meaningful bond.", "bestfriendsribbon"],
    ] },
  { species: "yveltal", name: "YVELTAL", dex: 717, gender: "", level: 100, types: ["dark", "flying"], ability: ["DARK AURA", "Ups all Dark-type moves."],
    nature: "NAIVE", item: "LIFE ORB", base: [126, 131, 95, 131, 98, 99], evs: { atk: 4, spa: 252, spe: 252 },
    growth: "slow", set: "National Dex Ubers · Specially Offensive" },
  { species: "ceruledge", name: "CERULEDGE", dex: 937, gender: "♂", level: 100, types: ["fire", "ghost"], ability: ["WEAK ARMOR", "Hits change Def and Speed."],
    nature: "ADAMANT", item: "LIFE ORB", base: [75, 125, 80, 60, 100, 85], evs: { atk: 252, spd: 4, spe: 252 },
    growth: "slow", set: "OU · Swords Dance" },
  { species: "greninja", name: "GRENINJA", dex: 658, gender: "♂", level: 100, types: ["water", "dark"], ability: ["PROTEAN", "Changes type to used move."],
    nature: "TIMID", item: "GRENINJITE", base: [72, 95, 67, 103, 71, 122], evs: { spa: 252, spd: 4, spe: 252 }, ivs: { atk: 0 },
    growth: "mediumSlow", set: "UU · Choice Specs" },
  { species: "dragonite", name: "DRAGONITE", dex: 149, gender: "♀", level: 100, types: ["dragon", "flying"], ability: ["MULTISCALE", "Reduces damage at full HP."],
    nature: "ADAMANT", item: "DRAGONINITE", base: [91, 134, 95, 100, 100, 80], evs: { atk: 252, def: 4, spe: 252 },
    growth: "slow", set: "OU · Dragon Dance" },
  { species: "fuecoco", name: "FUECOCO", dex: 909, gender: "♂", level: 100, types: ["fire"], ability: ["UNAWARE", "Ignores foes' stat changes."],
    nature: "CALM", item: "EVIOLITE", base: [67, 45, 59, 63, 40, 36], evs: { hp: 140, def: 124, spa: 12, spd: 196 },
    growth: "mediumSlow", set: "LC · Defensive" },
];
const expAt = (g: Mon["growth"], n: number) => Math.floor(g === "slow" ? (5 * n ** 3) / 4 : (6 * n ** 3) / 5 - 15 * n ** 2 + 100 * n - 140);
/** Stats as Gen 3 calculates them (HP, ATTACK, DEFENSE, SP. ATK, SP. DEF, SPEED), plus EXP and EXP to the next level. */
export function stats(m: Mon) {
  const [up, down] = NATURES[m.nature];
  const values = ORDER.map((stat, i) => {
    const core = Math.floor(((2 * m.base[i] + (m.ivs?.[stat] ?? 31) + Math.floor((m.evs[stat] ?? 0) / 4)) * m.level) / 100);
    if (stat === "hp") return core + m.level + 10;
    return Math.floor((core + 5) * (stat === up ? 1.1 : stat === down ? 0.9 : 1));
  });
  const exp = expAt(m.growth, m.level);
  return { values, exp, next: m.level >= 100 ? 0 : expAt(m.growth, m.level + 1) - exp };
}

/** One thing in the bag. `icon` is an item constant without ITEM_ (e.g. "NUGGET"); its picture must be in the icon
 *  strip exported by scripts/worlds/export-gen3-ui.py (add the name to ITEMS there and re-run it to get a new one).
 *  `text` is the description shown bottom-left. On A the bag offers CHECK, which scrolls to `section`, or OPEN,
 *  which opens `href` in a new tab; with neither, CHECK just closes the bag. Leave `count` out for key items. */
export type BagItem = { name: string; icon: string; text: string; count?: number; section?: string; href?: string };
export type Pocket = { name: string; frame: number; items: BagItem[] };

/** The bag's pockets in Emerald's order (frame = the bag sprite's frame for that pocket). Empty for now; the
 *  portfolio itself lives in the town. To add something, put it in a pocket's items, e.g.
 *    { name: "NUGGET", icon: "NUGGET", count: 1, text: "A nugget of pure gold.", section: "about" } */
export const POCKETS: Pocket[] = [
  { name: "ITEMS", frame: 1, items: [] },
  { name: "POKé BALLS", frame: 3, items: [] },
  { name: "TMs & HMs", frame: 4, items: [] },
  { name: "BERRIES", frame: 5, items: [] },
  { name: "KEY ITEMS", frame: 2, items: [] },
];
