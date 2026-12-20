import { useEffect, useMemo, useState } from "react";
import type { StaticDataClient } from "../data/client";
import {
  formatMissalTocDateLabel,
  groupRomanMissalSections,
  matchesMissalSectionQuery,
} from "../lib/missalToc";
import {
  isChapterWorkToc,
  type CatalogWorkSummary,
  type TocBookEntry,
  type TocSectionEntry,
  type WorkTocData,
} from "../types/corpus";
import { getLiturgicalColorSlug } from "./renderers/RomanMissalRenderer";

export interface TocDrawerProps {
  isOpen: boolean;
  client: StaticDataClient;
  works: readonly CatalogWorkSummary[];
  selectedWork: string;
  hasActiveChain: boolean;
  onSelectWork: (work: string) => void;
  onSelectNode: (nodeId: string, mode: "open" | "append") => void;
  onClose: () => void;
}

const FALLBACK_WORK_TABS: Array<{ work: string; work_title: string }> = [
  { work: "douay-rheims", work_title: "Douay-Rheims Catholic Bible (1899)" },
  { work: "baltimore-catechism", work_title: "Baltimore Catechism No. 3 (1885)" },
  { work: "catechism-of-trent", work_title: "Catechism of the Council of Trent (1923)" },
  { work: "catechism-ccc", work_title: "Catechism of the Catholic Church (1992 Citation Index)" },
  { work: "roman-missal", work_title: "The Roman Missal (1913/1920 Westminster Edition)" },
];

