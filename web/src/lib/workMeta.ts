import type { ReaderChunkData } from "../types/corpus";

export interface WorkDisplayMeta {
  shortLabel: string;
  badgeLabel: string;
  categoryLabel: string;
  priority: number;
  isMagisterial: boolean;
}

const WORK_META_MAP: Record<string, WorkDisplayMeta> = {
  "catechism-of-trent": {
    shortLabel: "Trent (1923)",
    badgeLabel: "Catechism of Trent",
    categoryLabel: "Catechism",
    priority: 0,
    isMagisterial: true,
  },
  "baltimore-catechism": {
    shortLabel: "Baltimore Cat.",
    badgeLabel: "Baltimore Catechism",
    categoryLabel: "Catechism",
    priority: 1,
    isMagisterial: true,
  },
  "catechism-ccc": {
    shortLabel: "CCC Index",
    badgeLabel: "CCC Index",
    categoryLabel: "Citation Index",
    priority: 2,
    isMagisterial: true,
  },
  "douay-rheims": {
    shortLabel: "Douay-Rheims",
    badgeLabel: "Douay-Rheims",
    categoryLabel: "Scripture",
    priority: 3,
    isMagisterial: false,
  },
};

export function getWorkDisplayMeta(
  work: string,
  workTitle?: string,
): WorkDisplayMeta {
  const known = WORK_META_MAP[work];
  if (known) {
    return known;
  }
  const fallback = workTitle ?? work;
  return {
    shortLabel: fallback,
    badgeLabel: fallback,
    categoryLabel: "Work",
    priority: 4,
    isMagisterial: false,
  };
}

export function getWorkPriority(work: string): number {
  return WORK_META_MAP[work]?.priority ?? 4;
}

export function isMagisterialWork(work: string): boolean {
  return WORK_META_MAP[work]?.isMagisterial ?? false;
}

export interface CardSummaryInfo {
  work: string;
  workTitle: string;
  shortWorkLabel: string;
  passageLabel: string;
  fullTitle: string;
}

export function formatCardSummaryFromChunk(
  chunk: ReaderChunkData,
  focusNodeId: string,
): CardSummaryInfo {
  const meta = getWorkDisplayMeta(chunk.work, chunk.work_title);
  let passageLabel = chunk.title;

  if (chunk.work === "douay-rheims") {
    passageLabel = chunk.title;
  } else if (chunk.work === "catechism-of-trent") {
    const local = focusNodeId.includes(":")
      ? focusNodeId.split(":", 2)[1]
      : chunk.chunk_id;
    passageLabel = local || chunk.chunk_id;
  } else if (chunk.work === "baltimore-catechism") {
    const local = focusNodeId.includes(":")
      ? focusNodeId.split(":", 2)[1]
      : chunk.chunk_id;
    passageLabel = local || chunk.chunk_id;
  } else if (chunk.work === "catechism-ccc") {
    const local = focusNodeId.includes(":")
      ? focusNodeId.split(":", 2)[1]
      : chunk.chunk_id;
    passageLabel = local ? `CCC ${local}` : chunk.title;
  }

  return {
    work: chunk.work,
    workTitle: chunk.work_title,
    shortWorkLabel: meta.shortLabel,
    passageLabel,
    fullTitle: `${chunk.work_title}: ${chunk.title}`,
  };
}

export function formatFallbackCardSummary(canonicalId: string): CardSummaryInfo {
  const colonIdx = canonicalId.indexOf(":");
  const work = colonIdx > 0 ? canonicalId.slice(0, colonIdx) : "unknown";
  const local = colonIdx > 0 ? canonicalId.slice(colonIdx + 1) : canonicalId;
  const meta = getWorkDisplayMeta(work);
  const passageLabel = work === "catechism-ccc" ? `CCC ${local}` : local;
  return {
    work,
    workTitle: meta.badgeLabel,
    shortWorkLabel: meta.shortLabel,
    passageLabel,
    fullTitle: canonicalId,
  };
}
