/** The project lists, shared by the Projects section and the Pokemon that live on its cards. */
import { featuredProjects, featuredProjectTitles, otherProjects, projectGroups, type ProjectCategory, type ProjectVideo } from "@/data";
import cardResidents from "@/data/card-residents.json";
import { GROUND_SPECIES, PAIRS, pickCardResidents } from "@/lib/pokemon-overworld";

function skillRank(title: string) {
  const order = ["Legal engineering workflow", "sg-legalresearch-skill", "legal-extraction-skill", "word-redline", "tabular-review", "Singapore clause drafting", "PDPA assessment", "sg-deadline"];
  const rank = order.indexOf(title);
  return rank < 0 ? order.length : rank;
}

function featuredGroup(id: string): ProjectCategory { return id === "scrum" || id === "scrum-skill" ? "process" : "legal"; }

/** One shape for both project lists, so featured and listed projects are chosen by title alone. */
export type Project = {
  key: string; title: string; summary: string; tags: string[]; category: ProjectCategory;
  github: string | null; external: string | null; preview?: ProjectVideo;
  isPrivate?: boolean; wip?: boolean; hasCaseStudy?: boolean; showGithubStars?: boolean;
};
const slug = (title: string) => title.toLowerCase().replace(/[^a-z0-9]+/g, "-").replace(/^-|-$/g, "");
export const ALL_PROJECTS: Project[] = [
  ...featuredProjects.map(p => ({ ...p, key: p.id, category: featuredGroup(p.id) })),
  ...otherProjects.map(p => ({ ...p, key: slug(p.title) })),
];
export const FEATURED = featuredProjectTitles.map(title => {
  const project = ALL_PROJECTS.find(p => p.title === title);
  if (!project) throw new Error(`Featured project "${title}" is not in the project data`);
  return project;
});
const GROUP_ORDER = projectGroups.map(g => g.id);
/** Everything not featured: in section order, former featured cards first, then the skill ranking. */
export const LISTED = ALL_PROJECTS.map((p, index) => ({ p, index })).filter(({ p }) => !FEATURED.includes(p))
  .sort((a, b) => GROUP_ORDER.indexOf(a.p.category) - GROUP_ORDER.indexOf(b.p.category)
    || Number(a.index >= featuredProjects.length) - Number(b.index >= featuredProjects.length)
    || skillRank(a.p.title) - skillRank(b.p.title) || a.index - b.index)
  .map(({ p }) => p);

/** Each listed card's overworld surface id. Not a hop tile: its resident stays on its own card. */
export const cardSurface = (project: Project) => `card-${project.key}`;
/** Cards shown before "Show all" (three rows of two). */
export const COLLAPSED_ROWS = 6;
/** This visit's card residents: a random, sparse draw over every listed card, including collapsed ones.
 *  The owner's roster (single ground species) is favoured over the PMD cast; species already roaming are
 *  excluded (rules: pickCardResidents; cast: scripts/export-card-residents.py). */
const FAVOURITES = GROUND_SPECIES.filter(s => !PAIRS.flat().includes(s));
export const chooseCardResidents = (exclude: ReadonlySet<string>, random = Math.random) =>
  pickCardResidents(LISTED.map(p => ({ surface: cardSurface(p), group: p.category })), cardResidents.pool, COLLAPSED_ROWS,
    random, FAVOURITES, exclude);
