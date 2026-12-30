export const careerDocuments = [
  {
    id: "resume",
    available: true,
    label: "Resume",
    summary: "One-page overview",
    description: "A condensed, one-page overview of my experience and qualifications.",
    switchHint: "Select CV for my full academic and professional background.",
    href: "/resume.pdf",
    filename: "Kevan_Wee_Resume.pdf",
  },
  {
    id: "cv",
    available: true,
    label: "CV",
    summary: "Full background",
    description: "My full academic and professional background, including experience, projects, and qualifications.",
    switchHint: "Select Resume for a condensed, one-page overview.",
    href: "/cv.pdf",
    filename: "Kevan_Wee_CV.pdf",
  },
] as const;

export const personal = {
  name: "Kevan Wee",
  fullName: "Kevan Wee Jia Wei",
  title: "Computing & Law",
  institution: "Singapore Management University",
  description:
    "Building systems at the intersection of law and technology. Translating legal rules into intelligent, scalable software.",
  tagline: "LegalTech · LegalOps · Legal AI",
  email: "kevan.wee.2023@scis.smu.edu.sg",
  linkedin: "https://www.linkedin.com/in/kevanwee/",
  github: "https://github.com/kevanwee",
  instagram: "https://www.instagram.com/kwjw30/",
  funPortfolio: "https://kevanweeportfolio.vercel.app/",
};

export const aboutParagraphs = [
  "I am a LegalTech & transformation consultant, completing my BSc (Computing & Law) with a second major in Computing Studies (Cybersecurity) at Singapore Management University. I build tools that help legal teams turn manual, document-heavy work into structured, reliable systems.",
  "I've primarily worked on legal technology in BigLaw and in consulting for law firms and in-house legal teams. On the strictly legal side of things, my domain experience is concentrated in intellectual property and brand protection in e-commerce, handling cross-border IP enforcement and trademark and copyright escalations with global brand partners and teams across Legal, Operations, and Product. I currently contribute to Singapore's first open quantitative legal database at SMU's Centre for Digital Law, alongside DeFi security research with the School of Computing & Information Systems.",
  "I work between legal users, product teams, and AI systems: understanding how lawyers actually work, identifying where technology adds value, and turning legal requirements into working tools. That increasingly includes evaluating AI output against source material, testing it on real legal tasks, and feeding what breaks back to the people building the product.",
];

export const achievements = [
  "SMU Legal Innovation & Technology Hackathon 2025 – Ministry of Law Track Winner & Finalist",
  "DBS × SG Courts Hackathon for a Better World 2024 – Most Innovative",
  "RelativityOne Certified Professional",
  "Harvey Academy – Legal Engineering Certification",
  "Teaching Assistant – IS210 Business Process Analysis & Solutioning; IS212 Software Project Management; IS215 Digital Business: Technologies & Transformation",
];

export const education = {
  institution: "Singapore Management University",
  degree: "B.Sc. Computing & Law",
  secondMajor: "2nd Major in Computing Studies (Cybersecurity)",
  expected: "Aug 2023 – May 2027",
};

export interface EducationEntry {
  institution: string;
  logo: string;
  qualification: string;
  period: string;
  grade?: string;
  activities?: string[];
  leadership?: string[];
  achievements?: string[];
}

export const educationHistory: EducationEntry[] = [
  {
    institution: "Singapore Management University",
    logo: "/logos/smu.jpg",
    qualification: "Bachelor of Science (Computing & Law) · 2nd Major in Computing Studies (Cybersecurity)",
    period: "Aug 2023 – May 2027",
    grade: "GPA 3.62 / 4.00 · Magna Cum Laude",
    activities: [
      "SMU Bowling",
      "Teaching Assistant: IS210 Business Process Analysis & Solutioning",
      "Teaching Assistant: IS212 Software Project Management",
      "Teaching Assistant: IS215 Digital Business: Technologies & Transformation",
      "Research Assistant: DeFi Security",
      "Research Assistant: Legal NLP",
      "Student Assistant: Open House AY2026",
    ],
    achievements: [
      "DBS × SG Courts Hackathon for a Better World 2024 — Most Innovative",
      "SMU Legal Innovation & Technology Hackathon — Finalist and Track Winner (Ministry of Law, Legal Technology and Transformation Office)",
      "A&G YPHSL Writing Competition 2025",
    ],
  },
  {
    institution: "University of Tokyo (東京大学)",
    logo: "/logos/utokyo.svg",
    qualification: "Summer Exchange (GUC) · Law in Transnational East Asia",
    period: "July 2026",
    grade: "Grade: A",
  },
  {
    institution: "Dunman High School",
    logo: "/logos/dhs.jpg",
    qualification: "GCE A Levels · Science Stream (4H2 Physics, Further Mathematics, Mathematics, Economics)",
    period: "2019 – 2020",
    activities: [
      "Executive President of Dunman High School (2019–2020)",
      "Student Council (2019–2020)",
    ],
    achievements: [
      "Awarded the Harvard Prize Book (2021)",
      "First Runner-up, Lee Kuan Yew Futures Thinking And Scenario Planning Workshop",
      "First team to represent Dunman High School in the International Mathematical Modelling Competition (IMMC)",
      "Mentored Dunman High School's Flagship event, Leadership Symposium 2020",
      "Implemented cashless payment systems in the school canteen in collaboration with the School Management Committee",
      "Engaged the student body regularly and worked on various initiatives alongside relevant stakeholders in support of reinforcing school identity and bolstering student welfare",
      "Represented Dunman High School in ceremonial events",
    ],
  },
  {
    institution: "Dunman High School",
    logo: "/logos/dhs.jpg",
    qualification: "IP Programme",
    period: "2015 – 2018",
    activities: ["Infocomm Club (2015–2018)"],
    leadership: [
      "Infocomm Club Vice-Chairperson (2017–2018)",
      "Class Treasurer (2017)",
      "Class National Education Ambassador (2015–2016)",
    ],
    achievements: [
      "Bebras Computational Thinking Challenge — Gold Award (2018)",
      "National Software Competition — Bronze Award (2018)",
      "National Software Competition — Finalist (2017)",
      "[i.code] Best Presentation (2017)",
      "Bebras Computational Thinking Challenge — Bronze Award (2017)",
    ],
  },
];

export interface Experience {
  id: string;
  company: string;
  role: string;
  subtitle: string;
  period: string;
  type: string;
  url: string;
  bullets: string[];
  bulletTags?: ("tech" | "legal")[][];
  proSono?: boolean;
  logo?: string;
}

