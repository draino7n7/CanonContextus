import type { ReaderMode } from "../lib/readerMode";
import type { CatalogData, CatalogWorkSummary } from "../types/corpus";

export interface WelcomeShelfProps {
  catalog: CatalogData | null;
  catalogError: string | null;
  loadingCatalog: boolean;
  readerMode: ReaderMode;
  onOpenChain: (nodeIds: readonly string[]) => void;
  onOpenSingle: (nodeId: string) => void;
  onBrowseWork: (work: string) => void;
  onSwitchMode?: (mode: ReaderMode) => void;
}

interface StarterChainSpec {
  id: string;
  title: string;
  description: string;
  nodes: string[];
}

const STARTER_STUDY_CHAINS: readonly StarterChainSpec[] = [
  {
    id: "eucharist-3",
    title: "The Bread of Life & The Holy Eucharist",
    description:
      "Compare John 6:54 in the 1899 Douay-Rheims Bible with the Catechism of the Council of Trent and the 1992 CCC citation index.",
    nodes: [
      "douay-rheims:John.6.54",
      "catechism-of-trent:2.4.25",
      "catechism-ccc:1384",
    ],
  },
  {
    id: "eucharist-5",
    title: "Complete 5-Work Eucharistic Study Chain",
    description:
      "Read across all five library works side by side: Douay-Rheims, the Roman Missal (Corpus Christi Gospel), Trent (1923), Baltimore Catechism No. 3 (1885), and the CCC index.",
    nodes: [
      "douay-rheims:John.6.54",
      "roman-missal:corpus_christi.gospel",
      "catechism-of-trent:2.4.25",
      "baltimore-catechism:L23.Q905",
      "catechism-ccc:1384",
    ],
  },
  {
    id: "good-shepherd",
    title: "The Good Shepherd (Vulgate Psalm 22 & John 10)",
    description:
      "Inspect dual Vulgate and Modern psalm numbering alongside John 10:11 and CCC 754.",
    nodes: [
      "douay-rheims:Ps.22.1",
      "douay-rheims:John.10.11",
      "catechism-ccc:754",
    ],
  },
  {
    id: "lords-prayer",
    title: "The Lord's Prayer Across Scripture & Catechisms",
    description:
      "Follow Matthew 6:9 into Trent's exposition of the Our Father, Kinkead's Baltimore notes, and CCC 2777.",
    nodes: [
      "douay-rheims:Matt.6.9",
      "catechism-of-trent:4.2.1",
      "baltimore-catechism:P.1",
      "catechism-ccc:2777",
    ],
  },
];

function WelcomeWorkCard({
  work,
  isReadMode,
  onOpenSingle,
  onBrowseWork,
  onSwitchMode,
}: {
  work: CatalogWorkSummary;
  isReadMode: boolean;
  onOpenSingle: (nodeId: string) => void;
  onBrowseWork: (work: string) => void;
  onSwitchMode?: (mode: ReaderMode) => void;
}) {
  const isExternal = work.text_status === "external_copyrighted";
  const hasExternalUrl = Boolean(
    work.official_external_url &&
      work.official_external_url.startsWith("https://"),
  );

  return (
    <article
      className={`work-card work-card--${work.work} ${
        isReadMode ? "work-card--read" : ""
      }`}
    >
      <div className="work-card__header">
        <span
          className={`status-badge ${
            isExternal ? "status-badge--external" : "status-badge--public-domain"
          }`}
        >
          {isExternal
            ? isReadMode
              ? "External Vatican.va Index"
              : "External Citation Index"
            : "Public Domain"}
        </span>
        <h3 className="work-card__title">{work.work_title}</h3>
        {work.edition && <p className="work-card__meta">{work.edition}</p>}
        {isExternal && (
          <p className="work-card__meta">
            {isReadMode
              ? "Full copyrighted text is hosted externally on Vatican.va. Open Vatican.va to read online, or switch to Study Mode for Scripture cross-references."
              : "Stores structural TOC metadata, citation targets, and official Vatican.va deep links (zero copyrighted prose)."}
          </p>
        )}
      </div>

      {!isReadMode && (
        <div className="work-card__stats">
          <span>{work.chunk_count.toLocaleString()} chunks</span>
          <span>{work.node_count.toLocaleString()} nodes</span>
          <span>{work.outgoing_edge_count.toLocaleString()} citations</span>
        </div>
      )}

      <div className="work-card__actions">
        {isReadMode && isExternal ? (
          <>
            {hasExternalUrl && (
              <a
                className="btn btn--primary btn--sm"
                href={work.official_external_url}
                target="_blank"
                rel="noopener noreferrer"
              >
                Vatican.va Index
              </a>
            )}
            {onSwitchMode && (
              <button
                type="button"
                className="btn btn--sm"
                onClick={() => onSwitchMode("study")}
              >
                Switch to Study Mode
              </button>
            )}
            <button
              type="button"
              className="btn btn--quiet btn--sm"
              onClick={() => onBrowseWork(work.work)}
            >
              Browse Index
            </button>
          </>
        ) : (
          <>
            <button
              type="button"
              className="btn btn--primary btn--sm"
              onClick={() => onOpenSingle(work.default_node_id)}
            >
              Start Reading
            </button>
            <button
              type="button"
              className="btn btn--sm"
              onClick={() => onBrowseWork(work.work)}
            >
              {isReadMode
                ? work.work === "roman-missal"
                  ? "Browse Masses"
                  : "Browse Chapters"
                : "Browse TOC"}
            </button>
            {hasExternalUrl && (
              <a
                className="btn btn--quiet btn--sm"
                href={work.official_external_url}
                target="_blank"
                rel="noopener noreferrer"
              >
                Vatican.va Index
              </a>
            )}
          </>
        )}
      </div>
    </article>
  );
}

