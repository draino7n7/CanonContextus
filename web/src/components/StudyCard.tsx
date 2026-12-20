import { useCallback, useEffect, useRef, useState } from "react";
import type { StaticDataClient } from "../data/client";
import {
  applyReaderSettingsToDocument,
  getInitialReaderSettings,
  persistReaderSettings,
  type ReaderSettings,
} from "../lib/readerSettings";
import { useChunkLoader } from "../lib/useChunkLoader";
import { getWorkDisplayMeta, type CardSummaryInfo } from "../lib/workMeta";
import { LinkDrawer } from "./LinkDrawer";
import { ChunkBody } from "./renderers/ChunkBody";

export interface StudyCardProps {
  canonicalId: string;
  cardIndex: number;
  isActive: boolean;
  isCollapsedLeft?: boolean;
  cardRef?: (el: HTMLElement | null) => void;
  client: StaticDataClient;
  readerSettings?: ReaderSettings;
  onChangeReaderSettings?: (next: ReaderSettings) => void;
  onActivate: (index: number) => void;
  onClose: (index: number) => void;
  onReplaceNode: (index: number, nodeId: string) => void;
  onOpenAfterCard: (index: number, nodeId: string) => void;
  onSummaryLoaded?: (canonicalId: string, summary: CardSummaryInfo) => void;
}

export function StudyCard({
  canonicalId,
  cardIndex,
  isActive,
  isCollapsedLeft = false,
  cardRef,
  client,
  readerSettings: controlledSettings,
  onChangeReaderSettings,
  onActivate,
  onClose,
  onReplaceNode,
  onOpenAfterCard,
  onSummaryLoaded,
}: StudyCardProps) {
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
    cardIndex,
    client,
    onReplaceNode,
    onSummaryLoaded,
  });

  const bodyRef = useRef<HTMLDivElement | null>(null);
  const focusedElRef = useRef<HTMLElement | null>(null);

  const setFocusedElement = useCallback((el: HTMLElement | null) => {
    focusedElRef.current = el;
  }, []);

  useEffect(() => {
    if (state.status !== "ready" || !focusedElRef.current) {
      return;
    }
    const container = bodyRef.current;
    const target = focusedElRef.current;
    if (container && container.clientHeight > 0) {
      const delta =
        target.getBoundingClientRect().top -
        container.getBoundingClientRect().top;
      container.scrollTop = Math.max(0, container.scrollTop + delta - 16);
      return;
    }
    if (container && typeof container.scrollTop === "number") {
      container.scrollTop = Math.max(0, target.offsetTop - 20);
      return;
    }
    target.scrollIntoView?.({ block: "nearest" });
  }, [state.status, state.route?.focusNodeId]);

  const chunk = state.chunk;
  const focusNodeId = state.route?.focusNodeId ?? canonicalId;
  const workMeta = getWorkDisplayMeta(
    chunk?.work ?? workHint,
    chunk?.work_title,
  );

  const focusedNode = chunk?.nodes.find((n) => n.id === focusNodeId);
  const focusedNodeLabel = focusedNode?.label ?? chunk?.title ?? canonicalId;
  const focusedLinksCount = focusedNode
    ? focusedNode.outgoing_count + focusedNode.backlink_count
    : (chunk?.outgoing_count ?? 0) + (chunk?.backlink_count ?? 0);

  return (
    <article
      ref={cardRef}
      data-card-index={cardIndex}
      className={`study-card study-card--${chunk?.work ?? workHint} ${
        isActive ? "study-card--active" : ""
      } ${isCollapsedLeft ? "study-card--scrolled-left" : ""}`}
      aria-label={chunk ? `${chunk.work_title}: ${chunk.title}` : canonicalId}
      onClick={() => onActivate(cardIndex)}
    >
      <header className="study-card__header">
        <div className="study-card__top-row">
          <div className="study-card__title-block">
            <div className="study-card__badge-row">
              <span className="study-card__work-label">
                {chunk ? chunk.work_title : workMeta.badgeLabel}
              </span>
              {chunk?.text_status === "external_copyrighted" && (
                <span className="status-badge status-badge--external">
                  External Index
                </span>
              )}
            </div>
            <h2 className="study-card__title">
              {chunk ? chunk.title : canonicalId}
            </h2>
          </div>
          <button
            type="button"
            className="btn btn--sm study-card__close-btn"
            aria-label={`Close ${chunk?.title ?? canonicalId}`}
            title="Close card"
            onClick={(event) => {
              event.stopPropagation();
              onClose(cardIndex);
            }}
          >
            <span aria-hidden="true">X</span>
          </button>
        </div>

        {chunk && "dual_label" in chunk && chunk.dual_label && (
          <p className="study-card__dual">{chunk.dual_label}</p>
        )}

        {chunk && <p className="study-card__breadcrumb">{chunk.breadcrumb}</p>}

        {chunk && (
          <div className="study-card__controls">
            <div className="study-card__nav-group">
              <button
                type="button"
                className="btn btn--sm"
                disabled={!chunk.prev_chunk_id || stepLoading}
                onClick={(event) => {
                  event.stopPropagation();
                  void handleStepChunk(chunk.prev_chunk_id);
                }}
              >
                Prev
              </button>
              <button
                type="button"
                className="btn btn--sm"
                disabled={!chunk.next_chunk_id || stepLoading}
                onClick={(event) => {
                  event.stopPropagation();
                  void handleStepChunk(chunk.next_chunk_id);
                }}
              >
                Next
              </button>
            </div>

            <div className="study-card__meta-actions">
              <button
                type="button"
                className={`btn btn--sm ${
                  activeLinksTarget?.nodeId === focusNodeId
                    ? "btn--primary"
                    : "btn--quiet"
                }`}
                disabled={focusedLinksCount === 0}
                aria-expanded={activeLinksTarget?.nodeId === focusNodeId}
                onClick={(event) => {
                  event.stopPropagation();
                  handleInspectLinks(focusNodeId, focusedNodeLabel);
                }}
              >
                Links ({focusedLinksCount})
              </button>
            </div>
          </div>
        )}
      </header>

      <div ref={bodyRef} className="study-card__body">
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
                onClick={(event) => {
                  event.stopPropagation();
                  onClose(cardIndex);
                }}
              >
                Dismiss Card
              </button>
            </div>
          </div>
        )}

        {state.status === "ready" && chunk && (
          <ChunkBody
            chunk={chunk}
            cardIndex={cardIndex}
            focusNodeId={focusNodeId}
            activeLinksNodeId={activeLinksTarget?.nodeId ?? null}
            readerSettings={readerSettings}
            onChangeReaderSettings={handleChangeSettings}
            setFocusedElement={setFocusedElement}
            onFocusNode={handleFocusNode}
            onOpenAfterCard={onOpenAfterCard}
            onInspectLinks={handleInspectLinks}
          />
        )}
      </div>

      {state.status === "ready" && chunk && activeLinksTarget && (
        <LinkDrawer
          work={chunk.work}
          chunkId={chunk.chunk_id}
          targetNodeId={activeLinksTarget.nodeId}
          targetLabel={activeLinksTarget.label}
          cardIndex={cardIndex}
          client={client}
          onOpenAfterCard={onOpenAfterCard}
          onClose={closeLinks}
        />
      )}
    </article>
  );
}