export const experiences: Experience[] = [
  {
    id: "pwc-newlaw",
    logo: "/logos/pwc.jpg",
    company: "PricewaterhouseCoopers LLP",
    role: "NewLaw Analyst",
    subtitle: "",
    period: "Oct 2026 – Present",
    type: "Full-time",
    url: "https://www.pwc.com/sg/",
    bullets: [
      "Delivering legal department transformation engagements across operating strategy, process optimisation and practice management, mapping business and functional requirements to technology and process recommendations.",
      "Driving the evaluation and implementation of legal technology solutions, including CLM and agentic AI platforms, for NewLaw engagements.",
    ],
    bulletTags: [
      ["tech", "legal"],
      ["tech", "legal"],
    ],
  },
  {
    id: "smu-cdl-solid",
    logo: "/logos/smu.jpg",
    company: "SMU Yong Pung How School of Law",
    role: "Undergraduate Researcher",
    subtitle: "Centre for Digital Law · Singapore Open Legal Informatics Database",
    period: "Jul 2026 – Present",
    type: "Part-time",
    url: "https://cdl.smu.edu.sg/",
    bullets: [
      "Contributing to Singapore's first open quantitative legal database, in collaboration with the Ministry of Law to enable data-driven legal research.[[official launch]](https://news.smu.edu.sg/news/2025/11/18/smu-build-open-legal-database-support-ministry-law)",
      "Extracting and verifying structured data from Singapore case law and statutes, with additional contributions to the project's data pipeline codebase.",
    ],
    bulletTags: [
      ["tech", "legal"],
      ["tech"],
    ],
  },
  {
    id: "smu-scis",
    logo: "/logos/smu.jpg",
    company: "SMU School of Computing & Information Systems",
    role: "Undergraduate Researcher",
    subtitle: "DeFi Security",
    period: "Jan 2026 – Present",
    type: "Part-time",
    url: "https://scis.smu.edu.sg/",
    bullets: [
      "Developed a systemic risk classification framework validated against 4,000+ vulnerability disclosures using an LLM-assisted extraction and classification pipeline, surfacing cross-component risk patterns relevant to security governance.",
      "Built ETL and NLP pipelines to structure and classify large volumes of unstructured disclosure data, enabling analysis of cross-component risk.",
    ],
    bulletTags: [
      ["tech"],
      ["tech"],
    ],
  },
  {
    id: "shopee",
    logo: "/logos/shopee.svg",
    company: "Shopee",
    role: "Regional Brand Protection Analyst (IPR)",
    subtitle: "Regional Brand Partnerships",
    period: "May 2026 – Aug 2026",
    type: "Internship",
    url: "https://shopee.com/",
    bullets: [
      "Managed 400+ e-commerce IPR enforcement cases across 10+ APAC and LATAM markets as direct point of contact for global brand partners, coordinating cross-border takedowns and resolving high-priority trademark and copyright escalations across Operations, Legal, and Product.",
      "Owned IPR volume and SLA tracking for priority brands across FMCG, Electronics, Beauty, and Fashion & Lifestyle via regional dashboards.",
      "Authored quarterly Brand Protection newsletter, consolidating regional IP enforcement updates and stakeholder inputs for external brand partners.",
    ],
    bulletTags: [
      ["legal"],
      ["tech", "legal"],
      ["legal"],
    ],
  },
  {
    id: "osborne",
    logo: "/logos/osborneclarke.png",
    company: "Osborne Clarke",
    role: "Legal Intern",
    subtitle: "Corporate, Technology, Media & Telecom",
    period: "Dec 2025 – Jan 2026",
    type: "Internship",
    url: "https://www.osborneclarke.com/",
    bullets: [
      "Advised on registered design protection and contractual IP ownership transfer, translating regulatory risk into governance recommendations.",
      "Analysed platform liability for marketplaces hosting third-party seller listings, covering IP infringement risk and product-compliance obligations.",
    ],
    bulletTags: [
      ["legal"],
      ["legal"],
    ],
  },
  {
    id: "pwc",
    logo: "/logos/pwc.jpg",
    company: "PricewaterhouseCoopers LLP",
    role: "NewLaw Intern",
    subtitle: "",
    period: "May 2025 – Aug 2025",
    type: "Internship",
    url: "https://www.pwc.com/sg/",
    bullets: [
      "Produced clause equivalency mappings adopted in live CLM implementations, standardising across 30 NDAs and Tax LOEs for client engagements and PwC's internal Tax practice.",
      "Analysed 3,000+ law-firm partnership and headcount records, producing insights on structural trends for strategy decks.",
      "Conducted cross-jurisdictional analysis of AI regulatory frameworks, translating legal requirements into operational constraints for APAC clients.",
    ],
    bulletTags: [
      ["tech", "legal"],
      ["tech"],
      ["tech", "legal"],
    ],
  },
  {
    id: "imda",
    logo: "/logos/imda.png",
    company: "Infocomm Media Development Authority",
    role: "Data Analyst",
    subtitle: "Group Legal",
    period: "May 2025 – Jun 2025",
    type: "Contract",
    url: "https://www.imda.gov.sg/",
    bullets: [
      "Presented workflow remediation findings to the General Counsel, drawn from Python ETL analysis of 1,500 contract review and clearance records across IMDA divisions to identify bottlenecks and handoff delays.",
      "Built a Python ETL/reporting pipeline (pandas, openpyxl, python-docx, PyYAML, OpenXML) to automate legal contract-clearance analytics and generate division-level Excel and Word reports.",
    ],
    bulletTags: [
      ["legal"],
      ["tech"],
    ],
  },
  {
    id: "smu-law",
    logo: "/logos/smu.jpg",
    company: "SMU Yong Pung How School of Law",
    role: "Research Assistant",
    subtitle: "Centre for Digital Law",
    period: "Dec 2024 – Aug 2025",
    type: "Part-time",
    url: "https://law.smu.edu.sg/",
    bullets: [
      "Built a 500-paper structured dataset on Legal NLP, reviewing proceedings of general NLP conferences (ROCLING, RANLP) and specialised legal NLP gatherings (Jurix, ICAIL, ISAIL).",
      "Conducted an in-depth literature review supporting the paper [\"NLP in the Legal Domain\"](https://arxiv.org/pdf/2302.12039).",
    ],
    bulletTags: [
      ["tech", "legal"],
      ["legal"],
    ],
  },
  {
    id: "cjc",
    logo: "/logos/state-courts.png",
    company: "State Courts · The Community Justice Centre",
    role: "Legal Technologist & OSLAS Volunteer",
    subtitle: "On-site Legal Advice Scheme",
    period: "Oct 2024 – Jan 2026",
    type: "Pro Bono",
    url: "https://www.judiciary.gov.sg/visit-us/state-courts",
    proSono: true,
    bullets: [
      "Evaluated Thomson Reuters CoCounsel for court user guidance and public-facing procedural use cases.",
      "Provided weekly on-site legal triage and intake assessment, routing court users to appropriate referral pathways.",
    ],
    bulletTags: [
      ["tech"],
      ["legal"],
    ],
  },
  {
    id: "rnt",
    logo: "/logos/rajah_tann_technologies_logo.jpg",
    company: "Rajah & Tann Technologies",
    role: "LegalTech Intern",
    subtitle: "",
    period: "Jun 2024 – Nov 2024",
    type: "Internship",
    url: "https://sg.rajahtannasia.com/",
    bullets: [
      "Presented technology deployment recommendations to the CEO and COO after owning the end-to-end PoC lifecycle for ZTNA, AI document management, and workflow automation products, including evaluation criteria and vendor assessments with practice-side stakeholders.",
      "Supported the forensics team's remote workflow infrastructure, including Linux server configuration for RDP access; built data preprocessing pipelines for eDiscovery and document production in ongoing legal cases.",
      "Represented the firm at the DBS x SG Courts Hackathon for a Better World 2024 and attained \"Most Innovative\".[[official release]](https://www.dbs.com/newsroom/Hackathon_for_a_Better_World_2024_winners_devise_innovative_solutions_that_strengthen_access_to_justice_and_fortify_community_trust)",
    ],
    bulletTags: [
      ["tech"],
      ["tech", "legal"],
      ["tech", "legal"],
    ],
  },
  {
    id: "tito",
    logo: "/logos/titoisaac.jpg",
    company: "Tito Isaac & Co LLP",
    role: "Legal Intern",
    subtitle: "Litigation & Dispute Resolution",
    period: "Apr 2023 – May 2023",
    type: "Internship",
    url: "https://www.titoisaaclaw.com/",
    bullets: [
      "Conducted legal research and assisted in litigation involving SOPA claims, drafted affidavits, and assisted in deputyship and family law proceedings.",
    ],
    bulletTags: [
      ["legal"],
    ],
  },
  {
    id: "dis",
    logo: "/logos/dis.jpg",
    company: "The Digital & Intelligence Service",
    role: "Senior Geospatial Mapper",
    subtitle: "Operations Specialist",
    period: "Jan 2021 – Apr 2023",
    type: "Full-time (NS)",
    url: "https://www.mindef.gov.sg/",
    bullets: [
      "Led geospatial intelligence operations across MINDEF/SAF and Whole-of-Government agencies, coordinating large-scale production workflows across upwards of 100 personnel and managing cross-agency stakeholder requirements.",
      "Evaluated and optimised HADR and Peace Support Operations procedures, redesigning map production workflows and coordinating unit-level output for large-scale operational readiness.",
      "Streamlined Imagery Support Group's manpower status reporting by building a unified tracking platform, reducing process fragmentation across the unit; headed unit administration, security, and NSF welfare.",
    ],
    bulletTags: [
      ["tech"],
      ["tech"],
      ["tech"],
    ],
  },
];

