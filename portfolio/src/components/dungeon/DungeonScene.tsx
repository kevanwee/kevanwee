"use client";
import { useEffect, useRef, useState, type ReactNode } from "react";
import { motionPreference } from "@/lib/motion";
import type { OpenDungeon } from "dungeon-engine/dungeon";
import { DUNGEONS } from "./places";
import "./dungeon.css";

const FOREST_TEAM = ["eevee", "vaporeon", "jolteon", "flareon", "umbreon", "sylveon"];

export default function DungeonScene({ dungeon, team = FOREST_TEAM, paused = false, fill = false, fallback }: {
  dungeon: string; team?: string[]; paused?: boolean; fill?: boolean; fallback: ReactNode;
}) {
  const canvas = useRef<HTMLCanvasElement>(null), engine = useRef<OpenDungeon | null>(null), halted = useRef(paused);
  const [floor, setFloor] = useState(1), [status, setStatus] = useState(""), [failed, setFailed] = useState(false);
  const name = DUNGEONS.find((one) => one.id === dungeon)?.name ?? "", members = team.join();
  useEffect(() => {
    let closed = false;
    const motion = motionPreference(), wake = () => engine.current?.wake();
    motion.addEventListener("change", wake);
    setFailed(false);
    import("dungeon-engine/dungeon")
      .then(({ openDungeon }) => openDungeon(canvas.current!, {
        base: "/dungeon/", dungeon, team: members.split(","), still: () => motion.matches,
        onFloor: setFloor, onGreet: (who) => setStatus(`${who} is happy to see you.`),
      }))
      .then((opened) => { if (closed) opened.dispose(); else { engine.current = opened; opened.pause(halted.current); } })
      .catch(() => { if (!closed) setFailed(true); });
    return () => { closed = true; motion.removeEventListener("change", wake); engine.current?.dispose(); engine.current = null; };
  }, [dungeon, members]);
  useEffect(() => { halted.current = paused; engine.current?.pause(paused); }, [paused]);
  if (failed) return fallback;
  return (
    <figure className={fill ? "dungeon dungeon-fill" : "dungeon"} aria-label={`Pokémon exploring ${name}`}>
      <canvas ref={canvas} role="img" aria-label={`${name}, floor ${floor}. Pokémon explore and battle wild Pokémon.`} />
      <figcaption className="dungeon-hud"><b>{name}</b> Floor {floor}</figcaption>
      <span className="sr-only" role="status">{status}</span>
    </figure>
  );
}
