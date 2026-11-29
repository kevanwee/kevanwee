"use client";

import { useMemo, useState } from "react";
import { featuredProjects, featuredProjectTitles, otherProjects, projectGroups, type ProjectCategory, type ProjectVideo } from "@/data";
import Skills from "@/components/Skills";
import BartCaseStudyModal from "@/components/BartCaseStudyModal";
import GitHubStars from "@/components/GitHubStars";
import ContributionGarden from "@/components/ContributionGarden";
import MessageLog from "@/components/MessageLog";
import WeatherForecast from "@/components/WeatherForecast";
import { useProjectPreview } from "@/components/ProjectPreview";

function skillRank(title: string) {
  const order = ["Legal engineering workflow", "sg-legalresearch-skill", "legal-extraction-skill", "Singapore clause drafting", "PDPA assessment", "sg-deadline"];
  const rank = order.indexOf(title);
  return rank < 0 ? order.length : rank;
}

/** The project's main link. Its title anchor stretches over the whole card, so a click anywhere on the
 *  card opens it; icon links and buttons sit above the stretch so they still act on their own. */
function primaryLink(project: { github: string | null; external: string | null }) { return project.github ?? project.external; }

function CardTitleLink({ title, href }: { title: string; href: string | null }) {
  if (!href) return <>{title}</>;
  return <a href={href} target="_blank" rel="noopener noreferrer" className="card-link">{title}</a>;
}

function featuredGroup(id: string): ProjectCategory { return id === "scrum" || id === "scrum-skill" ? "process" : "legal"; }

/** One shape for both project lists, so featured and listed projects are chosen by title alone. */
type Project = {
  key: string; title: string; summary: string; tags: string[]; category: ProjectCategory;
  github: string | null; external: string | null; preview?: ProjectVideo;
  isPrivate?: boolean; wip?: boolean; hasCaseStudy?: boolean; showGithubStars?: boolean;
};
const slug = (title: string) => title.toLowerCase().replace(/[^a-z0-9]+/g, "-").replace(/^-|-$/g, "");
const ALL_PROJECTS: Project[] = [
  ...featuredProjects.map(p => ({ ...p, key: p.id, category: featuredGroup(p.id) })),
  ...otherProjects.map(p => ({ ...p, key: slug(p.title) })),
];
const FEATURED = featuredProjectTitles.map(title => {
  const project = ALL_PROJECTS.find(p => p.title === title);
  if (!project) throw new Error(`Featured project "${title}" is not in the project data`);
  return project;
});
const GROUP_ORDER = projectGroups.map(g => g.id);
/** Everything not featured: in section order, former featured cards first, then the skill ranking. */
const LISTED = ALL_PROJECTS.map((p, index) => ({ p, index })).filter(({ p }) => !FEATURED.includes(p))
  .sort((a, b) => GROUP_ORDER.indexOf(a.p.category) - GROUP_ORDER.indexOf(b.p.category)
    || Number(a.index >= featuredProjects.length) - Number(b.index >= featuredProjects.length)
    || skillRank(a.p.title) - skillRank(b.p.title) || a.index - b.index)
  .map(({ p }) => p);
/** Tiles shown before "Show all" (three rows of two). */
const COLLAPSED_ROWS = 6;
type Bind = ReturnType<typeof useProjectPreview>["bind"];