/** A short, muted launch video shown when the project card is hovered; made with /brag. */
export interface ProjectVideo {
  src: string;
  poster: string;
}

export interface FeaturedProject {
  id: string;
  title: string;
  /** One sentence for the project card; description holds the long form. */
  summary: string;
  description: string;
  tags: string[];
  github: string | null;
  external: string | null;
  isPrivate: boolean;
  collab: string | null;
  collabLogo?: string;
  hasCaseStudy?: boolean;
  role?: string;
  showGithubStars?: boolean;
  publications?: { label: string; url: string }[];
  preview?: ProjectVideo;
}

export type ProjectCategory = "legal" | "process" | "agents" | "other";

export interface OtherProject {
  category: ProjectCategory;
  title: string;
  summary: string;
  description: string;
  tags: string[];
  github: string | null;
  external: string | null;
  preview?: ProjectVideo;
  isPrivate?: boolean;
  /** Work in progress: shown with a "wip" badge on the card. */
  wip?: boolean;
}

export interface MediaAppearance {
  outlet: string;
  title: string;
  /** Excerpt shown in the card's hover preview. */
  description: string;
  date: string;
  url: string;
  type: "Profile" | "Interview" | "Article" | "Feature";
  /** Self-hosted preview image; contain keeps group photos and page captures intact. */
  image?: { src: string; alt: string; position?: string; fit?: "cover" | "contain" };
  logo?: { src: string; alt: string };
}

export const mediaAppearances: MediaAppearance[] = [
  {
    outlet: "Channel News Asia",
    title: "The Big Read: With AI doing the grunt work in law firms, where does this leave junior lawyers and fresh grads?",
    description:
      "Grunt work “trained important habits of reading closely, spotting fine distinctions, understanding how judges reason, and developing the instinct to verify rather than accept things at face value”.",
    date: "2026",
    url: "https://www.channelnewsasia.com/today/big-read/ai-junior-lawyers-job-relevance-new-skills-6005796",
    type: "Article",
    image: { src: "/media/cna-ai-junior-lawyers.webp", alt: "Kevan Wee outside the Yong Pung How School of Law", position: "62% 30%" },
  },
  {
    outlet: "SMU – School of Computing and Information Systems",
    title: "With AI doing the grunt work in law firms, where does this leave junior lawyers and fresh grads?",
    description:
      "While repetitive, AI-aided legal tasks can be dull, they build vital skills like careful reading, recognising nuances and verifying information. Future training should emphasise deep, critical thinking even as AI streamlines low-value work.",
    date: "2026",
    url: "https://computing.smu.edu.sg/news/2026/mar/23/ai-doing-grunt-work-law-firms-where-does-leave-junior-lawyers-and-fresh-grads",
    type: "Article",
    image: { src: "/media/smu-scis-ai-junior-lawyers.webp", alt: "Kevan Wee outside the Yong Pung How School of Law", position: "63% 20%" },
  },
  {
    outlet: "Singapore Management University",
    title: "Which SMU Tech Degree Is Right for You? What to Consider Before Choosing",
    description:
      "“SMU’s Computing & Law programme has shaped how I approach challenges, not simply as a developer or a law student, but as someone focused on building responsible, practical, and impactful solutions.”",
    date: "2024",
    url: "https://blog.smu.edu.sg/story/which-smu-tech-degree-consider-before-choosing",
    type: "Feature",
    image: { src: "/media/smu-which-tech-degree.webp", alt: "Kevan Wee by the sea, featured in SMU's Computing & Law programme story", position: "center 66%" },
  },
  {
    outlet: "SMU – School of Computing and Information Systems",
    title: "As the new semester approaches, it also marks the bittersweet end of internship with PwC Singapore for BSc (Computing and Law) student...",
    description: "",
    date: "2025",
    url: "https://www.instagram.com/p/DNR2Nr7P-Ni/",
    type: "Feature",
    image: { src: "/media/smu-pwc-instagram.webp", alt: "Kevan Wee at PwC Singapore, from SMU SCIS's internship post", fit: "contain" },
  },
  {
    outlet: "Rajah & Tann Asia",
    title: "Rajah & Tann wins Most Innovative award at the DBS x SG Courts Hackathon for a Better World 2024",
    description:
      "Associates from Rajah & Tann Singapore's TMT Practice and interns from Rajah & Tann Technologies, Kevan Wee among them, won the Most Innovative Award at the DBS Bank x SG Courts Hackathon for A Better World 2024.",
    date: "2024",
    url: "https://www.linkedin.com/posts/rajah-%26-tann_technology-digitaltransformation-legalclinic-activity-7259376381191479299-xrQx?utm_source=li_share&utm_content=feedcontent&utm_medium=g_dt_web&utm_campaign=copy",
    type: "Feature",
    image: { src: "/media/rajah-tann-hackathon.webp", alt: "Rajah & Tann team receiving the Most Innovative Award", position: "center 78%" },
  },
  {
    outlet: "SMU – School of Computing and Information Systems",
    title: "BSc (Computing and Law) student Kevan Wee's internship with Rajah & Tann Technologies...",
    description: "",
    date: "2024",
    url: "https://www.instagram.com/p/DB7tIbtTl3_/",
    type: "Feature",
    image: { src: "/media/smu-rtt-instagram.webp", alt: "Kevan Wee and colleagues at the DBS and SG Courts Hackathon awards, from SMU SCIS's post", fit: "contain" },
  },
  {
    outlet: "SMU – School of Computing and Information Systems",
    title: "The end of internship doesn't always mean the end of your time there. BSc (Computing and Law) student...",
    description: "",
    date: "2024",
    url: "https://www.instagram.com/p/C_cFPGryaLW/",
    type: "Feature",
    image: { src: "/media/smu-internship-instagram.webp", alt: "Rajah & Tann Technologies colleagues gathered around a table, from SMU SCIS's internship post", fit: "contain" },
  },
];

