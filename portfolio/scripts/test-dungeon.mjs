// The dungeon's rules, without a browser: every picture exists, nobody walks through anybody, everyone gets about and leaves by the stairs.
import assert from "node:assert/strict";
import fs from "node:fs";
import os from "node:os";
import path from "node:path";
import { pathToFileURL } from "node:url";
import ts from "typescript";

const source = "src/components/dungeon/engine/", built = fs.mkdtempSync(path.join(os.tmpdir(), "dungeon-"));
for (const file of fs.readdirSync(source)) {
  const { outputText } = ts.transpileModule(fs.readFileSync(source + file, "utf8"), { compilerOptions: { target: ts.ScriptTarget.ES2022, module: ts.ModuleKind.ES2022 } });
  fs.writeFileSync(path.join(built, file.replace(".ts", ".mjs")), outputText.replace(/from '(\.\/\w+)'/g, "from '$1.mjs'"));
}
const load = (name) => import(pathToFileURL(path.join(built, name + ".mjs")).href);
const { Crew } = await load("crew"), { generateFloor, tileAt, TILE } = await load("floor");
fs.rmSync(built, { recursive: true });

const root = "public/dungeon/", { wild, ...world } = JSON.parse(fs.readFileSync(root + "world.json", "utf8"));
const pictures = [...[...world.sprites, ...Object.values(wild).flat()].flatMap(({ animations }) => Object.values(animations)), ...Object.values(world.moves.effects), ...Object.values(world.dungeons.tilesets)];
for (const file of [...pictures.map(({ file }) => file), world.dungeons.stairs, world.dungeons.trap]) assert.ok(fs.existsSync(root + file), `missing ${file}`);

const SPELLS = ["working", "editing", "reading", "editing", "running", "working", "editing"], STEP = 50, NEAREST = 0.75 * TILE;
const TEAMS = { tinywoods: ["eevee", "vaporeon", "jolteon", "flareon", "umbreon", "sylveon"], mtblaze: ["eevee", "vaporeon", "jolteon", "flareon", "umbreon", "sylveon"], frostyforest: ["psyduck", "diancie", "umbreon"] };
let battles = 0, rooms = 0, visits = 0;
for (const dungeon of world.dungeons.dungeons) for (let seed = 1; seed <= 12; seed++) {
  const where = `${dungeon.id} seed ${seed}`, team = TEAMS[dungeon.id], floor = generateFloor(seed, "small"), crew = new Crew(floor, dungeon.pools, world, wild[dungeon.id]);
  const seen = new Map(team.map((id) => [id, new Set()]));
  const send = (activity) => crew.sync(team.map((id, n) => ({ species: world.sprites.find((one) => one.id === id), uncertain: false, helpers: 0, agent: { id, activity: activity(n), attention: "none", outcome: "", started: 0, errors: 0 } })));
  const run = (milliseconds) => {
    for (let time = 0; time < milliseconds; time += STEP) {
      crew.step(STEP);
      const members = [...crew.members.values()], everyone = [...members, ...crew.foes];
      everyone.forEach((one, n) => { for (const other of everyone.slice(n + 1)) { const gap = Math.hypot(one.p.x - other.p.x, one.p.y - other.p.y); assert.ok(gap >= NEAREST, `${where}: ${one.id} and ${other.id} are ${gap.toFixed(1)} px apart`); } });
      for (const member of members) {
        if (member.play) battles++;
        const room = floor.rooms.findIndex(({ x, y, w, h }) => member.tile.x >= x && member.tile.x < x + w && member.tile.y >= y && member.tile.y < y + h);
        if (room >= 0) seen.get(member.id).add(room);
        assert.notEqual(tileAt(floor, member.tile.x, member.tile.y), 0, `${where}: ${member.id} walked into a wall`);
      }
    }
  };
  for (let round = 0; round < 8; round++) { send((n) => SPELLS[(n * 2 + round) % SPELLS.length]); run(8000); }
  send(() => "idle"); run(40000);
  assert.equal(crew.members.size, 0, `${where}: ${[...crew.members.keys()]} never left`);
  for (const set of seen.values()) { rooms += set.size; visits++; }
}
assert.ok(rooms / visits >= 3, "Pokémon hardly explore"); assert.ok(battles > 0, "nobody battled");
console.log(`Dungeons passed: ${pictures.length} pictures, ${visits} visits, ${(rooms / visits).toFixed(1)} rooms each, nobody closer than ${NEAREST} px.`);