function FeaturedRow({ bind, onCaseStudy }: { bind: Bind; onCaseStudy: () => void }) {
  return (
    <div className="mb-10">
      <div className="mb-3 flex items-baseline justify-between">
        <h3 className="text-[11px] font-semibold uppercase tracking-[0.2em] text-amber-700">Featured</h3>
        <span className="text-xs text-warm-400">{FEATURED.length} of {ALL_PROJECTS.length}</span>
      </div>
      <ul className="grid grid-cols-1 gap-4 sm:grid-cols-3">
        {FEATURED.map(project => (
          <li key={project.key}
            data-overworld-surface={`project-${project.key}`}
            data-overworld-kind="featured"
            className={`featured-tile group relative flex min-w-0 flex-col overflow-hidden rounded-2xl border border-cream-200 bg-white transition-all duration-300 ease-out hover:-translate-y-0.5 hover:border-sage-200 hover:shadow-lg hover:shadow-sage-100/60 ${project.hasCaseStudy ? "cursor-pointer" : ""}`}
            onClick={project.hasCaseStudy ? onCaseStudy : undefined}
            {...bind(project.title, project.preview)}>
            {project.preview && (
              // eslint-disable-next-line @next/next/no-img-element
              <img src={project.preview.poster} alt="" loading="lazy" className="aspect-[16/10] w-full border-b border-cream-200 bg-cream-100 object-cover object-top" />
            )}
            <div className="flex flex-1 flex-col p-4">
              <h4 className="mb-1 flex flex-wrap items-center gap-x-2 gap-y-1 text-sm font-semibold text-warm-800 transition-colors group-hover:text-sage-700">
                <CardTitleLink title={project.title} href={project.hasCaseStudy ? null : primaryLink(project)} />
                {project.isPrivate && <span className="rounded-sm border border-warm-200 px-1.5 py-0.5 font-mono text-[10px] font-normal text-warm-400">private</span>}
              </h4>
              <p className="text-xs leading-relaxed text-warm-500">{project.summary}</p>
              <div className="relative z-10 mt-auto flex flex-wrap items-center gap-2 pt-4">
                {project.hasCaseStudy && (
                  <button onClick={e => { e.stopPropagation(); onCaseStudy(); }} aria-label="View BART case study"
                    className="inline-flex items-center gap-1.5 rounded-full border border-sage-200 bg-sage-50 px-3 py-1 text-[11px] font-semibold uppercase tracking-[0.15em] text-sage-600 transition-colors hover:border-sage-300 hover:bg-sage-100">
                    Details
                  </button>
                )}
                {project.showGithubStars && project.github
                  ? <GitHubStars href={project.github} title={project.title} />
                  : <ProjectLinks project={project} />}
              </div>
            </div>
          </li>
        ))}
      </ul>
    </div>
  );
}

function ProjectLinks({ project }: { project: Project }) {
  return <span className="relative z-10 inline-flex items-center gap-2">
    {project.github && <a href={project.github} target="_blank" rel="noopener noreferrer" aria-label={`${project.title} on GitHub`} onClick={e => e.stopPropagation()} className="text-warm-400 transition-colors hover:text-warm-800"><GitHubIcon /></a>}
    {project.external && <a href={project.external} target="_blank" rel="noopener noreferrer" aria-label={`${project.title} external link`} onClick={e => e.stopPropagation()} className="text-warm-400 transition-colors hover:text-warm-800"><ExternalIcon /></a>}
  </span>;
}

function ProjectList({ bind }: { bind: Bind }) {
  const [filter, setFilter] = useState<ProjectCategory | "all">("all");
  const [expanded, setExpanded] = useState(false);
  const rows = useMemo(() => LISTED.filter(p => filter === "all" || p.category === filter), [filter]);
  const shown = expanded ? rows : rows.slice(0, COLLAPSED_ROWS);
  const chips: { id: ProjectCategory | "all"; label: string; count: number }[] = [
    { id: "all", label: "All", count: LISTED.length },
    ...projectGroups.map(g => ({ id: g.id, label: g.title, count: LISTED.filter(p => p.category === g.id).length })).filter(c => c.count),
  ];
  return (
    <section data-overworld-surface="more-projects" data-overworld-kind="project-list" aria-labelledby="more-projects-heading"
      className="rounded-2xl border border-cream-200 bg-white p-4 sm:p-5">
      <div className="mb-3 flex flex-wrap items-center justify-between gap-3">
        <h3 id="more-projects-heading" className="text-sm font-semibold text-warm-800">More projects</h3>
        <div role="group" aria-label="Filter projects" className="flex flex-wrap gap-1.5">
          {chips.map(chip => (
            <button key={chip.id} type="button" aria-pressed={filter === chip.id}
              onClick={() => { setFilter(chip.id); setExpanded(false); }}
              data-group={chip.id} className="project-chip rounded-full border px-2.5 py-1 text-[11px] transition-colors">
              {chip.label} <span className="tabular-nums opacity-60">{chip.count}</span>
            </button>
          ))}
        </div>
      </div>
      {/* Keyed by filter and expansion, so tiles stagger in again whenever the set changes. */}
      {/* Row gaps leave headroom for residents standing on the tiles (data-overworld-surface). */}
      <ul key={`${filter}-${expanded}`} className="grid grid-cols-1 gap-x-2.5 gap-y-9 pt-6 sm:grid-cols-2">
        {shown.map((project, i) => (
          <li key={project.key} data-group={project.category}
            data-overworld-surface={`other-project-${LISTED.indexOf(project)}`} data-overworld-kind="other-project"
            style={{ ["--i" as string]: expanded ? Math.max(0, i - COLLAPSED_ROWS) : i }}
            className="project-tile group relative flex min-w-0 flex-col rounded-xl border border-cream-200 bg-cream-50/40 p-3.5 transition-all duration-200 hover:-translate-y-0.5 hover:border-sage-200 hover:bg-white hover:shadow-md hover:shadow-sage-100/50"
            {...bind(project.title, project.preview)}>
            <span className="flex min-w-0 flex-wrap items-center gap-1.5 text-[13px] font-semibold text-warm-800 transition-colors group-hover:text-sage-700">
              <CardTitleLink title={project.title} href={primaryLink(project)} />
              {project.isPrivate && <span className="rounded-sm border border-warm-200 px-1 font-mono text-[9px] font-normal text-warm-400">private</span>}
              {project.wip && <span className="rounded-sm border border-amber-200 bg-amber-50 px-1 font-mono text-[9px] font-normal text-amber-700">wip</span>}
              {project.preview && <span className="project-preview-badge">▶</span>}
            </span>
            <span className="project-tile-summary mt-1 text-xs leading-relaxed text-warm-500" title={project.summary}>{project.summary}</span>
            <span className="mt-auto flex items-center justify-between gap-2 pt-2.5">
              <span className="rounded-sm bg-cream-100 px-1.5 py-0.5 text-[10px] font-semibold uppercase tracking-wider text-warm-500">{project.tags[0]}</span>
              <ProjectLinks project={project} />
            </span>
          </li>
        ))}
      </ul>
      {rows.length > COLLAPSED_ROWS && (
        <button type="button" aria-expanded={expanded} onClick={() => setExpanded(e => !e)}
          className="mt-3 w-full rounded-xl border border-cream-200 py-2 text-xs font-semibold text-sage-700 transition-colors hover:border-sage-200 hover:bg-sage-50">
          {expanded ? "Show fewer" : `Show all ${rows.length}`}
        </button>
      )}
    </section>
  );
}

