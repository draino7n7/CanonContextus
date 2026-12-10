import { useCallback, useEffect, useRef, useState } from "react";
import type { StaticDataClient } from "../data/client";
import { splitCanonicalNodeId } from "../lib/hashRouter";
import {
  formatCardSummaryFromChunk,
  getWorkDisplayMeta,
  type CardSummaryInfo,
} from "../lib/workMeta";
import type {
  BaltimoreCatechismChunkData,
  CatechismCccChunkData,
  CatechismOfTrentChunkData,
  ChapterChunkData,
  GenericPublicDomainChunkData,
  ReaderChunkData,
  ResolvedNodeRoute,
} from "../types/corpus";
import { LinkDrawer } from "./LinkDrawer";
import { RichText } from "./RichText";
import { BaltimoreCatechismRenderer } from "./renderers/BaltimoreCatechismRenderer";
import { CatechismCccRenderer } from "./renderers/CatechismCccRenderer";
import { CatechismOfTrentRenderer } from "./renderers/CatechismOfTrentRenderer";
import { DouayRheimsRenderer } from "./renderers/DouayRheimsRenderer";
import { CitationChipList, NodeLinkBadge } from "./renderers/RendererShared";

export interface StudyCardProps {
  canonicalId: string;
  cardIndex: number;
  isActive: boolean;
  isCollapsedLeft?: boolean;
  cardRef?: (el: HTMLElement | null) => void;
  client: StaticDataClient;
  onActivate: (index: number) => void;
  onClose: (index: number) => void;
  onReplaceNode: (index: number, nodeId: string) => void;
  onOpenAfterCard: (index: number, nodeId: string) => void;
  onSummaryLoaded?: (canonicalId: string, summary: CardSummaryInfo) => void;
}

interface CardLoadState {
  status: "loading" | "ready" | "error";
  route: ResolvedNodeRoute | null;
  chunk: ReaderChunkData | null;
  errorMessage: string | null;
}

interface ActiveLinksTarget {
  nodeId: string;
  label: string;
}

function isChapterChunk(chunk: ReaderChunkData): chunk is ChapterChunkData {
  return (
    chunk.work === "douay-rheims" &&
    "versification" in chunk &&
    "book" in chunk
  );
}

function isBaltimoreChunk(
  chunk: ReaderChunkData,
): chunk is BaltimoreCatechismChunkData {
  return chunk.work === "baltimore-catechism" && "lesson" in chunk;
}

function isTrentChunk(
  chunk: ReaderChunkData,
): chunk is CatechismOfTrentChunkData {
  return (
    chunk.work === "catechism-of-trent" &&
    "part" in chunk &&
    "chapter" in chunk
  );
}

function isExternalChunk(
  chunk: ReaderChunkData,
): chunk is CatechismCccChunkData {
  return chunk.text_status === "external_copyrighted";
}

