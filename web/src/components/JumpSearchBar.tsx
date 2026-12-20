import {
  Fragment,
  useCallback,
  useEffect,
  useId,
  useMemo,
  useRef,
  useState,
} from "react";
import type { StaticDataClient } from "../data/client";
import { resolveCitationJumpWithClient } from "../lib/citationJump";
import {
  pagefindClient as defaultPagefindClient,
  parseHighlightedExcerpt,
  type PagefindClient,
} from "../lib/pagefindClient";
import { getWorkDisplayMeta } from "../lib/workMeta";
import type {
  JumpCandidate,
  JumpSchemeMode,
  NormalizedSearchHit,
  PagefindSearchOutcome,
  PagefindWorkFilter,
} from "../types/search";

export interface JumpSearchBarProps {
  client: StaticDataClient;
  searchClient?: PagefindClient;
  hasActiveChain: boolean;
  onSelectNode: (nodeId: string, mode: "open" | "append") => void;
}

interface SelectableResultItem {
  key: string;
  nodeId: string;
  label: string;
  section: "jump" | "search";
}

const SCHEME_OPTIONS: ReadonlyArray<{
  value: JumpSchemeMode;
  label: string;
}> = [
  { value: "auto", label: "Auto / Both" },
  { value: "modern", label: "Modern" },
  { value: "vulgate", label: "Vulgate / Douay-Rheims" },
];

const WORK_FILTER_OPTIONS: ReadonlyArray<{
  value: PagefindWorkFilter;
  label: string;
}> = [
  { value: "all", label: "All Public-Domain Works" },
  { value: "douay-rheims", label: "Douay-Rheims Bible" },
  { value: "baltimore-catechism", label: "Baltimore Catechism" },
  { value: "catechism-of-trent", label: "Catechism of Trent" },
  { value: "roman-missal", label: "Roman Missal" },
];

function HighlightedExcerpt({ html }: { html: string }) {
  const segments = useMemo(() => parseHighlightedExcerpt(html), [html]);
  return (
    <>
      {segments.map((seg, idx) =>
        seg.highlighted ? (
          <mark key={idx} className="jump-search__mark">
            {seg.text}
          </mark>
        ) : (
          <Fragment key={idx}>{seg.text}</Fragment>
        ),
      )}
    </>
  );
}

