import { useEffect, useRef, useState } from "react";
import type { StaticDataClient } from "../data/client";
import { splitCanonicalNodeId } from "../lib/hashRouter";
import type {
  BaltimoreCatechismNode,
  CatechismCccNode,
  CatechismOfTrentNode,
  DouayRheimsVerseNode,
  GenericPublicDomainNode,
  ReaderChunkData,
  ResolvedNodeRoute,
  ScriptureCitation,
} from "../types/corpus";
import { RichText } from "./RichText";

export interface StudyCardShellProps {
  canonicalId: string;
  cardIndex: number;
  isActive: boolean;
  client: StaticDataClient;
  onActivate: (index: number) => void;
  onClose: (index: number) => void;
  onReplaceNode: (index: number, nodeId: string) => void;
  onOpenAfterCard: (index: number, nodeId: string) => void;
}

interface CardLoadState {
  status: "loading" | "ready" | "error";
  route: ResolvedNodeRoute | null;
  chunk: ReaderChunkData | null;
  errorMessage: string | null;
}

function renderCitations(
  citations: readonly ScriptureCitation[] | undefined,
  cardIndex: number,
  onOpenAfterCard: (index: number, nodeId: string) => void,
) {
  if (!citations || citations.length === 0) {
    return null;
  }
  return (
    <div className="study-node__citations" aria-label="Citations">
      {citations.map((cit, idx) => (
        <button
          key={`${cit.target}-${idx}`}
          type="button"
          className="citation-chip"
          onClick={(event) => {
            event.stopPropagation();
            onOpenAfterCard(cardIndex, cit.target);
          }}
        >
          {cit.dual_label ?? cit.label}
        </button>
      ))}
    </div>
  );
}

export function StudyCardShell({
  canonicalId,
  cardIndex,
  isActive,
  client,
  onActivate,
  onClose,
  onReplaceNode,
  onOpenAfterCard,
}: StudyCardShellProps) {
  const [state, setState] = useState<CardLoadState>({
    status: "loading",
    route: null,
    chunk: null,
    errorMessage: null,
  });
  const [stepLoading, setStepLoading] = useState<boolean>(false);
  const bodyRef = useRef<HTMLDivElement | null>(null);
  const focusedRef = useRef<HTMLDivElement | null>(null);
  const parsedId = splitCanonicalNodeId(canonicalId);
  const workHint = parsedId?.work ?? "unknown";

  useEffect(() => {
    let cancelled = false;
    setState({
      status: "loading",
      route: null,
      chunk: null,
      errorMessage: null,
    });

    client
      .resolveNodeRoute(canonicalId)
      .then(async (route) => {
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
  }, [canonicalId, client]);

  useEffect(() => {
    if (state.status !== "ready" || !focusedRef.current) {
      return;
    }
    const container = bodyRef.current;
    const target = focusedRef.current;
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

  const renderPublicNode = (
    node:
      | DouayRheimsVerseNode
      | BaltimoreCatechismNode
      | CatechismOfTrentNode
      | GenericPublicDomainNode,
    focused: boolean,
  ) => {
    const dualLabel =
      "dual_label" in node && typeof node.dual_label === "string"
        ? node.dual_label
        : undefined;
    const questionText =
      "question" in node && typeof node.question === "string"
        ? node.question
        : undefined;
    const sectionTitle =
      "section_title" in node && typeof node.section_title === "string"
        ? node.section_title
        : undefined;
    const nodeTitle =
      "title" in node && typeof node.title === "string"
        ? node.title
        : undefined;

    return (
      <div
        key={node.id}
        ref={focused ? focusedRef : undefined}
        className={`study-node ${focused ? "study-node--focused" : ""}`}
        aria-current={focused ? "location" : undefined}
      >
        <div className="study-node__header">
          <button
            type="button"
            className="study-node__focus-btn"
            onClick={(event) => {
              event.stopPropagation();
              onReplaceNode(cardIndex, node.id);
            }}
          >
            {node.label}
          </button>
          {dualLabel && (
            <span className="study-node__dual">{dualLabel}</span>
          )}
          <span className="study-node__counts">
            {node.outgoing_count} out | {node.backlink_count} back
          </span>
        </div>
        {sectionTitle && (
          <p className="study-node__breadcrumb">{sectionTitle}</p>
        )}
        {nodeTitle && !questionText && (
          <p className="study-node__question">{nodeTitle}</p>
        )}
        {questionText && (
          <p className="study-node__question">
            Q. <RichText text={questionText} />
          </p>
        )}
        <p className="study-node__prose">
          <RichText text={node.text} />
        </p>
        {renderCitations(node.citations, cardIndex, onOpenAfterCard)}
      </div>
    );
  };

  const renderExternalNode = (node: CatechismCccNode, focused: boolean) => {
    return (
      <div
        key={node.id}
        ref={focused ? focusedRef : undefined}
        className={`study-node ${focused ? "study-node--focused" : ""}`}
        aria-current={focused ? "location" : undefined}
      >
        <div className="study-node__header">
          <button
            type="button"
            className="study-node__focus-btn"
            onClick={(event) => {
              event.stopPropagation();
              onReplaceNode(cardIndex, node.id);
            }}
          >
            {node.label}
          </button>
          <span className="study-node__counts">
            {node.outgoing_count} out | {node.backlink_count} back
          </span>
        </div>
        <p className="study-node__breadcrumb">{node.breadcrumb}</p>
        {renderCitations(node.citations, cardIndex, onOpenAfterCard)}
        {node.external_url.startsWith("https://") && (
          <div className="study-node__external-link">
            <a
              className="btn btn--sm"
              href={node.external_url}
              target="_blank"
              rel="noopener noreferrer"
            >
              Read {node.label} on Vatican.va
            </a>
          </div>
        )}
      </div>
    );
  };

  const chunk = state.chunk;
  const focusNodeId = state.route?.focusNodeId ?? canonicalId;

  return (
    <article
      className={`study-card study-card--${chunk?.work ?? workHint} ${
        isActive ? "study-card--active" : ""
      }`}
      aria-label={chunk ? `${chunk.work_title}: ${chunk.title}` : canonicalId}
      onClick={() => onActivate(cardIndex)}
    >
      <header className="study-card__header">
        <div className="study-card__top-row">
          <div>
            <span className="study-card__work-label">
              {chunk ? chunk.work_title : workHint}
            </span>
            <h2 className="study-card__title">
              {chunk ? chunk.title : canonicalId}
            </h2>
          </div>
          <button
            type="button"
            className="btn btn--sm"
            aria-label={`Close ${chunk?.title ?? canonicalId}`}
            onClick={(event) => {
              event.stopPropagation();
              onClose(cardIndex);
            }}
          >
            Close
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
            <span className="study-node__counts">
              Focus: {focusNodeId}
            </span>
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
            {chunk.text_status === "external_copyrighted" ? (
              <>
                <div className="external-notice">
                  <strong>External Citation Index (REQ-ARCH-03):</strong> This
                  work is external copyrighted material. Canon Contextus stores
                  only factual structure, paragraph numbers, citation targets,
                  and official Vatican.va links.
                </div>
                {chunk.nodes.map((node) =>
                  renderExternalNode(node, node.id === focusNodeId),
                )}
              </>
            ) : (
              chunk.nodes.map((node) =>
                renderPublicNode(node, node.id === focusNodeId),
              )
            )}
          </>
        )}
      </div>
    </article>
  );
}