export default function Projects() {
  const [showBart, setShowBart] = useState(false);
  const { bind, panel } = useProjectPreview();
  return (
    <section
      id="projects"
      data-overworld-surface="projects-divider"
      data-overworld-kind="divider"
      className="mb-24 scroll-mt-24 border-t border-cream-200 pt-24 lg:mb-36"
      aria-label="Projects"
    >
      <div>
        <h2 className="mb-3 font-serif text-3xl font-bold text-warm-900">
          Projects
        </h2>
        <p className="mb-8 text-xs font-semibold uppercase tracking-widest text-warm-300">
          LegalTech · Legal AI · LegalOps
        </p>

        {/* Contributions, under the heading */}
        <div className="mb-12">
          <ContributionGarden />
        </div>

        <FeaturedRow bind={bind} onCaseStudy={() => setShowBart(true)} />
        <ProjectList bind={bind} />
        <div className="mt-6"><MessageLog /></div>
        {panel}
        {showBart && <BartCaseStudyModal onClose={() => setShowBart(false)} />}

        {/* Castform's forecast, above the skills card */}
        <div className="mt-16">
          <WeatherForecast />
        </div>

        <Skills />
      </div>
    </section>
  );
}

function GitHubIcon() {
  return (
    <svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 24 24" fill="currentColor" className="h-4 w-4" aria-hidden="true">
      <path d="M12 .297c-6.63 0-12 5.373-12 12 0 5.303 3.438 9.8 8.205 11.385.6.113.82-.258.82-.577 0-.285-.01-1.04-.015-2.04-3.338.724-4.042-1.61-4.042-1.61C4.422 18.07 3.633 17.7 3.633 17.7c-1.087-.744.084-.729.084-.729 1.205.084 1.838 1.236 1.838 1.236 1.07 1.835 2.809 1.305 3.495.998.108-.776.417-1.305.76-1.605-2.665-.3-5.466-1.332-5.466-5.93 0-1.31.465-2.38 1.235-3.22-.135-.303-.54-1.523.105-3.176 0 0 1.005-.322 3.3 1.23.96-.267 1.98-.399 3-.405 1.02.006 2.04.138 3 .405 2.28-1.552 3.285-1.23 3.285-1.23.645 1.653.24 2.873.12 3.176.765.84 1.23 1.91 1.23 3.22 0 4.61-2.805 5.625-5.475 5.92.42.36.81 1.096.81 2.22 0 1.606-.015 2.896-.015 3.286 0 .315.21.69.825.57C20.565 22.092 24 17.592 24 12.297c0-6.627-5.373-12-12-12" />
    </svg>
  );
}

function ExternalIcon() {
  return (
    <svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 24 24" fill="none" stroke="currentColor" strokeWidth={1.5} strokeLinecap="round" strokeLinejoin="round" className="h-4 w-4" aria-hidden="true">
      <path d="M18 13v6a2 2 0 01-2 2H5a2 2 0 01-2-2V8a2 2 0 012-2h6" />
      <polyline points="15 3 21 3 21 9" />
      <line x1="10" y1="14" x2="21" y2="3" />
    </svg>
  );
}
