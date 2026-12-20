import { useCallback, useEffect, useRef, useState } from "react";
import type { StaticDataClient } from "../data/client";
import {
  applyReaderSettingsToDocument,
  getInitialReaderSettings,
  persistReaderSettings,
  type ReaderSettings,
} from "../lib/readerSettings";
import { useChunkLoader } from "../lib/useChunkLoader";
import { getWorkDisplayMeta } from "../lib/workMeta";
import { LinkDrawer } from "./LinkDrawer";
import { ReaderAppearanceMenu } from "./ReaderAppearanceMenu";
import { ChunkBody } from "./renderers/ChunkBody";

export interface ReadBookFrameProps {
  chain: readonly string[];
  activeIndex: number;
  client: StaticDataClient;
  readerSettings?: ReaderSettings;
  onChangeReaderSettings?: (next: ReaderSettings) => void;
  onOpenToc?: (work: string) => void;
  onReplaceNode: (index: number, nodeId: string) => void;
  onOpenAfterCard: (index: number, nodeId: string) => void;
  onCloseCard: (index: number) => void;
  onClearChain: () => void;
  onReturnToStudyMode: () => void;
}

export function ReadBookFrame({
  chain,
  activeIndex,
  client,
  readerSettings: controlledSettings,
  onChangeReaderSettings,
  onOpenToc,
  onReplaceNode,
  onOpenAfterCard,
  onCloseCard,
  onClearChain,
  onReturnToStudyMode,
}: ReadBookFrameProps) {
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

  const safeActiveIndex =
    chain.length > 0 ? Math.max(0, Math.min(activeIndex, chain.length - 1)) : 0;
  const canonicalId = chain[safeActiveIndex] ?? "";

  const {
    state,
    workHint,
    stepLoading,
    activeLinksTarget,
    handleStepChunk,
    handleFocusNode,
    handleInspectLinks,
    closeLinks,
  } = useChunkLoader({
    canonicalId,
    cardIndex: safeActiveIndex,
    client,
    onReplaceNode,
  });

  const bookTopRef = useRef<HTMLElement | null>(null);
  const focusedElRef = useRef<HTMLElement | null>(null);
  const prevChunkKeyRef = useRef<string | null>(null);

  const setFocusedElement = useCallback((el: HTMLElement | null) => {
    focusedElRef.current = el;
  }, []);

  useEffect(() => {
    if (state.status !== "ready" || !state.chunk) {
      return;
    }
    const chunkKey = `${state.chunk.work}:${state.chunk.chunk_id}`;
    const chunkChanged =
      prevChunkKeyRef.current !== null && prevChunkKeyRef.current !== chunkKey;
    prevChunkKeyRef.current = chunkKey;

    const focusNodeId = state.route?.focusNodeId ?? canonicalId;
    const isNonFirstFocus =
      Boolean(state.chunk.nodes[0]?.id) &&
      state.chunk.nodes[0].id !== focusNodeId;

    if (isNonFirstFocus && focusedElRef.current) {
      focusedElRef.current.scrollIntoView?.({
        behavior: "smooth",
        block: "center",
      });
    } else if (chunkChanged) {
      bookTopRef.current?.scrollIntoView?.({
        behavior: "smooth",
        block: "start",
      });
    }
  }, [state.status, state.chunk, state.route?.focusNodeId, canonicalId]);

  const chunk = state.chunk;
  const focusNodeId = state.route?.focusNodeId ?? canonicalId;
  const workMeta = getWorkDisplayMeta(
    chunk?.work ?? workHint,
    chunk?.work_title,
  );

  const renderChapterNav = (position: "top" | "bottom") => {
    if (!chunk) {
      return null;
    }
    const navLabel =
      position === "top"
        ? "Chapter Navigation (Top)"
        : "Chapter Navigation (Bottom)";
    return (
      <nav
        className={`read-book__nav read-book__nav--${position}`}
        aria-label={navLabel}
      >
        <button
          type="button"
          className="btn btn--sm read-book__nav-btn"
          disabled={!chunk.prev_chunk_id || stepLoading}
          onClick={() => {
            void handleStepChunk(chunk.prev_chunk_id);
          }}
        >
          <span aria-hidden="true">&lsaquo;</span> Previous
        </button>

        {position === "bottom" && onOpenToc && (
          <button
            type="button"
            className="btn btn--quiet btn--sm read-book__toc-btn"
            onClick={() => onOpenToc(chunk.work)}
          >
            Chapters
          </button>
        )}

        <button
          type="button"
          className="btn btn--sm read-book__nav-btn"
          disabled={!chunk.next_chunk_id || stepLoading}
          onClick={() => {
            void handleStepChunk(chunk.next_chunk_id);
          }}
        >
          Next <span aria-hidden="true">&rsaquo;</span>
        </button>
      </nav>
    );
  };

  return (
    <section className="read-book-shell" aria-label="Single-Column Book Reader">
      {chain.length > 1 && (
        <div
          className="read-book__chain-bar"
          role="region"
          aria-label="Active Study Chain Context"
        >
          <span className="read-book__chain-status">
            Viewing card {safeActiveIndex + 1} of {chain.length} from your study
            chain
          </span>
          <button
            type="button"
            className="btn btn--quiet btn--sm"
            onClick={onReturnToStudyMode}
          >
            Return to Study Chain
          </button>
        </div>
      )}

      <article
        ref={bookTopRef}
        data-font-size={readerSettings.fontSize}
        data-missal-language={readerSettings.missalLanguage}
        className={`read-book__paper read-book__paper--${chunk?.work ?? workHint}`}
        aria-label={chunk ? `${chunk.work_title}: ${chunk.title}` : canonicalId}
      >
        <header className="read-book__header">
          <div className="read-book__meta-row">
            <div className="read-book__work-meta">
              <span className="read-book__work-label">
                {chunk ? chunk.work_title : workMeta.badgeLabel}
              </span>
              {chunk?.text_status === "external_copyrighted" && (
                <span className="status-badge status-badge--external">
                  External Index
                </span>
              )}
            </div>
            <div className="read-book__header-actions">
              <button
                type="button"
                className="btn btn--quiet btn--sm"
                onClick={onClearChain}
              >
                All Books
              </button>
              <ReaderAppearanceMenu
                settings={readerSettings}
                onChangeSettings={handleChangeSettings}
              />
            </div>
          </div>

          <h1 className="read-book__title">
            {chunk ? chunk.title : canonicalId}
          </h1>

          {chunk && "dual_label" in chunk && chunk.dual_label && (
            <p className="read-book__dual">{chunk.dual_label}</p>
          )}

          {chunk && <p className="read-book__breadcrumb">{chunk.breadcrumb}</p>}

          {renderChapterNav("top")}
        </header>

        <div className="read-book__body">
          {state.status === "loading" && (
            <p className="study-card__state" role="status">
              Loading {canonicalId}...
            </p>
          )}

          {state.status === "error" && (
            <div className="study-card__error" role="alert">
              <span>{state.errorMessage}</span>
              <div>
                <button
                  type="button"
                  className="btn btn--sm"
                  onClick={() => onCloseCard(safeActiveIndex)}
                >
                  {chain.length > 1
                    ? "Dismiss Passage"
                    : "Return to Bookshelf"}
                </button>
              </div>
            </div>
          )}

          {state.status === "ready" && chunk && (
            <ChunkBody
              chunk={chunk}
              cardIndex={safeActiveIndex}
              focusNodeId={focusNodeId}
              activeLinksNodeId={activeLinksTarget?.nodeId ?? null}
              mode="read"
              readerSettings={readerSettings}
              onChangeReaderSettings={handleChangeSettings}
              setFocusedElement={setFocusedElement}
              onFocusNode={handleFocusNode}
              onOpenAfterCard={onOpenAfterCard}
              onInspectLinks={handleInspectLinks}
              onSwitchToStudyMode={onReturnToStudyMode}
            />
          )}
        </div>

        {state.status === "ready" && chunk && activeLinksTarget && (
          <LinkDrawer
            work={chunk.work}
            chunkId={chunk.chunk_id}
            targetNodeId={activeLinksTarget.nodeId}
            targetLabel={activeLinksTarget.label}
            cardIndex={safeActiveIndex}
            client={client}
            onOpenAfterCard={onOpenAfterCard}
            onClose={closeLinks}
          />
        )}

        {state.status === "ready" && chunk && (
          <footer className="read-book__footer">{renderChapterNav("bottom")}</footer>
        )}
      </article>
    </section>
  );
}