export function TocDrawer({
  isOpen,
  client,
  works,
  selectedWork,
  hasActiveChain,
  onSelectWork,
  onSelectNode,
  onClose,
}: TocDrawerProps) {
  const [tocData, setTocData] = useState<WorkTocData | null>(null);
  const [loading, setLoading] = useState<boolean>(false);
  const [error, setError] = useState<string | null>(null);
  const [filterText, setFilterText] = useState<string>("");
  const [expandedBooks, setExpandedBooks] = useState<Record<string, boolean>>({});
  const [expandedMissalGroups, setExpandedMissalGroups] = useState<
    Record<string, boolean>
  >({});
  const [expandedMissalSubgroups, setExpandedMissalSubgroups] = useState<
    Record<string, boolean>
  >({});

  useEffect(() => {
    if (!isOpen) {
      return;
    }
    const handleKeyDown = (event: KeyboardEvent) => {
      if (event.key === "Escape") {
        onClose();
      }
    };
    window.addEventListener("keydown", handleKeyDown);
    return () => window.removeEventListener("keydown", handleKeyDown);
  }, [isOpen, onClose]);

  useEffect(() => {
    if (!isOpen || !selectedWork) {
      return;
    }
    let cancelled = false;
    setLoading(true);
    setError(null);

    client
      .getWorkToc(selectedWork)
      .then((loaded) => {
        if (cancelled) {
          return;
        }
        setTocData(loaded);
        setLoading(false);
      })
      .catch((err: unknown) => {
        if (cancelled) {
          return;
        }
        const message =
          err instanceof Error ? err.message : "Failed to load table of contents.";
        setError(message);
        setTocData(null);
        setLoading(false);
      });

    return () => {
      cancelled = true;
    };
  }, [isOpen, selectedWork, client]);

  const tabItems = useMemo(() => {
    if (works.length > 0) {
      return works.map((item) => ({
        work: item.work,
        work_title: item.work_title,
      }));
    }
    return FALLBACK_WORK_TABS;
  }, [works]);

  const query = filterText.trim().toLowerCase();

  const filteredBooks = useMemo(() => {
    if (!tocData || !isChapterWorkToc(tocData)) {
      return { ot: [] as TocBookEntry[], nt: [] as TocBookEntry[] };
    }
    const matches = tocData.books.filter((book) => {
      if (!query) {
        return true;
      }
      return (
        book.vulgate_title.toLowerCase().includes(query) ||
        book.modern_title.toLowerCase().includes(query) ||
        book.osis.toLowerCase().includes(query) ||
        book.code.toLowerCase().includes(query)
      );
    });
    return {
      ot: matches.filter((b) => b.testament === "OT"),
      nt: matches.filter((b) => b.testament === "NT"),
    };
  }, [tocData, query]);

  const isRomanMissal = selectedWork === "roman-missal";

  const filteredSections = useMemo(() => {
    if (!tocData || isChapterWorkToc(tocData)) {
      return [];
    }
    if (!query) {
      return tocData.sections;
    }
    if (isRomanMissal) {
      return tocData.sections.filter((sec) =>
        matchesMissalSectionQuery(sec, filterText),
      );
    }
    return tocData.sections.filter((sec) => {
      return (
        sec.title.toLowerCase().includes(query) ||
        sec.breadcrumb.toLowerCase().includes(query) ||
        sec.chunk_id.toLowerCase().includes(query) ||
        sec.first_node_id.toLowerCase().includes(query)
      );
    });
  }, [tocData, query, isRomanMissal, filterText]);

  const missalGroups = useMemo(() => {
    if (!isRomanMissal || !tocData || isChapterWorkToc(tocData)) {
      return [];
    }
    return groupRomanMissalSections(filteredSections);
  }, [isRomanMissal, tocData, filteredSections]);

  if (!isOpen) {
    return null;
  }

  const toggleBook = (osis: string) => {
    setExpandedBooks((prev) => ({
      ...prev,
      [osis]: !prev[osis],
    }));
  };

  const toggleMissalGroup = (groupKey: string) => {
    setExpandedMissalGroups((prev) => ({
      ...prev,
      [groupKey]: !prev[groupKey],
    }));
  };

  const toggleMissalSubgroup = (subgroupKey: string) => {
    setExpandedMissalSubgroups((prev) => ({
      ...prev,
      [subgroupKey]: !prev[subgroupKey],
    }));
  };

  const renderMissalSectionRow = (sec: TocSectionEntry) => {
    const title = sec.mass_title ?? sec.title;
    const dateInfo = formatMissalTocDateLabel(sec.feast_date);
    const colorSlug = getLiturgicalColorSlug(sec.liturgical_color);
    const hasMetaLine = Boolean(
      sec.latin_incipit || sec.liturgical_color || sec.liturgical_rank,
    );

    return (
      <div key={sec.chunk_id} className="toc-section-row toc-missal-row">
        <button
          type="button"
          className="toc-section-btn toc-missal-row__btn"
          onClick={() => {
            onSelectNode(sec.first_node_id, "open");
            onClose();
          }}
        >
          <span className="toc-missal-row__top">
            {dateInfo && (
              <span
                className="toc-missal-date-badge"
                title={dateInfo.title}
              >
                {dateInfo.display}
              </span>
            )}
            <span className="toc-section-btn__title">{title}</span>
          </span>
          {hasMetaLine && (
            <span className="toc-missal-row__meta">
              {sec.latin_incipit && (
                <span className="toc-missal-incipit" lang="la">
                  {sec.latin_incipit}
                </span>
              )}
              {sec.liturgical_color && (
                <span className="toc-missal-color">
                  <span
                    className={`missal-color-dot missal-color-dot--${colorSlug}`}
                    aria-hidden="true"
                  />
                  {sec.liturgical_color}
                </span>
              )}
              {sec.liturgical_rank && (
                <span className="toc-missal-rank">{sec.liturgical_rank}</span>
              )}
            </span>
          )}
        </button>
        {hasActiveChain && (
          <button
            type="button"
            className="btn btn--sm"
            aria-label={`Add ${title} to study chain`}
            onClick={() => {
              onSelectNode(sec.first_node_id, "append");
              onClose();
            }}
          >
            + Add
          </button>
        )}
      </div>
    );
  };

  const renderBookGroup = (heading: string, books: TocBookEntry[]) => {
    if (books.length === 0) {
      return null;
    }
    return (
      <section aria-label={heading}>
        <h3 className="toc-group-heading">
          {heading} ({books.length})
        </h3>
        {books.map((book) => {
          const isExpanded = Boolean(expandedBooks[book.osis]) || Boolean(query);
          const titleText =
            book.vulgate_title !== book.modern_title
              ? `${book.vulgate_title} (Modern: ${book.modern_title})`
              : book.vulgate_title;
          return (
            <div key={book.osis} className="toc-book-item">
              <button
                type="button"
                className="toc-book-trigger"
                aria-expanded={isExpanded}
                onClick={() => toggleBook(book.osis)}
              >
                <span>{titleText}</span>
                <span>{book.chapter_count} ch.</span>
              </button>
              {isExpanded && (
                <div className="toc-chapter-grid">
                  {book.chapters.map((ch) => (
                    <button
                      key={ch.chunk_id}
                      type="button"
                      className="toc-chapter-btn"
                      title={ch.dual_label ?? ch.label}
                      onClick={() => {
                        onSelectNode(ch.first_node_id, "open");
                        onClose();
                      }}
                    >
                      {ch.chapter === "P" ? "Prologue" : ch.chapter}
                    </button>
                  ))}
                </div>
              )}
            </div>
          );
        })}
      </section>
    );
  };

  return (
    <div
      className="drawer-backdrop"
      role="presentation"
      onClick={(event) => {
        if (event.target === event.currentTarget) {
          onClose();
        }
      }}
    >
      <aside
        id="toc-navigation-drawer"
        className="toc-drawer"
        role="dialog"
        aria-modal="true"
        aria-labelledby="toc-drawer-heading"
      >
        <div className="toc-drawer__header">
          <h2 id="toc-drawer-heading" className="toc-drawer__title">
            Table of Contents
          </h2>
          <button
            type="button"
            className="btn btn--sm"
            onClick={onClose}
            aria-label="Close Table of Contents"
          >
            Close
          </button>
        </div>

        <div className="toc-work-tabs" role="tablist" aria-label="Library Works">
          {tabItems.map((tab) => {
            const active = tab.work === selectedWork;
            return (
              <button
                key={tab.work}
                type="button"
                role="tab"
                aria-selected={active}
                className={`toc-tab ${active ? "toc-tab--active" : ""}`}
                onClick={() => {
                  setFilterText("");
                  onSelectWork(tab.work);
                }}
              >
                {tab.work_title}
              </button>
            );
          })}
        </div>

        <div className="toc-filter-bar">
          <input
            type="search"
            className="toc-filter-input"
            aria-label="Filter Table of Contents"
            placeholder={
              isRomanMissal
                ? "Filter Masses, incipits, or dates (08-15)..."
                : "Filter books, lessons, chapters, or CCC paragraphs..."
            }
            value={filterText}
            onChange={(event) => setFilterText(event.target.value)}
          />
        </div>

        <div className="toc-drawer__body">
          {loading && <p>Loading contents for {selectedWork}...</p>}
          {error && (
            <div className="study-card__error" role="alert">
              <span>{error}</span>
            </div>
          )}

          {!loading && !error && tocData && isChapterWorkToc(tocData) && (
            <>
              {renderBookGroup("Old Testament", filteredBooks.ot)}
              {renderBookGroup("New Testament", filteredBooks.nt)}
              {filteredBooks.ot.length === 0 && filteredBooks.nt.length === 0 && (
                <p>No books match "{filterText}".</p>
              )}
            </>
          )}

          {!loading && !error && tocData && !isChapterWorkToc(tocData) && isRomanMissal && (
            <div className="toc-missal-groups">
              {query && (
                <p className="toc-filter-summary" role="status">
                  Showing {filteredSections.length} of {tocData.sections.length}{" "}
                  Masses and sections
                </p>
              )}
              {missalGroups.map((group) => {
                const isGroupExpanded =
                  Boolean(expandedMissalGroups[group.key]) || Boolean(query);
                const groupPanelId = `${group.key}-panel`;
                return (
                  <section
                    key={group.key}
                    className="toc-missal-group"
                    aria-label={group.label}
                  >
                    <button
                      type="button"
                      className="toc-missal-group__trigger"
                      aria-expanded={isGroupExpanded}
                      aria-controls={groupPanelId}
                      onClick={() => toggleMissalGroup(group.key)}
                    >
                      <span className="toc-missal-group__title-wrap">
                        <span
                          className="toc-missal-chevron"
                          aria-hidden="true"
                        >
                          {isGroupExpanded ? "▾" : "▸"}
                        </span>
                        <span className="toc-missal-group__title">
                          {group.label}
                        </span>
                      </span>
                      <span className="toc-missal-count">
                        {group.totalCount}
                      </span>
                    </button>

                    {isGroupExpanded && (
                      <div
                        id={groupPanelId}
                        className="toc-missal-group__body"
                      >
                        {group.volumes.length > 0
                          ? group.volumes.map((volume) => (
                              <div
                                key={volume.key}
                                className="toc-missal-volume"
                              >
                                {volume.label && (
                                  <h3 className="toc-missal-volume-heading">
                                    <span>{volume.label}</span>
                                    <span className="toc-missal-volume-count">
                                      {volume.totalCount}
                                    </span>
                                  </h3>
                                )}
                                {volume.subgroups.map((sub) => {
                                  const isSubExpanded =
                                    Boolean(expandedMissalSubgroups[sub.key]) ||
                                    Boolean(query);
                                  const subPanelId = `${sub.key}-panel`;
                                  return (
                                    <div
                                      key={sub.key}
                                      className="toc-missal-subgroup"
                                    >
                                      <button
                                        type="button"
                                        className="toc-missal-subgroup__trigger"
                                        aria-expanded={isSubExpanded}
                                        aria-controls={subPanelId}
                                        onClick={() =>
                                          toggleMissalSubgroup(sub.key)
                                        }
                                      >
                                        <span className="toc-missal-group__title-wrap">
                                          <span
                                            className="toc-missal-chevron"
                                            aria-hidden="true"
                                          >
                                            {isSubExpanded ? "▾" : "▸"}
                                          </span>
                                          <span className="toc-missal-subgroup__title">
                                            {sub.label}
                                          </span>
                                        </span>
                                        <span className="toc-missal-count">
                                          {sub.sections.length}
                                        </span>
                                      </button>
                                      {isSubExpanded && (
                                        <div
                                          id={subPanelId}
                                          className="toc-missal-subgroup__list"
                                        >
                                          {sub.sections.map(
                                            renderMissalSectionRow,
                                          )}
                                        </div>
                                      )}
                                    </div>
                                  );
                                })}
                              </div>
                            ))
                          : group.sections.map(renderMissalSectionRow)}
                      </div>
                    )}
                  </section>
                );
              })}
              {filteredSections.length === 0 && (
                <p>No Masses or sections match "{filterText}".</p>
              )}
            </div>
          )}

          {!loading && !error && tocData && !isChapterWorkToc(tocData) && !isRomanMissal && (
            <div className="toc-section-list">
              {tocData.text_status === "external_copyrighted" && (
                <div className="external-notice">
                  External Citation Index: selecting a section displays structural
                  headings, citations, and official Vatican.va reading links without
                  bundling copyrighted prose.
                </div>
              )}
              {filteredSections.map((sec) => (
                <div key={sec.chunk_id} className="toc-section-row">
                  <button
                    type="button"
                    className="toc-section-btn"
                    onClick={() => {
                      onSelectNode(sec.first_node_id, "open");
                      onClose();
                    }}
                  >
                    <span className="toc-section-btn__title">{sec.title}</span>
                    <span className="toc-section-btn__meta">
                      {sec.breadcrumb}
                      {sec.paragraph_range
                        ? ` (CCC ${sec.paragraph_range[0]}-${sec.paragraph_range[1]})`
                        : sec.question_range
                          ? ` (Q. ${sec.question_range[0]}-${sec.question_range[1]})`
                          : ""}
                    </span>
                  </button>
                  {hasActiveChain && (
                    <button
                      type="button"
                      className="btn btn--sm"
                      aria-label={`Add ${sec.title} to study chain`}
                      onClick={() => {
                        onSelectNode(sec.first_node_id, "append");
                        onClose();
                      }}
                    >
                      + Add
                    </button>
                  )}
                </div>
              ))}
              {filteredSections.length === 0 && (
                <p>No sections match "{filterText}".</p>
              )}
            </div>
          )}
        </div>
      </aside>
    </div>
  );
}