export function JumpSearchBar({
  client,
  searchClient = defaultPagefindClient,
  hasActiveChain,
  onSelectNode,
}: JumpSearchBarProps) {
  const [query, setQuery] = useState<string>("");
  const [schemeMode, setSchemeMode] = useState<JumpSchemeMode>("auto");
  const [workFilter, setWorkFilter] = useState<PagefindWorkFilter>("all");
  const [isOpen, setIsOpen] = useState<boolean>(false);
  const [jumpCandidates, setJumpCandidates] = useState<JumpCandidate[]>([]);
  const [searchOutcome, setSearchOutcome] =
    useState<PagefindSearchOutcome | null>(null);
  const [searchLoading, setSearchLoading] = useState<boolean>(false);
  const [activeIndex, setActiveIndex] = useState<number>(-1);

  const containerRef = useRef<HTMLDivElement | null>(null);
  const inputRef = useRef<HTMLInputElement | null>(null);
  const optionRefs = useRef<Array<HTMLDivElement | null>>([]);
  const jumpSeqRef = useRef<number>(0);
  const searchSeqRef = useRef<number>(0);

  const listboxId = useId();
  const optionIdPrefix = useId();

  // Warm versification bundle quietly when user focuses the bar
  const warmVersification = useCallback(() => {
    void client.getVersification().catch(() => {
      // Handled gracefully when resolving jumps
    });
  }, [client]);

  // Global keyboard shortcuts: "/" and "Ctrl+K" / "Cmd+K"
  useEffect(() => {
    const handleGlobalKeyDown = (event: KeyboardEvent) => {
      const target = event.target as HTMLElement | null;
      const isTypingInField = Boolean(
        target &&
          (target.tagName === "INPUT" ||
            target.tagName === "TEXTAREA" ||
            target.tagName === "SELECT" ||
            target.isContentEditable),
      );

      if (
        event.key === "/" &&
        !event.ctrlKey &&
        !event.metaKey &&
        !event.altKey
      ) {
        if (isTypingInField) {
          return;
        }
        event.preventDefault();
        inputRef.current?.focus();
        inputRef.current?.select();
        setIsOpen(true);
        warmVersification();
        return;
      }

      if (
        (event.ctrlKey || event.metaKey) &&
        event.key.toLowerCase() === "k"
      ) {
        if (isTypingInField && target !== inputRef.current) {
          return;
        }
        event.preventDefault();
        inputRef.current?.focus();
        inputRef.current?.select();
        setIsOpen(true);
        warmVersification();
      }
    };

    window.addEventListener("keydown", handleGlobalKeyDown);
    return () => window.removeEventListener("keydown", handleGlobalKeyDown);
  }, [warmVersification]);

  // Close dropdown on click outside
  useEffect(() => {
    if (!isOpen) {
      return;
    }
    const handlePointerDown = (event: MouseEvent) => {
      const container = containerRef.current;
      if (container && !container.contains(event.target as Node)) {
        setIsOpen(false);
      }
    };
    document.addEventListener("mousedown", handlePointerDown);
    return () => document.removeEventListener("mousedown", handlePointerDown);
  }, [isOpen]);

  // Resolve citation jumps immediately on query or schemeMode change
  useEffect(() => {
    const trimmed = query.trim();
    const seq = ++jumpSeqRef.current;

    if (!trimmed) {
      setJumpCandidates([]);
      return;
    }

    resolveCitationJumpWithClient(trimmed, client, schemeMode)
      .then((candidates) => {
        if (jumpSeqRef.current === seq) {
          setJumpCandidates(candidates);
        }
      })
      .catch(() => {
        if (jumpSeqRef.current === seq) {
          setJumpCandidates([]);
        }
      });
  }, [query, schemeMode, client]);

  // Run Pagefind full-text search (debounced when typing, immediate on filter change)
  const prevQueryRef = useRef<string>(query);
  useEffect(() => {
    const trimmed = query.trim();
    const queryChanged = prevQueryRef.current !== query;
    prevQueryRef.current = query;

    const seq = ++searchSeqRef.current;

    if (trimmed.length < 2) {
      setSearchLoading(false);
      setSearchOutcome(null);
      return;
    }

    setSearchLoading(true);
    const delayMs = queryChanged ? 120 : 0;

    const timer = window.setTimeout(() => {
      void searchClient
        .search(trimmed, { workFilter })
        .then((outcome) => {
          if (searchSeqRef.current === seq) {
            setSearchOutcome(outcome);
            setSearchLoading(false);
          }
        })
        .catch(() => {
          if (searchSeqRef.current === seq) {
            setSearchOutcome({
              status: "error",
              hits: [],
              totalResults: 0,
              message: "Full-text search encountered an unexpected error.",
            });
            setSearchLoading(false);
          }
        });
    }, delayMs);

    return () => {
      window.clearTimeout(timer);
    };
  }, [query, workFilter, searchClient]);

  const searchHits = useMemo<NormalizedSearchHit[]>(
    () => (searchLoading ? [] : (searchOutcome?.hits ?? [])),
    [searchLoading, searchOutcome],
  );

  const combinedItems = useMemo<SelectableResultItem[]>(() => {
    const items: SelectableResultItem[] = [];
    for (const cand of jumpCandidates) {
      items.push({
        key: cand.id,
        nodeId: cand.nodeId,
        label: cand.label,
        section: "jump",
      });
    }
    for (const hit of searchHits) {
      items.push({
        key: hit.id,
        nodeId: hit.nodeId,
        label: hit.title,
        section: "search",
      });
    }
    return items;
  }, [jumpCandidates, searchHits]);

  // Keep activeIndex pointing to first result when results update
  useEffect(() => {
    optionRefs.current = optionRefs.current.slice(0, combinedItems.length);
    setActiveIndex(combinedItems.length > 0 ? 0 : -1);
  }, [combinedItems]);

  useEffect(() => {
    if (activeIndex < 0) {
      return;
    }
    const activeEl = optionRefs.current[activeIndex];
    activeEl?.scrollIntoView?.({ block: "nearest" });
  }, [activeIndex]);

  const commitSelection = useCallback(
    (nodeId: string, mode: "open" | "append") => {
      onSelectNode(nodeId, mode);
      setIsOpen(false);
    },
    [onSelectNode],
  );

  const handleInputKeyDown = (event: React.KeyboardEvent<HTMLInputElement>) => {
    if (event.key === "Escape") {
      event.preventDefault();
      event.stopPropagation();
      setIsOpen(false);
      return;
    }

    if (event.key === "ArrowDown") {
      event.preventDefault();
      if (!isOpen) {
        setIsOpen(true);
      }
      if (combinedItems.length > 0) {
        setActiveIndex((prev) =>
          prev < 0 ? 0 : (prev + 1) % combinedItems.length,
        );
      }
      return;
    }

    if (event.key === "ArrowUp") {
      event.preventDefault();
      if (!isOpen) {
        setIsOpen(true);
      }
      if (combinedItems.length > 0) {
        setActiveIndex((prev) =>
          prev <= 0 ? combinedItems.length - 1 : prev - 1,
        );
      }
      return;
    }

    if (event.key === "Enter") {
      if (
        isOpen &&
        activeIndex >= 0 &&
        activeIndex < combinedItems.length
      ) {
        event.preventDefault();
        const item = combinedItems[activeIndex];
        commitSelection(item.nodeId, event.shiftKey ? "append" : "open");
      }
    }
  };

  const trimmedQuery = query.trim();
  const activeOptionId =
    isOpen && activeIndex >= 0 && activeIndex < combinedItems.length
      ? `${optionIdPrefix}-${activeIndex}`
      : undefined;

  return (
    <div ref={containerRef} className="jump-search">
      <div className="jump-search__input-wrap">
        <span className="jump-search__icon" aria-hidden="true">
          <svg
            width="16"
            height="16"
            viewBox="0 0 24 24"
            fill="none"
            stroke="currentColor"
            strokeWidth="2"
            strokeLinecap="round"
            strokeLinejoin="round"
          >
            <circle cx="11" cy="11" r="8" />
            <line x1="21" y1="21" x2="16.65" y2="16.65" />
          </svg>
        </span>

        <input
          ref={inputRef}
          type="search"
          role="combobox"
          className="jump-search__input"
          aria-label="Citation jump and full-text search"
          aria-expanded={isOpen}
          aria-controls={listboxId}
          aria-autocomplete="list"
          aria-activedescendant={activeOptionId}
          placeholder="Jump (Ps 23:1, CCC 1384) or search..."
          value={query}
          onFocus={() => {
            setIsOpen(true);
            warmVersification();
          }}
          onChange={(event) => {
            setQuery(event.target.value);
            setIsOpen(true);
          }}
          onKeyDown={handleInputKeyDown}
        />

        {!query && (
          <kbd
            className="jump-search__kbd"
            title="Press / or Ctrl+K to focus"
            aria-hidden="true"
          >
            /
          </kbd>
        )}

        {query && (
          <button
            type="button"
            className="jump-search__clear"
            aria-label="Clear search query"
            onClick={() => {
              setQuery("");
              setJumpCandidates([]);
              setSearchOutcome(null);
              inputRef.current?.focus();
            }}
          >
            Clear
          </button>
        )}
      </div>

      {isOpen && (
        <div className="jump-search__dropdown">
          <div className="jump-search__controls">
            <div
              className="jump-control-row"
              role="group"
              aria-label="Versification scheme"
            >
              <span className="jump-control-label">Versification:</span>
              <div className="jump-pill-group">
                {SCHEME_OPTIONS.map((opt) => (
                  <button
                    key={opt.value}
                    type="button"
                    aria-pressed={schemeMode === opt.value}
                    className={`filter-pill ${
                      schemeMode === opt.value ? "filter-pill--active" : ""
                    }`}
                    onClick={() => setSchemeMode(opt.value)}
                  >
                    {opt.label}
                  </button>
                ))}
              </div>
            </div>

            <div
              className="jump-control-row"
              role="group"
              aria-label="Search work filter"
            >
              <span className="jump-control-label">Search Scope:</span>
              <div className="jump-pill-group">
                {WORK_FILTER_OPTIONS.map((opt) => (
                  <button
                    key={opt.value}
                    type="button"
                    aria-pressed={workFilter === opt.value}
                    className={`filter-pill ${
                      workFilter === opt.value ? "filter-pill--active" : ""
                    }`}
                    onClick={() => setWorkFilter(opt.value)}
                  >
                    {opt.label}
                  </button>
                ))}
              </div>
            </div>
          </div>

          {!trimmedQuery ? (
            <div className="jump-search__guide">
              <p className="jump-search__guide-title">
                Direct Citation Jump &amp; Public-Domain Search
              </p>
              <ul className="jump-search__guide-list">
                <li>
                  <strong>Scripture (Modern or Vulgate):</strong>{" "}
                  <code>Ps 23:1</code>, <code>1 Kings 16:1</code>,{" "}
                  <code>John vi. 54</code>, <code>Sir P:1</code>,{" "}
                  <code>Mal 4:5</code>
                </li>
                <li>
                  <strong>Catechisms:</strong> <code>CCC 1384</code>,{" "}
                  <code>Trent 2.4.25</code>, <code>Baltimore Q. 845</code>,{" "}
                  <code>Baltimore P.1</code>
                </li>
                <li>
                  <strong>Roman Missal:</strong>{" "}
                  <code>Missal Easter Sunday</code>, <code>Missal Aug 15</code>,{" "}
                  <code>Ordo Canon</code>, <code>Dies irae</code>
                </li>
                <li>
                  <strong>Full-Text Search:</strong> Enter keywords (such as{" "}
                  <code>bread of life</code>) across public-domain texts.
                </li>
              </ul>
              <p className="jump-search__guide-hint">
                Keyboard: <code>ArrowUp</code> / <code>ArrowDown</code> to
                select, <code>Enter</code> to open chain,{" "}
                <code>Shift+Enter</code> to append card, <code>Esc</code> to
                close.
              </p>
            </div>
          ) : (
            <div
              id={listboxId}
              role="listbox"
              aria-label="Citation jump and search results"
              className="jump-search__results"
            >
              {jumpCandidates.length > 0 && (
                <div className="jump-section">
                  <div className="jump-section__header">
                    <span className="jump-section__title">
                      Citation Jump ({jumpCandidates.length})
                    </span>
                    <span className="jump-section__meta">
                      Scheme:{" "}
                      {SCHEME_OPTIONS.find((s) => s.value === schemeMode)
                        ?.label ?? schemeMode}
                    </span>
                  </div>

                  {jumpCandidates.map((cand, idx) => {
                    const flatIndex = idx;
                    const isActive = flatIndex === activeIndex;
                    const workMeta = getWorkDisplayMeta(
                      cand.work,
                      cand.workTitle,
                    );
                    const badgeText = cand.isExternal
                      ? "CCC Index"
                      : cand.work === "douay-rheims"
                        ? cand.matchedScheme === "modern"
                          ? "Modern -> DR"
                          : "Douay-Rheims"
                        : workMeta.badgeLabel;

                    return (
                      <div
                        key={cand.id}
                        id={`${optionIdPrefix}-${flatIndex}`}
                        ref={(el) => {
                          optionRefs.current[flatIndex] = el;
                        }}
                        role="option"
                        aria-selected={isActive}
                        className={`jump-option jump-option--${cand.work} ${
                          isActive ? "jump-option--active" : ""
                        }`}
                      >
                        <button
                          type="button"
                          className="jump-option__primary"
                          onMouseEnter={() => setActiveIndex(flatIndex)}
                          onClick={(event) =>
                            commitSelection(
                              cand.nodeId,
                              event.shiftKey ? "append" : "open",
                            )
                          }
                        >
                          <span className="jump-option__top">
                            <span className="jump-option__label">
                              {cand.label}
                            </span>
                            <span
                              className={`jump-option__badge ${
                                cand.isExternal
                                  ? "jump-option__badge--external"
                                  : cand.work === "douay-rheims"
                                    ? "jump-option__badge--scripture"
                                    : "jump-option__badge--magisterial"
                              }`}
                            >
                              {badgeText}
                            </span>
                          </span>
                          {cand.secondaryLabel && (
                            <span className="jump-option__sub">
                              {cand.secondaryLabel}
                            </span>
                          )}
                          {cand.schemeNote && (
                            <span className="jump-option__note">
                              {cand.schemeNote}
                            </span>
                          )}
                        </button>

                        {hasActiveChain && (
                          <button
                            type="button"
                            className="btn btn--sm jump-option__append"
                            aria-label={`Append ${cand.label} to study chain`}
                            title="Append as new card to right (Shift+Enter)"
                            onClick={() =>
                              commitSelection(cand.nodeId, "append")
                            }
                          >
                            + Card
                          </button>
                        )}
                      </div>
                    );
                  })}
                </div>
              )}

              {trimmedQuery.length >= 2 && (
                <div className="jump-section">
                  <div className="jump-section__header">
                    <span className="jump-section__title">
                      Full-Text Search (Public Domain)
                    </span>
                    <span className="jump-section__meta">
                      {WORK_FILTER_OPTIONS.find((w) => w.value === workFilter)
                        ?.label ?? "All Public-Domain Works"}
                    </span>
                  </div>

                  {searchLoading && (
                    <p className="jump-search__status" role="status">
                      Searching public-domain works...
                    </p>
                  )}

                  {!searchLoading &&
                    searchOutcome?.status === "unavailable" && (
                      <p
                        className="jump-search__status jump-search__status--notice"
                        role="status"
                      >
                        {searchOutcome.message}
                      </p>
                    )}

                  {!searchLoading && searchOutcome?.status === "error" && (
                    <p
                      className="jump-search__status jump-search__status--error"
                      role="alert"
                    >
                      {searchOutcome.message}
                    </p>
                  )}

                  {!searchLoading &&
                    searchOutcome?.status === "ready" &&
                    searchHits.length === 0 &&
                    jumpCandidates.length === 0 && (
                      <p className="jump-search__status">
                        No matching citations or public-domain passages for "
                        {trimmedQuery}".
                      </p>
                    )}

                  {!searchLoading &&
                    searchOutcome?.status === "ready" &&
                    searchHits.length === 0 &&
                    jumpCandidates.length > 0 && (
                      <p className="jump-search__status">
                        No public-domain full-text excerpts matched "
                        {trimmedQuery}" under the active filter.
                      </p>
                    )}

                  {searchHits.map((hit, idx) => {
                    const flatIndex = jumpCandidates.length + idx;
                    const isActive = flatIndex === activeIndex;
                    const workMeta = getWorkDisplayMeta(
                      hit.work,
                      hit.workTitle,
                    );

                    return (
                      <div
                        key={hit.id}
                        id={`${optionIdPrefix}-${flatIndex}`}
                        ref={(el) => {
                          optionRefs.current[flatIndex] = el;
                        }}
                        role="option"
                        aria-selected={isActive}
                        className={`jump-option jump-option--${hit.work} ${
                          isActive ? "jump-option--active" : ""
                        }`}
                      >
                        <button
                          type="button"
                          className="jump-option__primary"
                          onMouseEnter={() => setActiveIndex(flatIndex)}
                          onClick={(event) =>
                            commitSelection(
                              hit.nodeId,
                              event.shiftKey ? "append" : "open",
                            )
                          }
                        >
                          <span className="jump-option__top">
                            <span className="jump-option__label">
                              {hit.title}
                            </span>
                            <span
                              className={`jump-option__badge ${
                                hit.work === "douay-rheims"
                                  ? "jump-option__badge--scripture"
                                  : "jump-option__badge--magisterial"
                              }`}
                            >
                              {workMeta.badgeLabel}
                            </span>
                          </span>
                          <span className="jump-option__sub">
                            {hit.chunkTitle && hit.chunkTitle !== hit.title
                              ? `${hit.chunkTitle} | ${hit.nodeId}`
                              : hit.nodeId}
                          </span>
                          {hit.excerptHtml && (
                            <span className="jump-option__excerpt">
                              <HighlightedExcerpt html={hit.excerptHtml} />
                            </span>
                          )}
                        </button>

                        {hasActiveChain && (
                          <button
                            type="button"
                            className="btn btn--sm jump-option__append"
                            aria-label={`Append ${hit.title} to study chain`}
                            title="Append as new card to right (Shift+Enter)"
                            onClick={() =>
                              commitSelection(hit.nodeId, "append")
                            }
                          >
                            + Card
                          </button>
                        )}
                      </div>
                    );
                  })}

                  <p className="jump-search__copyright-note">
                    Full-text search covers public-domain works only
                    (REQ-ARCH-03). Type <code>CCC &lt;paragraph&gt;</code> to
                    jump to the CCC citation index.
                  </p>
                </div>
              )}
            </div>
          )}
        </div>
      )}
    </div>
  );
}