export const legalQuantsProfile: MediaAppearance = {
  outlet: "LegalQuants",
  title: "Kevan Wee on LegalQuants",
  description: "Final-Year BSc (Computing & Law) | Legal AI & Platform IP",
  date: "",
  url: "https://www.legalquants.com/lawyers/kevan-wee",
  type: "Profile",
  image: { src: "/media/legalquants-profile.webp", alt: "Preview of Kevan Wee's LegalQuants profile page, including his photo and About section", fit: "contain" },
  logo: { src: "/media/legalquants-logo.png", alt: "LegalQuants logo" },
};

export const featuredProjects: FeaturedProject[] = [
  {
    id: "somnoire",
    title: "Somnoire",
    summary: "Open-source skill stack that gives coding agents a legal method: it turns a rough request into a precise instruction, runs one of eighteen workflows, records every check and stops where a lawyer must decide.",
    role: "Creator",
    description:
      "A legal engineering stack for Claude Code, Codex, GitHub Copilot CLI and Cursor. It turns a rough request into a precise legal instruction, chooses one of eighteen workflows, calls specialist skills in the right order and records what was checked. Its marketplace also lists eighteen component plugins, from Singapore research and citation checking to Word redlines and court bundles. Sending, filing, signing and conceding always wait for a lawyer.",
    tags: ["Agent skills", "Legal AI", "Claude Code", "Codex", "Python"],
    github: "https://github.com/kevanwee/somnoire",
    external: "https://kevanwee.github.io/somnoire/",
    preview: { src: "/previews/somnoire.mp4", poster: "/previews/somnoire.jpg" },
    isPrivate: false,
    collab: null,
  },
  {
    id: "legalquants",
    title: "LegalQuants Plugins",
    summary: "Open-source plugins of reusable legal workflows for litigators and transactional lawyers, launched with ChatGPT Enterprise for Astra for Law; I reviewed and contributed to the citation-check and playbook skills.",
    role: "Contributor · Citation checking & playbooks",
    description:
      "Three open-source plugins for litigation, transactional work, and AI learning, published for OpenAI's ChatGPT Enterprise as part of the Astra for Law launch. Built by the LegalQuants community, they turn legal workflows such as citation checking, document review, and contract analysis into reusable skills. My contributions focused on the $cite-check and playbook skills.",
    tags: ["Legal AI", "Open Source", "ChatGPT", "LegalTech"],
    github: "https://github.com/LegalQuants/lq-plugin-oss",
    external: null,
    preview: { src: "/previews/lq-plugins.mp4", poster: "/previews/lq-plugins.jpg" },
    isPrivate: false,
    collab: null,
    showGithubStars: true,
    publications: [
      { label: "OpenAI announcement", url: "https://openai.com/index/astra-for-law/" },
      { label: "LegalQuants release", url: "https://www.legalquants.com/lqplugins" },
    ],
  },
  {
    id: "scrum-skill",
    title: "scrum-skill",
    summary: "Claude Code and Codex skill that takes a goal through repeated Sprints: agents plan and build it, different agents check it, and a human product owner stays accountable.",
    role: "Creator",
    description:
      "An orchestration layer for Claude Code and Codex. Give it a goal and it writes story cards, has the plan checked, assigns builders, and sends each finished story to a different agent that uses it and saves proof. Each retrospective changes how the next Sprint works, and Sprints end when the work is done, not on a date. Ships as a plugin for both hosts, with a skill that checks the records and puts them on one page.",
    tags: ["AI Agents", "Claude Code", "Codex", "Scrum", "Python"],
    github: "https://github.com/kevanwee/scrum-skill",
    external: "https://kevanwee.github.io/scrum-skill/",
    preview: { src: "/previews/scrum-skill-v3.mp4", poster: "/previews/scrum-skill-v3.jpg" },
    isPrivate: false,
    collab: null,
  },
  {
    id: "bart",
    title: "BART",
    summary: "Word add-in for lawyers that checks statutory citations against Singapore Statutes Online using hybrid BM25 and dense retrieval, built with Allen & Overy Shearman.",
    description:
      "Final Year Project in collaboration with Allen & Overy Shearman. A Microsoft Word add-in that scans and verifies statutory citations in legal documents against Singapore Statutes Online. Features hybrid retrieval (BM25 + Qwen3 dense embeddings, cross-encoder reranking via ChromaDB) and fuzzy act/section matching for version-accurate citation checking.",
    tags: ["Next.js", "Python", "FastAPI", "ChromaDB", "Office.js", "LegalTech"],
    github: null,
    external: null,
    preview: { src: "/previews/bart.mp4", poster: "/previews/bart.jpg" },
    isPrivate: true,
    collab: "Allen & Overy Shearman",
    collabLogo: "/logos/allenandoveryshearman.png",
    hasCaseStudy: true,
    role: "Team Lead · Scrum Master · Software Developer",
  },
  {
    id: "sal-citation-generator",
    title: "SAL Citation Generator",
    summary: "Next.js workspace for Singapore legal writers that formats SAL-style footnotes, looks up cases on eLitigation and keeps every citation in manuscript order.",
    description:
      "TypeScript citation generator for Singapore Academy of Law style guide materials. (WIP)",
    tags: ["TypeScript", "LegalTech", "Citation"],
    github: "https://github.com/kevanwee/sal-citation-generator",
    external: null,
    preview: { src: "/previews/sal-citation.mp4", poster: "/previews/sal-citation.jpg" },
    isPrivate: false,
    collab: null,
  },
  {
    id: "legalbenchmarks",
    title: "LegalBenchmarks.ai",
    summary: "Open-access community benchmark giving legal teams evidence on how AI tools perform at drafting, extraction and workflows; I sat on its Steering Committee until Mar 2026.",
    description:
      "An independent open-access benchmarking platform for legal AI tools built by the global legal community. Provides structured evaluation frameworks with 100+ assessment factors across contract drafting, information extraction, and legal workflows. Contributed as a Steering Committee member (until Mar 2026) alongside practitioners from Google, PayPal, Netflix, and Stripe.",
    tags: ["Legal AI", "Evaluation", "LegalTech", "Research"],
    github: null,
    external: "https://www.legalbenchmarks.ai/",
    isPrivate: false,
    collab: null,
  },
];

