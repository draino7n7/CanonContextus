import { useCallback, useEffect, useRef, useState } from "react";
import type { StaticDataClient } from "../data/client";
import type { ReaderChunkData, ResolvedNodeRoute } from "../types/corpus";
import { splitCanonicalNodeId } from "./hashRouter";
import { formatCardSummaryFromChunk, type CardSummaryInfo } from "./workMeta";

export interface ChunkLoadState {
  status: "loading" | "ready" | "error";
  route: ResolvedNodeRoute | null;
  chunk: ReaderChunkData | null;
  errorMessage: string | null;
}

export interface ActiveLinksTarget {
  nodeId: string;
  label: string;
}

export interface UseChunkLoaderOptions {
  canonicalId: string;
  cardIndex: number;
  client: StaticDataClient;
  onReplaceNode: (index: number, nodeId: string) => void;
  onSummaryLoaded?: (canonicalId: string, summary: CardSummaryInfo) => void;
}

export function useChunkLoader({
  canonicalId,
  cardIndex,
  client,
  onReplaceNode,
  onSummaryLoaded,
}: UseChunkLoaderOptions) {
  const [state, setState] = useState<ChunkLoadState>({
    status: "loading",
    route: null,
    chunk: null,
    errorMessage: null,
  });
  const [stepLoading, setStepLoading] = useState<boolean>(false);
  const [activeLinksTarget, setActiveLinksTarget] =
    useState<ActiveLinksTarget | null>(null);

  const chunkRef = useRef<ReaderChunkData | null>(null);
  chunkRef.current = state.chunk;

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

  const handleStepChunk = useCallback(
    async (targetChunkId: string | null): Promise<boolean> => {
      if (!targetChunkId || !state.chunk || stepLoading) {
        return false;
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
          return true;
        }
        return false;
      } catch (err: unknown) {
        const message =
          err instanceof Error ? err.message : "Failed to navigate chunk.";
        setState((prev) => ({
          ...prev,
          status: "error",
          errorMessage: message,
        }));
        return false;
      } finally {
        setStepLoading(false);
      }
    },
    [state.chunk, stepLoading, client, onReplaceNode, cardIndex],
  );

  const handleFocusNode = useCallback(
    (nodeId: string) => {
      onReplaceNode(cardIndex, nodeId);
    },
    [cardIndex, onReplaceNode],
  );

  const handleInspectLinks = useCallback((nodeId: string, label: string) => {
    setActiveLinksTarget((prev) =>
      prev && prev.nodeId === nodeId ? null : { nodeId, label },
    );
  }, []);

  const closeLinks = useCallback(() => {
    setActiveLinksTarget(null);
  }, []);

  return {
    state,
    workHint,
    stepLoading,
    activeLinksTarget,
    handleStepChunk,
    handleFocusNode,
    handleInspectLinks,
    closeLinks,
  };
}
