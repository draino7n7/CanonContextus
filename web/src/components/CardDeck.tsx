import { useCallback, useEffect, useRef, useState } from "react";
import type { StaticDataClient } from "../data/client";
import {
  applyReaderSettingsToDocument,
  getInitialReaderSettings,
  persistReaderSettings,
  type ReaderSettings,
} from "../lib/readerSettings";
import {
  formatFallbackCardSummary,
  type CardSummaryInfo,
} from "../lib/workMeta";
import { StudyCard } from "./StudyCard";

export interface CardDeckProps {
  chain: readonly string[];
  activeIndex: number;
  client: StaticDataClient;
  readerSettings?: ReaderSettings;
  onChangeReaderSettings?: (next: ReaderSettings) => void;
  onActivate: (index: number) => void;
  onCloseCard: (index: number) => void;
  onReplaceNode: (index: number, nodeId: string) => void;
  onOpenAfterCard: (index: number, nodeId: string) => void;
  onClearChain: () => void;
}

function isHorizontalScrollMode(track: HTMLDivElement): boolean {
  if (typeof window !== "undefined" && window.innerWidth <= 767) {
    return false;
  }
  return track.scrollWidth > track.clientWidth + 4;
}

export function CardDeck({
  chain,
  activeIndex,
  client,
  readerSettings: controlledSettings,
  onChangeReaderSettings,
  onActivate,
  onCloseCard,
  onReplaceNode,
  onOpenAfterCard,
  onClearChain,
}: CardDeckProps) {
  const [internalSettings, setInternalSettings] = useState<ReaderSettings>(() =>
    getInitialReaderSettings(),
  );
  const readerSettings = controlledSettings ?? internalSettings;

  const handleChangeSettings = useCallback(
    (next: ReaderSettings) => {
      if (onChangeReaderSettings) {
        onChangeReaderSettings(next);
        return;
      }
      setInternalSettings(next);
      persistReaderSettings(next);
      applyReaderSettingsToDocument(next);
    },
    [onChangeReaderSettings],
  );

  const trackRef = useRef<HTMLDivElement | null>(null);
  const cardRefs = useRef<Array<HTMLElement | null>>([]);
  const [collapsedLeft, setCollapsedLeft] = useState<number[]>([]);
  const [summaries, setSummaries] = useState<Record<string, CardSummaryInfo>>(
    {},
  );
  const prevChainRef = useRef<readonly string[]>([]);
  const prevActiveRef = useRef<number>(-1);

  const handleSummaryLoaded = useCallback(
    (canonicalId: string, summary: CardSummaryInfo) => {
      setSummaries((prev) => {
        const existing = prev[canonicalId];
        if (
          existing &&
          existing.work === summary.work &&
          existing.passageLabel === summary.passageLabel &&
          existing.fullTitle === summary.fullTitle
        ) {
          return prev;
        }
        return { ...prev, [canonicalId]: summary };
      });
    },
    [],
  );

  const computeCollapsedLeft = useCallback(() => {
    const track = trackRef.current;
    if (!track || !isHorizontalScrollMode(track)) {
      setCollapsedLeft((prev) => (prev.length === 0 ? prev : []));
      return;
    }

    const trackRect = track.getBoundingClientRect();
    const useDomRect = trackRect.width > 0;
    const nextCollapsed: number[] = [];

    for (let i = 0; i < chain.length; i += 1) {
      const cardEl = cardRefs.current[i];
      if (!cardEl) {
        continue;
      }
      if (useDomRect) {
        const cardRect = cardEl.getBoundingClientRect();
        if (cardRect.width <= 0) {
          continue;
        }
        const hiddenLeft = trackRect.left - cardRect.left;
        if (hiddenLeft > cardRect.width * 0.4) {
          nextCollapsed.push(i);
        }
      } else if (cardEl.offsetWidth > 0) {
        const hiddenLeft = track.scrollLeft - cardEl.offsetLeft;
        if (hiddenLeft > cardEl.offsetWidth * 0.4) {
          nextCollapsed.push(i);
        }
      }
    }

    setCollapsedLeft((prev) => {
      if (
        prev.length === nextCollapsed.length &&
        prev.every((val, idx) => val === nextCollapsed[idx])
      ) {
        return prev;
      }
      return nextCollapsed;
    });
  }, [chain.length]);

  const scrollToCard = useCallback(
    (targetIdx: number, alignLeft = false) => {
      const track = trackRef.current;
      const cardEl = cardRefs.current[targetIdx];
      if (!cardEl) {
        return;
      }

      if (typeof window !== "undefined" && window.innerWidth <= 767) {
        cardEl.scrollIntoView?.({ behavior: "smooth", block: "start" });
        return;
      }

      if (!track) {
        return;
      }

      const trackRect = track.getBoundingClientRect();
      const cardRect = cardEl.getBoundingClientRect();
      const useDomRect = trackRect.width > 0 && cardRect.width > 0;

      const cardLeft = useDomRect
        ? cardRect.left - trackRect.left + track.scrollLeft
        : cardEl.offsetLeft;
      const cardWidth = useDomRect ? cardRect.width : cardEl.offsetWidth;
      const cardRight = cardLeft + cardWidth;

      let nextLeft: number | null = null;
      if (alignLeft) {
        nextLeft = Math.max(0, cardLeft - 8);
      } else if (cardLeft < track.scrollLeft) {
        nextLeft = Math.max(0, cardLeft - 8);
      } else if (
        track.clientWidth > 0 &&
        cardRight > track.scrollLeft + track.clientWidth
      ) {
        nextLeft = Math.max(0, cardRight - track.clientWidth + 12);
      }

      if (nextLeft !== null) {
        if (typeof track.scrollTo === "function") {
          track.scrollTo({ left: nextLeft, behavior: "smooth" });
        } else {
          track.scrollLeft = nextLeft;
        }
        window.setTimeout(computeCollapsedLeft, 320);
      }
    },
    [computeCollapsedLeft],
  );

  useEffect(() => {
    const track = trackRef.current;
    if (!track) {
      return;
    }

    let rafId = 0;
    const scheduleMeasure = () => {
      if (rafId) {
        window.cancelAnimationFrame(rafId);
      }
      rafId = window.requestAnimationFrame(() => {
        rafId = 0;
        computeCollapsedLeft();
      });
    };

    const handleScroll = () => {
      computeCollapsedLeft();
    };

    track.addEventListener("scroll", handleScroll, { passive: true });
    window.addEventListener("resize", scheduleMeasure);

    let observer: ResizeObserver | null = null;
    if (typeof ResizeObserver !== "undefined") {
      observer = new ResizeObserver(scheduleMeasure);
      observer.observe(track);
    }

    scheduleMeasure();

    return () => {
      track.removeEventListener("scroll", handleScroll);
      window.removeEventListener("resize", scheduleMeasure);
      if (observer) {
        observer.disconnect();
      }
      if (rafId) {
        window.cancelAnimationFrame(rafId);
      }
    };
  }, [computeCollapsedLeft]);

  useEffect(() => {
    cardRefs.current = cardRefs.current.slice(0, chain.length);

    const prevChain = prevChainRef.current;
    const prevActive = prevActiveRef.current;
    const chainChanged =
      prevChain.length !== chain.length ||
      prevChain.some((item, idx) => item !== chain[idx]);
    const activeChanged = prevActive !== activeIndex;

    prevChainRef.current = chain;
    prevActiveRef.current = activeIndex;

    const isInitialZeroMount = prevActive === -1 && activeIndex === 0;
    if ((chainChanged || activeChanged) && activeIndex >= 0 && !isInitialZeroMount) {
      scrollToCard(activeIndex, false);
    }
    computeCollapsedLeft();
  }, [chain, activeIndex, scrollToCard, computeCollapsedLeft]);

  const handleSelectChainCard = (idx: number, alignLeft = false) => {
    onActivate(idx);
    scrollToCard(idx, alignLeft);
  };

  const collapsedSet = new Set(collapsedLeft);

  return (
    <section className="study-deck-region" aria-label="Study Chain Reader">
      <div className="study-deck-toolbar">
        <div className="chain-breadcrumbs" aria-label="Open Study Cards">
          {chain.map((nodeId, idx) => {
            const summary =
              summaries[nodeId] ?? formatFallbackCardSummary(nodeId);
            const isCollapsed = collapsedSet.has(idx);
            return (
              <button
                key={`${idx}-${nodeId}`}
                type="button"
                className={`chain-crumb chain-crumb--${summary.work} ${
                  idx === activeIndex ? "chain-crumb--active" : ""
                } ${isCollapsed ? "chain-crumb--collapsed" : ""}`}
                aria-current={idx === activeIndex ? "step" : undefined}
                title={summary.fullTitle}
                onClick={() => handleSelectChainCard(idx, isCollapsed)}
              >
                <span className="chain-crumb__idx">{idx + 1}.</span>{" "}
                <span className="chain-crumb__work">
                  {summary.shortWorkLabel}
                </span>
                <span className="chain-crumb__sep" aria-hidden="true">
                  {" | "}
                </span>
                <span className="chain-crumb__passage">
                  {summary.passageLabel}
                </span>
              </button>
            );
          })}
        </div>

        <div className="study-deck-toolbar__actions">
          <button
            type="button"
            className="btn btn--quiet btn--sm"
            onClick={onClearChain}
          >
            Close All
          </button>
        </div>
      </div>

      <div className="study-deck-viewport">
        {collapsedLeft.length > 0 && (
          <aside
            className="deck-spines"
            aria-label="Collapsed Off-Screen Cards"
          >
            {collapsedLeft.map((cardIdx) => {
              const nodeId = chain[cardIdx];
              if (!nodeId) {
                return null;
              }
              const summary =
                summaries[nodeId] ?? formatFallbackCardSummary(nodeId);
              return (
                <button
                  key={`spine-${cardIdx}-${nodeId}`}
                  type="button"
                  className={`deck-spine deck-spine--${summary.work} ${
                    cardIdx === activeIndex ? "deck-spine--active" : ""
                  }`}
                  title={`Scroll back to ${summary.fullTitle}`}
                  aria-label={`Scroll back to card ${cardIdx + 1}: ${summary.shortWorkLabel} | ${summary.passageLabel}`}
                  onClick={() => handleSelectChainCard(cardIdx, true)}
                >
                  <span className="deck-spine__index">{cardIdx + 1}</span>
                  <span className="deck-spine__label">
                    {summary.shortWorkLabel} | {summary.passageLabel}
                  </span>
                </button>
              );
            })}
          </aside>
        )}

        <div
          ref={trackRef}
          className="study-deck-track"
          aria-label="Horizontal Card Deck"
        >
          {chain.map((nodeId, idx) => (
            <StudyCard
              key={`slot-${idx}`}
              canonicalId={nodeId}
              cardIndex={idx}
              isActive={idx === activeIndex}
              isCollapsedLeft={collapsedSet.has(idx)}
              cardRef={(el) => {
                cardRefs.current[idx] = el;
              }}
              client={client}
              readerSettings={readerSettings}
              onChangeReaderSettings={handleChangeSettings}
              onActivate={onActivate}
              onClose={onCloseCard}
              onReplaceNode={onReplaceNode}
              onOpenAfterCard={onOpenAfterCard}
              onSummaryLoaded={handleSummaryLoaded}
            />
          ))}
        </div>
      </div>
    </section>
  );
}