export const otherProjects: OtherProject[] = [
  {
    title: "Legal engineering workflow",
    category: "legal",
    summary: "Private three-layer platform and local Studio that takes a practice group's process from consultation to BPMN, matches each step to existing legal skills, builds the missing ones and runs matters with human sign-off gates.",
    description: "The private operational platform behind Legal Engineering Defined: a process modeller, compiler and runner (Layer 3), capability delivery and release (Layer 2) and Singapore legal methods (Layer 1), coordinated through a local Workflow Studio. Work in progress; the public guide describes it.",
    tags: ["Process design", "BPMN", "Agent skills"],
    github: null,
    external: "https://legal-engineering-defined.vercel.app/",
    isPrivate: true,
    wip: true,
    preview: { src: "/previews/legal-engineering-workflow.mp4", poster: "/previews/legal-engineering-workflow.jpg" },
  },
  {
    title: "pmd-agents",
    summary: "VS Code extension that shows your Codex and Claude Code sessions as Pokémon, which explore a mystery dungeon and stop with a ! when they need you.",
    category: "agents",
    description:
      "VS Code extension that shows your Codex and Claude Code sessions as Pokémon. They rest in any of 57 Friend Areas, walk into one of ten mystery dungeons when you prompt them, and stop with a ! when they need you.",
    tags: ["TypeScript", "VS Code", "AI Agents"],
    github: "https://github.com/kevanwee/pmd-agents",
    external: "https://kevanwee.github.io/pmd-agents/",
    preview: { src: "/previews/pmd-agents-v3.mp4", poster: "/previews/pmd-agents-v3.jpg" },
  },
  {
    title: "copycat",
    summary: "Copyright triage workspace for Singapore practitioners: deterministic text and image matching plus 13 evidence-backed legal questions, exported as a report for human review.",
    category: "legal",
    description:
      "Copyright infringement triage for Singapore law, with deterministic similarity scoring.",
    tags: ["Python", "NLP", "LegalTech", "IP Law"],
    github: "https://github.com/kevanwee/copycat",
    external: null,
  },
  {
    title: "bundlebuild",
    summary: "Python CLI and MCP server that builds court bundles from a YAML index, with merged PDFs, page stamps, a hyperlinked index and checks that catch missing exhibits before filing.",
    category: "legal",
    description:
      "Builds court bundles from a YAML index, with PDF merging, page numbering, bookmarks, and input checks.",
    tags: ["Python", "PDF", "LegalTech"],
    github: "https://github.com/kevanwee/bundlebuild",
    external: null,
  },
  {
    title: "playbook-as-code",
    summary: "Open YAML schema and Claude skill that turn a legal team's negotiation playbook into data, then review contracts against it to produce a memo and redline-ready changes.",
    category: "legal",
    description:
      "Structured contract negotiation playbooks with clause matching, review memos, and proposed amendments.",
    tags: ["Python", "YAML", "Contract Law"],
    github: "https://github.com/kevanwee/playbook-as-code",
    external: "https://kevanwee.github.io/playbook-as-code/",
  },
  {
    title: "crimewatch",
    summary: "Flask and Leaflet app that scrapes Singapore criminal judgments, scores the locations they mention and maps weighted crime hotspots for legal and policy research.",
    category: "legal",
    description:
      "Maps likely incident locations from Singapore criminal judgments using contextual extraction and weighted heatmaps.",
    tags: ["Python", "Flask", "Legal Data"],
    github: "https://github.com/kevanwee/crimewatch",
    external: null,
  },
  {
    title: "sightstone",
    summary: "Next.js platform using Llama 3.3 70B that helps legal teams compare clauses across many contracts and harmonise them into one unified negotiation playbook.",
    category: "legal",
    description:
      "Contract playbook harmonisation tool that identifies and reconciles conflicting clauses across multiple contract versions for M&A due diligence.",
    tags: ["Python", "NLP", "Contract Law"],
    github: "https://github.com/kevanwee/sightstone",
    external: null,
  },
  {
    title: "eliti scraper",
    summary: "BeautifulSoup scraper that collects reported Singapore Supreme Court judgments from eLitigation into structured data for statistical research on case trends.",
    category: "legal",
    description:
      "BeautifulSoup4 scraper extracting Singapore court case data from the eLitigation portal.",
    tags: ["Python", "BeautifulSoup", "Legal Data"],
    github: "https://github.com/kevanwee/elitiscraper",
    external: null,
    preview: { src: "/previews/elitiscraper-v2.mp4", poster: "/previews/elitiscraper-v2.jpg" },
  },
  {
    title: "sg statute scraper",
    summary: "Polite Python scraper of Singapore Statutes Online that exports every current Act and its provisions to CSV for legal researchers and NLP pipelines.",
    category: "legal",
    description:
      "Scraper for Singapore Statutes Online (sso.agc.gov.sg) extracting legislative text for NLP pipelines. (WIP)",
    tags: ["Python", "BeautifulSoup", "Legal Data"],
    github: "https://github.com/kevanwee/sgstatutescraper",
    external: null,
  },
  {
    title: "hansard scraper",
    summary: "Python scraper of Singapore Parliament's Hansard API that builds an incremental Excel index and full debate texts for legislative-history research.",
    category: "legal",
    description:
      "Parliamentary debate scraper extracting Singapore Hansard records for legislative history research. (WIP)",
    tags: ["Python", "BeautifulSoup", "Legal Data"],
    github: "https://github.com/kevanwee/hansardscraper",
    external: null,
    preview: { src: "/previews/hansardscraper-v2.mp4", poster: "/previews/hansardscraper-v2.jpg" },
  },
  {
    title: "tort rat",
    summary: "RAG Discord chatbot built on PostgresML and OpenAI that answers Singapore tort law questions from curated case summaries, made for SMU Law of Torts students.",
    category: "legal",
    description:
      "RAG-powered Discord chatbot for Singapore tort law using PostgresML and GPT-3.5 Turbo, deployed on AWS.",
    tags: ["Python", "RAG", "PostgresML", "AWS"],
    github: "https://github.com/kevanwee/tortrat",
    external: null,
  },
  {
    title: "sg-legal-corpus",
    summary: "Point-in-time corpus and MCP server that bring Singapore statutes, judgments, PDPC decisions and Hansard under one record shape with provenance; Hansard is live.",
    category: "legal",
    description: "Singapore legal sources as a point-in-time corpus, with provenance for each record.",
    tags: ["Python", "Legal data"],
    github: "https://github.com/kevanwee/sg-legal-corpus",
    external: null,
  },
  {
    title: "sg-deadline",
    summary: "Python library, CLI and MCP server that compute Singapore court and contract deadlines from rules as data, with a derivation trace lawyers and AI assistants can check.",
    category: "legal",
    description: "Deterministic Singapore deadline calculations, with an explicit rule and a derivation trace.",
    tags: ["Python", "Rules as data"],
    github: "https://github.com/kevanwee/sg-deadline",
    external: "https://kevanwee.github.io/sg-deadline/",
  },
  {
    title: "citecheck",
    summary: "Python CLI and Claude skill that audit every citation in a legal draft: extract it deterministically, confirm the authority exists, then check it supports the proposition.",
    category: "legal",
    description: "Checks that cited authorities exist and support the propositions they are used for.",
    tags: ["Python", "Citations"],
    github: "https://github.com/kevanwee/citecheck",
    external: null,
    preview: { src: "/previews/citecheck.mp4", poster: "/previews/citecheck.jpg" },
  },
  {
    title: "chronology",
    summary: "Python CLI and Claude skill that turn litigation chronologies into data with mandatory pincites, flagging date conflicts and evidential gaps hand-built tables miss.",
    category: "legal",
    description: "Litigation chronologies with source pincites, preserved provenance and evidential-gap checks.",
    tags: ["Python", "Litigation"],
    github: "https://github.com/kevanwee/chronology",
    external: "https://kevanwee.github.io/chronology/",
  },
  {
    title: "oblig-register",
    summary: "Python CLI and Claude skill that turn an executed contract into a dated obligations register with traced deadlines and .ics reminders, so notice windows are not missed.",
    category: "legal",
    description: "Turns executed contracts into dated obligations registers and calendar reminders.",
    tags: ["Python", "Contracts"],
    github: "https://github.com/kevanwee/oblig-register",
    external: "https://kevanwee.github.io/oblig-register/",
  },
  {
    title: "ipatlas",
    summary: "Python CLI that models cross-border IP protection as cited, versioned data, letting practitioners compare jurisdictions under the law in force at a chosen date.",
    category: "legal",
    description: "Cross-border intellectual property protection as cited, versioned data.",
    tags: ["Python", "IP law"],
    github: "https://github.com/kevanwee/ipatlas",
    external: null,
  },
  {
    title: "pdpcscraper",
    summary: "Python toolkit that scrapes PDPC Protection Obligation decisions into Excel and charts penalties and trends for data-protection practitioners.",
    category: "legal",
    description: "Structured PDPC Protection Obligation decisions, penalties and trends.",
    tags: ["Python", "Legal data"],
    github: "https://github.com/kevanwee/pdpcscraper",
    external: null,
    preview: { src: "/previews/pdpcscraper-v2.mp4", poster: "/previews/pdpcscraper-v2.jpg" },
  },
  {
    title: "sg-legalresearch-skill",
    summary: "Codex and Claude Code skill for Singapore lawyers that researches and cite-checks from primary authorities, recording versions, pinpoints, contrary authority and gaps.",
    category: "legal",
    description: "Singapore legal research and citation checking from primary sources, with evidence and version records.",
    tags: ["Agent skills", "Research"],
    github: "https://github.com/kevanwee/sg-legalresearch-skill",
    external: null,
    preview: { src: "/previews/sg-legalresearch-skill-v2.mp4", poster: "/previews/sg-legalresearch-skill-v2.jpg" },
  },
  {
    title: "legal-extraction-skill",
    summary: "Codex and Claude Code skill that extracts fields from legal documents with every value bound to its exact source span, so reviewers verify instead of re-reading.",
    category: "legal",
    description: "Extracts document fields with every value bound to its exact source text and checked span.",
    tags: ["Agent skills", "Extraction"],
    github: "https://github.com/kevanwee/legal-extraction-skill",
    external: null,
    preview: { src: "/previews/legal-extraction-skill.mp4", poster: "/previews/legal-extraction-skill.jpg" },
  },
  {
    title: "legal-eng-workbench",
    summary: "Python CLI and agent skill that turn a description of legal work into a process model, rehearse its approval and rejection paths, and release it as a reviewed, versioned skill.",
    category: "process",
    description: "Turns a description of legal work into a reviewed, versioned skill any agent host can run. A bundled compiler and runner enforce process state and human checkpoints, and release is blocked until a reviewer approves.",
    tags: ["Process design", "Agent skills"],
    github: "https://github.com/kevanwee/legal-eng-workbench",
    external: "https://kevanwee.github.io/legal-eng-workbench/",
  },
  {
    title: "Singapore clause drafting",
    summary: "Codex and Claude Code skill that drafts Singapore-law contract clauses from checked research, with a traceable drafting note and a precedent library of approved clauses.",
    category: "legal",
    description: "Drafts contract clauses under Singapore law from supplied research, and refuses any authority or pinpoint the research did not record. Approved clauses can be kept as precedents.",
    tags: ["Agent skills", "Drafting"],
    github: "https://github.com/kevanwee/sg-drafting-skill",
    external: null,
  },
  {
    title: "word-redline",
    summary: "Codex and Claude Code skill that writes tracked changes and comments in Word contracts, and accounts for every change in the other side's mark-up, tracked or not.",
    category: "legal",
    description: "Writes real tracked changes and comments in Word contracts, groups the other side's mark-up into positions with nothing left out, and finds changes made without tracking.",
    tags: ["Agent skills", "Contracts"],
    github: "https://github.com/kevanwee/word-redline",
    external: null,
    preview: { src: "/previews/word-redline.mp4", poster: "/previews/word-redline.jpg" },
  },
  {
    title: "tabular-review",
    summary: "Codex and Claude Code skill that asks many contracts the same questions and returns an Excel table, with a checked quotation behind every answer.",
    category: "legal",
    description: "Asks the same questions of every contract and writes the answers to an Excel table. Each answer links to its quotation and clause, and no table is written if a quotation is not in its document.",
    tags: ["Agent skills", "Contracts", "Python"],
    github: "https://github.com/kevanwee/tabular-review",
    external: null,
    preview: { src: "/previews/tabular-review.mp4", poster: "/previews/tabular-review.jpg" },
  },
  {
    title: "licence-diff",
    summary: "Python CLI that compares the IP rights in two versions of a licence, tying each change in territory, media, term or exclusivity to its exact source text for review.",
    category: "legal",
    description: "Compares contractual IP rights between two licence versions, with exact source evidence and an offline review page.",
    tags: ["Python", "IP law"],
    github: "https://github.com/kevanwee/licence-diff",
    external: null,
  },
  {
    title: "data-flow-diff",
    summary: "Python CLI that compares two data-processing manifests against a policy and flags privacy-relevant changes, such as new vendors, overseas transfers or longer retention.",
    category: "legal",
    description: "Detects privacy-relevant changes between processing manifests with deterministic policy checks and an offline review page.",
    tags: ["Python", "Privacy"],
    github: "https://github.com/kevanwee/data-flow-diff",
    external: null,
  },
  {
    title: "lease-plan-check",
    summary: "Python CLI that checks a lease's stated areas, frontage and access against a calibrated floor plan, and exports an annotated plan for property lawyers to review.",
    category: "legal",
    description: "Reconciles lease claims with calibrated premises geometry and exports annotated plans.",
    tags: ["Python", "Property"],
    github: "https://github.com/kevanwee/lease-plan-check",
    external: null,
  },
  {
    title: "legal-bom",
    summary: "Research code that records the legal documents behind an AI agent's purchase as a CycloneDX bill of materials, with hashed sources, evidenced dependencies and diffs.",
    category: "legal",
    description: "A legal bill of materials (LBOM) for AI agent transactions: the tool, data and results behind one worked example of a browser agent buying from an online merchant.",
    tags: ["Research", "Python"],
    github: "https://github.com/kevanwee/legal-bom",
    external: null,
  },
  {
    title: "PDPA assessment",
    summary: "Codex and Claude Code skill that assesses activities against Singapore's PDPA obligation by obligation, refusing any finding not tied to provision text actually retrieved.",
    category: "legal",
    description: "Assesses an activity obligation by obligation against retrieved provision text and recorded evidence. Public skill; legal conclusions require review.",
    tags: ["Agent skills", "Review"],
    github: "https://github.com/kevanwee/sg-pdpa-skill",
    external: null,
    preview: { src: "/previews/sg-pdpa-skill.mp4", poster: "/previews/sg-pdpa-skill.jpg" },
  },
  {"category": "legal", "title": "codeoflaw", "summary": "Python scraper and analysis pipeline that charts reported Singapore Supreme Court judgments by year, judge and catchword for empirical legal research.", "description": "statistical analysis on all reported sghc and sgca judgments", "tags": ["Project"], "github": "https://github.com/kevanwee/codeoflaw", "external": null},

  {"category": "legal", "title": "justicegap", "summary": "Leaflet map prototype showing how far Singapore residents are from courts, legal aid and CJCs by legal problem and travel time, to surface access-to-justice gaps.", "description": "how far people are from legal help, by location and legal problem", "tags": ["Project"], "github": "https://github.com/kevanwee/justicegap", "external": null},

  {"category": "legal", "title": "lex lynx", "summary": "Python tool that summarises case-law PDFs with OpenAI or a local Ollama model into Facts, Issues, Holding and Reasoning for faster case reading.", "description": "openai wrapper that summarizes case law", "tags": ["Project"], "github": "https://github.com/kevanwee/lexlynx", "external": null},

  {"category": "process", "title": "BPMN Workflow Skill", "summary": "Domain-neutral agent skill that generates readable BPMN from a process description and opens it in a local bpmn.io editor to inspect, edit and export.", "description": "Model roles, systems, decisions and handoffs; inspect and edit the result in bpmn.io.", "tags": ["Skill"], "github": "https://github.com/kevanwee/bpmn-workflow-skill", "external": "https://kevanwee.github.io/bpmn-workflow-skill/", "preview": { "src": "/previews/bpmn-workflow-skill-v2.mp4", "poster": "/previews/bpmn-workflow-skill-v2.jpg" }},

  {"category": "agents", "title": "Voracity", "summary": "Private React and Firebase workspace that brings my notes, reminders, research tools and a Telegram assistant into one place for daily work.", "description": "A personal workspace for notes, reminders, research tools and a connected assistant.", "tags": ["Private source"], "github": null, "external": null, "preview": { "src": "/previews/voracity.mp4", "poster": "/previews/voracity.jpg" }},

  {
    title: "kw-coding-conventions",
    summary: "One-page CLAUDE.md and matching Python guardrails that keep coding agents to small, root-cause changes, with a linter, strict checks and an edit hook to enforce them.",
    category: "agents",
    description: "CLAUDE.md guidelines and guardrails for coding: one page of rules for any language, plus the linter, check command and edit hook that enforce them in a Python project.",
    tags: ["Claude Code", "Python"],
    github: "https://github.com/kevanwee/kw-coding-conventions",
    external: "https://kevanwee.github.io/kw-coding-conventions/",
  },

  {"category": "agents", "title": "voracity watcher", "summary": "Scheduled GitHub Actions runner for Voracity that watches pages politely, honouring robots.txt, and sends change alerts and briefings to Telegram via Ica.", "description": "polite site watcher: obeys robots.txt and sends changes to telegram via ica", "tags": ["Project"], "github": "https://github.com/kevanwee/voracity-watcher", "external": null},



  {"category": "other", "title": "apac lateral tracker", "summary": "Zero-cost Python pipeline that extracts partner moves from legal trade press with span-level provenance, giving APAC market analysts precise lateral-hiring trends.", "description": "partner lateral-movement intelligence for apac legal markets", "tags": ["Project"], "github": "https://github.com/kevanwee/apac-lateral-tracker", "external": null},

  {"category": "other", "title": "hawk shot", "summary": "Python and Streamlit line-of-sight tool that checks whether a target is visible from an observer across DEM terrain, with curvature and refraction correction.", "description": "line-of-sight / viewshed analysis tool", "tags": ["Project"], "github": "https://github.com/kevanwee/hawkshot", "external": null, "preview": { "src": "/previews/hawkshot.mp4", "poster": "/previews/hawkshot.jpg" }},

  {"category": "other", "title": "map mole", "summary": "Python and Streamlit change-detection tool that aligns two GeoTIFF satellite images and maps what changed, for disaster assessment and map revision.", "description": "satellite imagery change detection", "tags": ["Project"], "github": "https://github.com/kevanwee/mapmole", "external": null, "preview": { "src": "/previews/mapmole.mp4", "poster": "/previews/mapmole.jpg" }},

  {"category": "other", "title": "lol pixel art", "summary": "Hand-drawn animated pixel-art renditions of League of Legends skins, including Ashen Knight Pyke, T1 Bard and Fae Dragon Ashe.", "description": "pixel art for league of legends skins", "tags": ["Project"], "github": "https://github.com/kevanwee/lolpixelart", "external": null},

  {"category": "other", "title": "3d portfolio", "summary": "three.js portfolio that tours my hobbies and interests through a 3D desk scene full of hidden artefacts to discover.", "description": "javascript-based website that displays 3d objects", "tags": ["Project"], "github": "https://github.com/kevanwee/kevanweeportfolio", "external": null},

  {"category": "other", "title": "book worm", "summary": "Selenium scraper that looks up book prices by ISBN across Amazon, Kinokuniya and Thryft from a spreadsheet, for comparing prices in bulk.", "description": "book price scraper: amazon, kinokuniya, thryft", "tags": ["Project"], "github": "https://github.com/kevanwee/bookworm", "external": null},

  {"category": "other", "title": "huhh", "summary": "A deliberately misleading portfolio site, built as an April Fools' joke.", "description": "an april fools joke", "tags": ["Project"], "github": "https://github.com/kevanwee/HUHH", "external": null},
];


