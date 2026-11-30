import { ImageResponse } from "next/og";
import { readFile } from "node:fs/promises";
import path from "node:path";
import teamBases from "@/data/team-bases.json";

export const alt = "Kevan Wee — LegalTech Consultant";
export const size = { width: 1200, height: 630 };
export const contentType = "image/png";
/* Drawn per request, so each fetch shows a random team base and partner. Link previews are cached by
   each app (Telegram, LinkedIn, Slack...), so a given app keeps the one it fetched until it refreshes.
   The images it reads are bundled with this route by next.config.ts (outputFileTracingIncludes). */
export const dynamic = "force-dynamic";

// Not traced by the bundler (it would match the whole project); next.config.ts lists the files this route needs.
const read = (...segments: string[]) => readFile(path.join(/* turbopackIgnore: true */ process.cwd(), ...segments));
const pngDataUri = async (...segments: string[]) => `data:image/png;base64,${(await read(...segments)).toString("base64")}`;

// Mirrors the PokeballRow order on the site.
const POKEBALLS = ["cherish-ball", "quick-ball", "luxury-ball", "beast-ball", "fast-ball", "premier-ball"];
type Species = keyof typeof teamBases.bases;
const SPECIES = Object.keys(teamBases.bases) as Species[];
const pickOne = <T,>(items: readonly T[]) => items[Math.floor(Math.random() * items.length)];
/** The yard still is the walk crop doubled (scripts/export-team-bases.py og_stills); the partner stands on the path. */
const { x0: CX, y0: CY, cols, rows, cell } = teamBases.bases.pikachu.walk;  // every base shares the yard crop
const CW = cols * cell, CH = rows * cell;
const PARTNER_AT = { x: 276, y: 306 };
const SCALE = 2, YARD = { width: CW * SCALE, height: CH * SCALE };

export default async function OpengraphImage() {
  const base = pickOne(SPECIES), partner = pickOne(SPECIES.filter(s => s !== base));
  const idle = teamBases.sprites[partner].Idle;
  const [playfairBold, playfairBoldItalic, interMedium, interSemiBold, yard, buddy, ...balls] = await Promise.all([
    read("src", "assets", "og", "PlayfairDisplay-Bold.ttf"),
    read("src", "assets", "og", "PlayfairDisplay-BoldItalic.ttf"),
    read("src", "assets", "og", "Inter-Medium.ttf"),
    read("src", "assets", "og", "Inter-SemiBold.ttf"),
    pngDataUri("src", "assets", "og", "bases", `${base}.png`),
    pngDataUri("src", "assets", "og", "partners", `${partner}.png`),
    ...POKEBALLS.map(b => pngDataUri("public", "pokeballs", `${b}.png`)),
  ]);
  const name = { fontFamily: "Playfair Display", fontWeight: 700, fontSize: 112, lineHeight: 1, letterSpacing: "-0.02em" } as const;

  return new ImageResponse(
    (
      <div style={{ width: "100%", height: "100%", display: "flex", alignItems: "center", backgroundColor: "#faf8f4", padding: "0 40px 0 76px",
        backgroundImage: "radial-gradient(700px at 20% 15%, rgba(132,169,140,0.10), transparent 70%)" }}>
        <div style={{ display: "flex", flexDirection: "column", flex: 1 }}>
          <div style={{ ...name, display: "flex", color: "#1a1512" }}>Kevan</div>
          <div style={{ display: "flex", alignItems: "flex-end", marginTop: 4 }}>
            <div style={{ ...name, display: "flex", fontStyle: "italic", color: "#3a6b59" }}>Wee</div>
            <div style={{ ...name, display: "flex", color: "#ddd4c8" }}>.</div>
          </div>
          <div style={{ display: "flex", marginTop: 38, fontFamily: "Inter", fontWeight: 600, fontSize: 24, letterSpacing: "0.24em", color: "#6e5f53" }}>
            LEGALTECH CONSULTANT
          </div>
          <div style={{ display: "flex", marginTop: 12, fontFamily: "Inter", fontWeight: 500, fontSize: 21, color: "#8a7d70", whiteSpace: "nowrap" }}>
            NewLaw Analyst, PwC | BSc (Computing &amp; Law)
          </div>
          <div style={{ display: "flex", alignItems: "center", gap: 24, marginTop: 38 }}>
            {balls.map((src, i) => (
              /* eslint-disable-next-line @next/next/no-img-element */
              <img key={i} src={src} alt="" width={40} height={40} />
            ))}
          </div>
        </div>
        <div style={{ display: "flex", position: "relative", width: YARD.width, height: YARD.height, borderRadius: 26, overflow: "hidden", border: "2px solid #ece4d6" }}>
          {/* eslint-disable-next-line @next/next/no-img-element */}
          <img src={yard} alt="" width={YARD.width} height={YARD.height} />
          {/* eslint-disable-next-line @next/next/no-img-element */}
          <img src={buddy} alt="" width={idle.w * SCALE} height={idle.h * SCALE}
            style={{ position: "absolute", left: (PARTNER_AT.x - CX) * SCALE - idle.w, top: (PARTNER_AT.y - CY - idle.bounds[0][3]) * SCALE }} />
        </div>
      </div>
    ),
    {
      ...size,
      fonts: [
        { name: "Playfair Display", data: playfairBold, weight: 700, style: "normal" },
        { name: "Playfair Display", data: playfairBoldItalic, weight: 700, style: "italic" },
        { name: "Inter", data: interMedium, weight: 500, style: "normal" },
        { name: "Inter", data: interSemiBold, weight: 600, style: "normal" },
      ],
    }
  );
}
