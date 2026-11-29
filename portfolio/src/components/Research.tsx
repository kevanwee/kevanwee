import { research, researchSelf, type ResearchEntry } from "@/data";

const STATUS_STYLE: Record<ResearchEntry["status"], string> = {
  Published: "border-sage-200 bg-sage-50 text-sage-700",
  Preprint: "border-amber-200 bg-amber-50 text-amber-700",
};

function Authors({ authors }: { authors: string[] }) {
  return <>{authors.map((name, i) => <span key={name}>
    {i > 0 && ", "}
    {name === researchSelf ? <strong className="font-semibold text-warm-800">{name}</strong> : name}
  </span>)}</>;
}

function Entry({ entry }: { entry: ResearchEntry }) {
  const title = entry.url
    ? <a href={entry.url} target="_blank" rel="noopener noreferrer" className="card-link">{entry.title}</a>
    : entry.title;
  return (
    <li className="group relative border-b border-cream-200 py-5 first:pt-0 last:border-0 last:pb-0">
      <h4 className="text-[15px] font-semibold leading-snug text-warm-800 transition-colors group-hover:text-sage-700">{title}</h4>
      <p className="mt-1.5 text-xs leading-relaxed text-warm-500">
        {entry.authors.length > 0 && <><Authors authors={entry.authors} />{" · "}</>}
        <em>{entry.venue}</em>
      </p>
      <p className="mt-2 flex flex-wrap items-center gap-2 text-xs text-warm-500">
        <span className={`rounded-full border px-2 py-0.5 text-[11px] font-semibold ${STATUS_STYLE[entry.status]}`}>{entry.status}</span>
        {entry.note && <span>{entry.note}</span>}
      </p>
    </li>
  );
}

export default function Research() {
  return (
    <section
      id="research"
      data-overworld-surface="research-divider"
      data-overworld-kind="divider"
      className="mb-24 scroll-mt-24 border-t border-cream-200 pt-24 lg:mb-36"
      aria-label="Research"
    >
      <div>
        <h2 className="mb-3 font-serif text-3xl font-bold text-warm-900">Research</h2>
        <p className="mb-10 text-xs font-semibold uppercase tracking-widest text-warm-300">{research.tagline}</p>

        <h3 className="mb-4 text-[11px] font-semibold uppercase tracking-[0.2em] text-amber-700">Publications</h3>
        <ol className="mb-10">
          {research.publications.map(entry => <Entry key={entry.title} entry={entry} />)}
        </ol>

        <h3 className="mb-4 text-[11px] font-semibold uppercase tracking-[0.2em] text-amber-700">Contributions</h3>
        <ul>
          {research.contributions.map(entry => <Entry key={entry.title} entry={entry} />)}
        </ul>
      </div>
    </section>
  );
}