export const projectGroups: { id: ProjectCategory; title: string; description: string }[] = [
  {
    "id": "legal",
    "title": "LegalTech",
    "description": "Skills from the Somnoire stack, community contributions, applications and legal data."
  },
  {
    "id": "process",
    "title": "Process modelling & Scrum",
    "description": "Model processes, organise delivery and connect reusable capabilities."
  },
  {
    "id": "agents",
    "title": "Agents & personal systems",
    "description": "Make agent work visible and build personal working environments."
  },
  {
    "id": "other",
    "title": "Other projects",
    "description": "Geospatial tools, creative work and earlier experiments."
  }
];

export const portfolioSections = [
  { id: "about", label: "About" },
  { id: "experience", label: "Experience" },
  { id: "research", label: "Research" },
  { id: "projects", label: "Projects" },
  { id: "media", label: "Media" },
  { id: "contact", label: "Contact" },
];

/** Research publications and contributions, as listed on the CV (public/cv.pdf). */
export type ResearchStatus = "Published" | "Preprint";
export interface ResearchEntry {
  title: string;
  authors: string[];
  venue: string;
  status: ResearchStatus;
  /** Shown beside the author list, e.g. first authorship or the kind of contribution. */
  note?: string;
  url?: string;
}
export const researchSelf = "Kevan Jia Wei Wee";
export const research = {
  tagline: "DeFi security · LLM evaluation · Legal NLP",
  publications: [
    {
      title: "DeFi Audit Analytics: Dual-LLM Classification and Provider Comparisons",
      authors: ["Kevan Jia Wei Wee", "Ping Fan Ke", "Yi Meng Lau"],
      venue: "15th SIGBIT Workshop on Blockchain Ecosystems and Agentic Artificial Intelligence",
      status: "Published",
      note: "First author",
    },
    {
      title: "A Proposed LLM-Assisted SBOM Decision Support Framework for DeFi Security Review",
      authors: ["Yi Meng Lau", "Ping Fan Ke", "Kevan Jia Wei Wee", "Lingxiao Jiang"],
      venue: "15th SIGBIT Workshop on Blockchain Ecosystems and Agentic Artificial Intelligence",
      status: "Published",
    },
  ] satisfies ResearchEntry[],
  contributions: [
    {
      title: "NLP in the Legal Domain",
      authors: [],
      venue: "SMU Centre for Digital Law",
      status: "Preprint",
      note: "Literature review and a 500-paper structured Legal NLP dataset",
      url: "https://arxiv.org/pdf/2302.12039",
    },
  ] satisfies ResearchEntry[],
};

