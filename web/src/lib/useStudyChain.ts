import { useCallback, useEffect, useState } from "react";
import {
  buildStudyShareUrl,
  parseStudyChainHash,
  readWindowStudyChainHash,
  splitCanonicalNodeId,
  studyChainsEqual,
  syncWindowStudyChainHash,
} from "./hashRouter";

export interface StudyChainState {
  chain: string[];
  activeIndex: number;
  shareUrl: string;
  openSingle: (nodeId: string) => void;
  openChain: (nodeIds: readonly string[]) => void;
  appendNode: (nodeId: string) => void;
  openAfterCard: (cardIndex: number, nodeId: string) => void;
  replaceCardNode: (cardIndex: number, nodeId: string) => void;
  closeCard: (cardIndex: number) => void;
  clearChain: () => void;
  setActiveIndex: (index: number) => void;
}

function normalizeNodeList(nodeIds: readonly string[]): string[] {
  const seen = new Set<string>();
  const out: string[] = [];
  for (const id of nodeIds) {
    const parsed = splitCanonicalNodeId(id);
    if (!parsed || seen.has(parsed.canonicalId)) {
      continue;
    }
    seen.add(parsed.canonicalId);
    out.push(parsed.canonicalId);
  }
  return out;
}

export function useStudyChain(): StudyChainState {
  const [chain, setChain] = useState<string[]>(() =>
    readWindowStudyChainHash(),
  );
  const [activeIndex, setActiveIndexState] = useState<number>(() => {
    const initial = readWindowStudyChainHash();
    return initial.length > 0 ? 0 : -1;
  });

  useEffect(() => {
    if (typeof window === "undefined") {
      return;
    }
    const handleLocationSync = () => {
      const next = parseStudyChainHash(window.location.hash);
      setChain((prev) => {
        if (studyChainsEqual(prev, next)) {
          return prev;
        }
        setActiveIndexState((prevActive) => {
          if (next.length === 0) {
            return -1;
          }
          if (prevActive < 0) {
            return 0;
          }
          return Math.min(prevActive, next.length - 1);
        });
        return next;
      });
    };

    window.addEventListener("hashchange", handleLocationSync);
    window.addEventListener("popstate", handleLocationSync);
    return () => {
      window.removeEventListener("hashchange", handleLocationSync);
      window.removeEventListener("popstate", handleLocationSync);
    };
  }, []);

  const commitChain = useCallback((nextRaw: string[], nextActiveIndex: number) => {
    const normalized = normalizeNodeList(nextRaw);
    setChain(normalized);
    if (normalized.length === 0) {
      setActiveIndexState(-1);
    } else {
      const clamped = Math.max(
        0,
        Math.min(nextActiveIndex, normalized.length - 1),
      );
      setActiveIndexState(clamped);
    }
    syncWindowStudyChainHash(normalized);
  }, []);

  const openSingle = useCallback(
    (nodeId: string) => {
      const parsed = splitCanonicalNodeId(nodeId);
      if (!parsed) {
        return;
      }
      commitChain([parsed.canonicalId], 0);
    },
    [commitChain],
  );

  const openChain = useCallback(
    (nodeIds: readonly string[]) => {
      const normalized = normalizeNodeList(nodeIds);
      commitChain(normalized, normalized.length > 0 ? 0 : -1);
    },
    [commitChain],
  );

  const appendNode = useCallback(
    (nodeId: string) => {
      const parsed = splitCanonicalNodeId(nodeId);
      if (!parsed) {
        return;
      }
      const existingIdx = chain.indexOf(parsed.canonicalId);
      if (existingIdx !== -1) {
        setActiveIndexState(existingIdx);
        return;
      }
      const next = [...chain, parsed.canonicalId];
      commitChain(next, next.length - 1);
    },
    [chain, commitChain],
  );

  const openAfterCard = useCallback(
    (cardIndex: number, nodeId: string) => {
      const parsed = splitCanonicalNodeId(nodeId);
      if (!parsed) {
        return;
      }
      const prefix = chain.slice(0, Math.max(0, cardIndex + 1));
      const existingInPrefix = prefix.indexOf(parsed.canonicalId);
      if (existingInPrefix !== -1) {
        commitChain(prefix, existingInPrefix);
        return;
      }
      const next = [...prefix, parsed.canonicalId];
      commitChain(next, next.length - 1);
    },
    [chain, commitChain],
  );

  const replaceCardNode = useCallback(
    (cardIndex: number, nodeId: string) => {
      const parsed = splitCanonicalNodeId(nodeId);
      if (!parsed || cardIndex < 0 || cardIndex >= chain.length) {
        return;
      }
      const existingIdx = chain.indexOf(parsed.canonicalId);
      if (existingIdx !== -1 && existingIdx !== cardIndex) {
        const filtered = chain.filter((_, idx) => idx !== cardIndex);
        const adjustedIdx = existingIdx > cardIndex ? existingIdx - 1 : existingIdx;
        commitChain(filtered, adjustedIdx);
        return;
      }
      const next = [...chain];
      next[cardIndex] = parsed.canonicalId;
      commitChain(next, cardIndex);
    },
    [chain, commitChain],
  );

  const closeCard = useCallback(
    (cardIndex: number) => {
      if (cardIndex < 0 || cardIndex >= chain.length) {
        return;
      }
      const next = chain.filter((_, idx) => idx !== cardIndex);
      const nextActive =
        next.length === 0 ? -1 : Math.min(cardIndex, next.length - 1);
      commitChain(next, nextActive);
    },
    [chain, commitChain],
  );

  const clearChain = useCallback(() => {
    commitChain([], -1);
  }, [commitChain]);

  const setActiveIndex = useCallback(
    (index: number) => {
      if (chain.length === 0) {
        setActiveIndexState(-1);
        return;
      }
      setActiveIndexState(Math.max(0, Math.min(index, chain.length - 1)));
    },
    [chain.length],
  );

  const shareUrl =
    typeof window !== "undefined" ? buildStudyShareUrl(chain) : "";

  return {
    chain,
    activeIndex,
    shareUrl,
    openSingle,
    openChain,
    appendNode,
    openAfterCard,
    replaceCardNode,
    closeCard,
    clearChain,
    setActiveIndex,
  };
}
