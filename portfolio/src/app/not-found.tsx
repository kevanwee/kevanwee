import Link from "next/link";
import LostCave from "@/components/LostCave";
import DungeonScene from "@/components/dungeon/DungeonScene";
import "@/components/rrt-window.css";

const LOST = ["psyduck", "diancie", "umbreon"];

export default function NotFound() {
  return (
    <main className="min-h-screen">
      <DungeonScene dungeon="frostyforest" team={LOST} fill fallback={<LostCave />} />
      <div className="rrt-window dungeon-lost">
        <h1 className="rrt-title">Looks like we&apos;re lost <span>404</span></h1>
        <p>This page is not on the map. Psyduck is looking for the stairs too.</p>
        <Link href="/" className="dungeon-door">Back home</Link>
      </div>
    </main>
  );
}