export function StudyCard({
  canonicalId,
  cardIndex,
  isActive,
  isCollapsedLeft = false,
  cardRef,
  client,
  onActivate,
  onClose,
  onReplaceNode,
  onOpenAfterCard,
  onSummaryLoaded,
}: StudyCardProps) {
  const [state, setState] = useState<CardLoadState>({
    status: "loading",
    route: null,
    chunk: null,
    errorMessage: null,
  });
  const [stepLoading, setStepLoading] = useState<boolean>(false);
  const [activeLinksTarget, setActiveLinksTarget] =
    useState<ActiveLinksTarget | null>(null);

  const bodyRef = useRef<HTMLDivElement | null>(null);
  const focusedElRef = useRef<HTMLDivElement | null>(null);
  const chunkRef = useRef<ReaderChunkData | null>(null);
  chunkRef.current = state.chunk;

  const setFocusedElement = useCallback((el: HTMLDivElement | null) => {
    focusedElRef.current = el;
  }, []);

  const parsedId = splitCanonicalNodeId(canonicalId);
  const workHint = parsedId?.work ?? "unknown";

  useEffect(() => {
    let cancelled = false;
    const currentChunk = chunkRef.current;
    const isSameWorkHint = currentChunk?.work === workHint;

    if (!isSameWorkHint) {
      setState({
        status: "loading",
        route: null,
        chunk: null,
        errorMessage: null,
      });
      setActiveLinksTarget(null);
    }

    client
      .resolveNodeRoute(canonicalId)
      .then(async (route) => {
        if (cancelled) {
          return;
        }
        const loadedChunk = chunkRef.current;
        if (
          loadedChunk &&
          loadedChunk.work === route.work &&
          loadedChunk.chunk_id === route.chunkId
        ) {
          setState({
            status: "ready",
            route,
            chunk: loadedChunk,
            errorMessage: null,
          });
          onSummaryLoaded?.(
            canonicalId,
            formatCardSummaryFromChunk(loadedChunk, route.focusNodeId),
          );
          return;
        }

        setState((prev) => ({
          status: "loading",
          route: prev.route,
          chunk: null,
          errorMessage: null,
        }));
        setActiveLinksTarget(null);

        const chunk = await client.getChunk(route.work, route.chunkId);
        if (cancelled) {
          return;
        }
        setState({
          status: "ready",
          route,
          chunk,
          errorMessage: null,
        });
        onSummaryLoaded?.(
          canonicalId,
          formatCardSummaryFromChunk(chunk, route.focusNodeId),
        );
      })
      .catch((err: unknown) => {
        if (cancelled) {
          return;
        }
        const message =
          err instanceof Error
            ? err.message
            : `Unable to load passage "${canonicalId}".`;
        setState({
          status: "error",
          route: null,
          chunk: null,
          errorMessage: message,
        });
      });

    return () => {
      cancelled = true;
    };
  }, [canonicalId, workHint, client, onSummaryLoaded]);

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

  const handleStepChunk = async (targetChunkId: string | null) => {
    if (!targetChunkId || !state.chunk || stepLoading) {
      return;
    }
    setStepLoading(true);
    try {
      const adjacentChunk = await client.getChunk(
        state.chunk.work,
        targetChunkId,
      );
      const firstNodeId = adjacentChunk.nodes[0]?.id;
      if (firstNodeId) {
        setActiveLinksTarget(null);
        onReplaceNode(cardIndex, firstNodeId);
      }
    } catch (err: unknown) {
      const message =
        err instanceof Error ? err.message : "Failed to navigate chunk.";
      setState((prev) => ({
        ...prev,
        status: "error",
        errorMessage: message,
      }));
    } finally {
      setStepLoading(false);
    }
  };

  const handleFocusNode = useCallback(
    (nodeId: string) => {
      onReplaceNode(cardIndex, nodeId);
    },
    [cardIndex, onReplaceNode],
  );

  const handleInspectLinks = useCallback(
    (nodeId: string, label: string) => {
      setActiveLinksTarget((prev) =>
        prev && prev.nodeId === nodeId ? null : { nodeId, label },
      );
    },
    [],
  );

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

  const renderGenericPublicDomain = (
    genericChunk: GenericPublicDomainChunkData,
  ) => {
    return genericChunk.nodes.map((node) => {
      const focused = node.id === focusNodeId;
      return (
        <div
          key={node.id}
          ref={focused ? setFocusedElement : undefined}
          data-node-id={node.id}
          className={`study-node ${focused ? "study-node--focused" : ""}`}
          aria-current={focused ? "location" : undefined}
        >
          <div className="study-node__header">
            <button
              type="button"
              className="study-node__focus-btn"
              onClick={(event) => {
                event.stopPropagation();
                handleFocusNode(node.id);
              }}
            >
              {node.label}
            </button>
            <NodeLinkBadge
              nodeId={node.id}
              nodeLabel={node.label}
              outgoingCount={node.outgoing_count}
              backlinkCount={node.backlink_count}
              isSelected={activeLinksTarget?.nodeId === node.id}
              onInspectLinks={handleInspectLinks}
            />
          </div>
          {node.section_title && (
            <p className="study-node__breadcrumb">{node.section_title}</p>
          )}
          {node.title && <p className="study-node__question">{node.title}</p>}
          <p className="study-node__prose">
            <RichText text={node.text} />
          </p>
          <CitationChipList
            citations={node.citations}
            cardIndex={cardIndex}
            onOpenAfterCard={onOpenAfterCard}
          />
        </div>
      );
    });
  };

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
          <>
            {isChapterChunk(chunk) ? (
              <DouayRheimsRenderer
                chunk={chunk}
                cardIndex={cardIndex}
                focusNodeId={focusNodeId}
                activeLinksNodeId={activeLinksTarget?.nodeId ?? null}
                setFocusedElement={setFocusedElement}
                onFocusNode={handleFocusNode}
                onOpenAfterCard={onOpenAfterCard}
                onInspectLinks={handleInspectLinks}
              />
            ) : isBaltimoreChunk(chunk) ? (
              <BaltimoreCatechismRenderer
                chunk={chunk}
                cardIndex={cardIndex}
                focusNodeId={focusNodeId}
                activeLinksNodeId={activeLinksTarget?.nodeId ?? null}
                setFocusedElement={setFocusedElement}
                onFocusNode={handleFocusNode}
                onOpenAfterCard={onOpenAfterCard}
                onInspectLinks={handleInspectLinks}
              />
            ) : isTrentChunk(chunk) ? (
              <CatechismOfTrentRenderer
                chunk={chunk}
                cardIndex={cardIndex}
                focusNodeId={focusNodeId}
                activeLinksNodeId={activeLinksTarget?.nodeId ?? null}
                setFocusedElement={setFocusedElement}
                onFocusNode={handleFocusNode}
                onOpenAfterCard={onOpenAfterCard}
                onInspectLinks={handleInspectLinks}
              />
            ) : isExternalChunk(chunk) ? (
              <CatechismCccRenderer
                chunk={chunk}
                cardIndex={cardIndex}
                focusNodeId={focusNodeId}
                activeLinksNodeId={activeLinksTarget?.nodeId ?? null}
                setFocusedElement={setFocusedElement}
                onFocusNode={handleFocusNode}
                onOpenAfterCard={onOpenAfterCard}
                onInspectLinks={handleInspectLinks}
              />
            ) : (
              renderGenericPublicDomain(chunk)
            )}
          </>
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
          onClose={() => setActiveLinksTarget(null)}
        />
      )}
    </article>
  );
}