export function WelcomeShelf({
  catalog,
  catalogError,
  loadingCatalog,
  readerMode,
  onOpenChain,
  onOpenSingle,
  onBrowseWork,
  onSwitchMode,
}: WelcomeShelfProps) {
  const isReadMode = readerMode === "read";
  const worksList = catalog?.works ?? [];

  return (
    <div className={`welcome-shelf ${isReadMode ? "welcome-shelf--read" : ""}`}>
      <section
        className={`welcome-hero ${isReadMode ? "welcome-hero--read" : ""}`}
        aria-labelledby="welcome-heading"
      >
        <p className="welcome-eyebrow">
          {isReadMode
            ? "Public-Domain Catholic Digital Library"
            : "Open-Source Public-Domain Catholic Digital Library"}
        </p>
        <h1 id="welcome-heading" className="welcome-title">
          Canon Contextus
        </h1>
        <p className="welcome-lead">
          {isReadMode
            ? "Read pre-1931 public-domain Catholic Scripture, the Roman Missal, and classic catechisms in a calm, distraction-free book layout."
            : "Explore pre-1931 public-domain Catholic Scripture, the bilingual Roman Missal, and catechetical sources alongside a structural citation index to the Catechism of the Catholic Church. Open any passage or curated study chain to read connected works side by side with shareable URL hash routing."}
        </p>

        <div className="welcome-cta-row">
          {!isReadMode && (
            <button
              type="button"
              className="btn btn--primary"
              onClick={() => onOpenChain(STARTER_STUDY_CHAINS[0].nodes)}
            >
              Open Featured Study Chain
            </button>
          )}
          <button
            type="button"
            className={isReadMode ? "btn btn--primary" : "btn"}
            onClick={() => onBrowseWork("douay-rheims")}
          >
            Browse Table of Contents
          </button>
        </div>

        {!isReadMode && catalog && (
          <div className="stats-strip" aria-label="Corpus Statistics">
            <div className="stat-item">
              <span className="stat-value">
                {catalog.stats.work_count.toLocaleString()}
              </span>
              <span className="stat-label">Catalog Works</span>
            </div>
            <div className="stat-item">
              <span className="stat-value">
                {catalog.stats.chunk_count.toLocaleString()}
              </span>
              <span className="stat-label">Reader Chunks</span>
            </div>
            <div className="stat-item">
              <span className="stat-value">
                {catalog.stats.node_count.toLocaleString()}
              </span>
              <span className="stat-label">Addressable Nodes</span>
            </div>
            <div className="stat-item">
              <span className="stat-value">
                {catalog.stats.outgoing_edge_count.toLocaleString()}
              </span>
              <span className="stat-label">Verified Cross-References</span>
            </div>
          </div>
        )}
      </section>

      {loadingCatalog && (
        <p role="status">Loading library catalog metadata...</p>
      )}
      {catalogError && (
        <div className="status-banner" role="alert">
          Unable to load catalog metadata: {catalogError}
        </div>
      )}

      {!isReadMode && (
        <section aria-labelledby="starter-chains-heading">
          <h2 id="starter-chains-heading" className="section-heading">
            Curated Starter Study Chains
          </h2>
          <p className="section-caption">
            Each study chain synchronizes directly with the URL hash for sharing
            and browser Back/Forward navigation.
          </p>
          <div className="starter-grid">
            {STARTER_STUDY_CHAINS.map((starter) => (
              <article key={starter.id} className="starter-card">
                <div>
                  <h3 className="starter-card__title">{starter.title}</h3>
                  <p className="starter-card__desc">{starter.description}</p>
                </div>
                <div className="starter-card__hash">
                  #{starter.nodes.join("|")}
                </div>
                <div>
                  <button
                    type="button"
                    className="btn btn--primary btn--sm"
                    onClick={() => onOpenChain(starter.nodes)}
                  >
                    Open Study Chain ({starter.nodes.length} cards)
                  </button>
                </div>
              </article>
            ))}
          </div>
        </section>
      )}

      <section aria-labelledby="library-works-heading">
        <h2 id="library-works-heading" className="section-heading">
          {isReadMode ? "Library Bookshelf" : "Library Works"}
        </h2>
        <p className="section-caption">
          {isReadMode
            ? "Choose a public-domain work to begin reading, or open Vatican.va for the Catechism of the Catholic Church."
            : "Public-domain texts store full pre-1931 prose; copyrighted works expose only factual structural metadata, citation edges, and official external links."}
        </p>

        <div
          className={`works-grid ${isReadMode ? "works-grid--read" : ""} ${
            worksList.length === 5 ? "works-grid--5" : ""
          }`}
          data-work-count={worksList.length}
        >
          {worksList.map((work) => (
            <WelcomeWorkCard
              key={work.work}
              work={work}
              isReadMode={isReadMode}
              onOpenSingle={onOpenSingle}
              onBrowseWork={onBrowseWork}
              onSwitchMode={onSwitchMode}
            />
          ))}
        </div>
      </section>
    </div>
  );
}