/** The recruiter-facing Adventure Record shown on entry (components/AdventureRecord.tsx). */
export const adventureRecord = {
  name: "Kevan Wee",
  rank: "LegalTech Consultant",
  location: "Singapore",
  rows: [
    { label: "Now", value: "NewLaw Analyst, PwC Singapore", detail: "Oct 2026 – present" },
    { label: "Education", value: "BSc Computing & Law, 2nd major Cybersecurity, SMU", detail: "May 2027" },
    { label: "Previously", value: "Shopee · Osborne Clarke · Rajah & Tann" },
  ],
  highlights: [
    "RelativityOne Certified Pro",
    "Harvey Academy Legal Engineering Certification",
    "Member of LegalQuants",
  ],
  /** PMD portraits, in party order. Sources and recolour notes: public/pmd/record/sources.json. */
  party: [
    { name: "Mega Diancie", src: "/pmd/record/mega-diancie.png" },
    { name: "Shiny Ceruledge", src: "/pmd/ceruledge-shiny.png" },
    { name: "Shiny Armarouge", src: "/pmd/record/shiny-armarouge.png" },
    { name: "Shiny Mega Greninja", src: "/pmd/record/shiny-mega-greninja.png" },
    { name: "Shiny Mega Dragonite", src: "/pmd/record/shiny-mega-dragonite.png" },
    { name: "Appletun", src: "/pmd/record/appletun.png" },
    { name: "Shiny Fuecoco", src: "/pmd/record/shiny-fuecoco.png" },
    { name: "Shiny Yveltal", src: "/pmd/record/shiny-yveltal.png" },
    { name: "Kyogre", src: "/pmd/record/kyogre.png" },
    { name: "Zapdos", src: "/pmd/record/zapdos.png" },
    { name: "Shiny Latios", src: "/pmd/record/shiny-latios.png" },
    { name: "Shiny Mega Blastoise", src: "/pmd/record/shiny-mega-blastoise.png" },
    { name: "Shiny Mega Sceptile", src: "/pmd/record/shiny-mega-sceptile.png" },
    { name: "Shiny Hisuian Zorua", src: "/pmd/record/shiny-hisuian-zorua.png" },
    { name: "Shiny Entei", src: "/pmd/record/shiny-entei.png" },
    { name: "Shiny Teddiursa", src: "/pmd/record/shiny-teddiursa.png" },
    { name: "Shiny Silvally", src: "/pmd/record/shiny-silvally.png" },
  ],
};

/** Featured projects by title, in order: they get visual cards; every other project goes in the filterable list. */
export const featuredProjectTitles = ["Somnoire", "LegalQuants Plugins", "BART"] as const;
