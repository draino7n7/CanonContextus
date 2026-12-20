import type {
  NormalizedSearchHit,
  PagefindModule,
  PagefindSearchFragment,
  PagefindSearchOptions,
  PagefindSearchOutcome,
  PagefindWorkFilter,
} from "../types/search";
import { splitCanonicalNodeId } from "./hashRouter";
import { getWorkDisplayMeta } from "./workMeta";

export type PagefindLoader = (url: string) => Promise<PagefindModule>;

export interface PagefindClientOptions {
  pagefindUrl?: string;
  loader?: PagefindLoader;
}

export interface SearchQueryOptions {
  workFilter?: PagefindWorkFilter;
  maxPages?: number;
  maxHits?: number;
  maxHitsPerPage?: number;
}

export interface ExcerptSegment {
  text: string;
  highlighted: boolean;
}

const EXCLUDED_EXTERNAL_WORKS = new Set(["catechism-ccc"]);
const PUBLIC_DOMAIN_WORK_TITLES: Record<string, string> = {
  "douay-rheims": "Douay-Rheims Catholic Bible (1899)",
  "baltimore-catechism": "Baltimore Catechism No. 3 (1885)",
  "catechism-of-trent": "Catechism of the Council of Trent (1923)",
  "roman-missal": "The Roman Missal (1913/1920 Westminster Edition)",
};

export function getDefaultPagefindUrl(): string {
  const viteBase =
    typeof import.meta !== "undefined" && import.meta.env?.BASE_URL
      ? import.meta.env.BASE_URL
      : "/";
  const normalized = viteBase.endsWith("/") ? viteBase : `${viteBase}/`;
  return `${normalized}pagefind/pagefind.js`;
}

async function defaultPagefindLoader(url: string): Promise<PagefindModule> {
  const loaded = (await import(/* @vite-ignore */ url)) as Partial<PagefindModule> | null;
  if (!loaded || typeof loaded.search !== "function") {
    throw new Error("Loaded Pagefind module does not expose a search() API.");
  }
  return loaded as PagefindModule;
}

function decodeHtmlEntities(input: string): string {
  return input
    .replace(/&amp;/gi, "&")
    .replace(/&lt;/gi, "<")
    .replace(/&gt;/gi, ">")
    .replace(/&quot;/gi, '"')
    .replace(/&#x27;|&#39;|&apos;/gi, "'")
    .replace(/&#(\d+);/g, (_, dec: string) => {
      const code = Number.parseInt(dec, 10);
      return Number.isFinite(code) ? String.fromCodePoint(code) : "";
    })
    .replace(/&#x([0-9a-f]+);/gi, (_, hex: string) => {
      const code = Number.parseInt(hex, 16);
      return Number.isFinite(code) ? String.fromCodePoint(code) : "";
    });
}

function stripUnexpectedHtmlTags(raw: string): string {
  return raw.replace(/<[^>]+>/g, "");
}

/**
 * Parse a Pagefind excerpt string safely into plain and highlighted segments
 * without using dangerouslySetInnerHTML.
 */
export function parseHighlightedExcerpt(excerptHtml: string): ExcerptSegment[] {
  if (!excerptHtml) {
    return [];
  }

  const segments: ExcerptSegment[] = [];
  const markRe = /<mark\b[^>]*>([\s\S]*?)<\/mark>/gi;
  let lastIndex = 0;
  let match: RegExpExecArray | null;

  while ((match = markRe.exec(excerptHtml)) !== null) {
    if (match.index > lastIndex) {
      const plainRaw = excerptHtml.slice(lastIndex, match.index);
      const plainText = decodeHtmlEntities(stripUnexpectedHtmlTags(plainRaw));
      if (plainText) {
        segments.push({ text: plainText, highlighted: false });
      }
    }
    const markedText = decodeHtmlEntities(
      stripUnexpectedHtmlTags(match[1] ?? ""),
    );
    if (markedText) {
      segments.push({ text: markedText, highlighted: true });
    }
    lastIndex = markRe.lastIndex;
  }

  if (lastIndex < excerptHtml.length) {
    const tailRaw = excerptHtml.slice(lastIndex);
    const tailText = decodeHtmlEntities(stripUnexpectedHtmlTags(tailRaw));
    if (tailText) {
      segments.push({ text: tailText, highlighted: false });
    }
  }

  return segments;
}

function parseMetaWorkAndChunk(fragment: PagefindSearchFragment): {
  work: string;
  chunkId: string;
} {
  let work = fragment.filters?.work?.[0] ?? "";
  let chunkId = fragment.meta?.chunk ?? "";

  const metaWork = fragment.meta?.work ?? "";
  if (metaWork) {
    if (metaWork.includes(",chunk:")) {
      const [wPart, cPart] = metaWork.split(",chunk:", 2);
      if (!work && wPart) {
        work = wPart.trim();
      }
      if (!chunkId && cPart) {
        chunkId = cPart.trim();
      }
    } else if (!work) {
      work = metaWork.trim();
    }
  }

  if ((!work || !chunkId) && fragment.url) {
    const withoutHash = fragment.url.split("#")[0] ?? "";
    const match = /\/?([a-z0-9-]+)\/([^/]+)\.html$/i.exec(withoutHash);
    if (match) {
      if (!work) {
        work = match[1];
      }
      if (!chunkId) {
        chunkId = match[2];
      }
    }
  }

  return { work, chunkId };
}

function extractCanonicalIdFromUrl(url: string): string | null {
  const hashIdx = url.indexOf("#");
  if (hashIdx === -1) {
    return null;
  }
  const rawHash = url.slice(hashIdx + 1).trim();
  const parsed = splitCanonicalNodeId(rawHash);
  return parsed ? parsed.canonicalId : null;
}

function resolveAnchorForWeightedLocations(
  fragment: PagefindSearchFragment,
): string | null {
  const anchors = fragment.anchors ?? [];
  if (anchors.length === 0) {
    return null;
  }
  const sortedAnchors = [...anchors].sort((a, b) => a.location - b.location);
  const locations = fragment.weighted_locations ?? [];
  if (locations.length === 0) {
    const first = splitCanonicalNodeId(sortedAnchors[0]?.id ?? "");
    return first ? first.canonicalId : null;
  }

  // Pick the highest-weight match (preferring earlier location on tie)
  const bestLocation = [...locations].sort((a, b) => {
    if (b.weight !== a.weight) {
      return b.weight - a.weight;
    }
    return a.location - b.location;
  })[0];

  let chosen = sortedAnchors[0];
  for (const anchor of sortedAnchors) {
    if (anchor.location <= bestLocation.location) {
      chosen = anchor;
    } else {
      break;
    }
  }
  const parsed = splitCanonicalNodeId(chosen?.id ?? "");
  return parsed ? parsed.canonicalId : null;
}

function scoreSubResult(
  excerptHtml: string,
  weightedLocations?: ReadonlyArray<{ balanced_score: number }>,
): {
  maxConsecutiveMarks: number;
  uniqueSubstantiveMarks: number;
  totalMarks: number;
  score: number;
} {
  const stopWords = new Set(["of", "the", "and", "in", "to", "for", "a", "an"]);
  const marks: string[] = [];
  const markRe = /<mark\b[^>]*>([\s\S]*?)<\/mark>/gi;
  let match: RegExpExecArray | null;
  let maxConsecutiveMarks = 0;
  let currentRun = 0;
  let prevMarkEnd = -1;

  while ((match = markRe.exec(excerptHtml)) !== null) {
    const clean = stripUnexpectedHtmlTags(match[1] ?? "")
      .toLowerCase()
      .replace(/[^a-z0-9]/g, "");
    if (clean) {
      marks.push(clean);
    }
    const between =
      prevMarkEnd >= 0 ? excerptHtml.slice(prevMarkEnd, match.index) : null;
    if (between !== null && /^\s*$/.test(between)) {
      currentRun += 1;
    } else {
      currentRun = 1;
    }
    if (currentRun > maxConsecutiveMarks) {
      maxConsecutiveMarks = currentRun;
    }
    prevMarkEnd = markRe.lastIndex;
  }

  const uniqueSubstantive = new Set(
    marks.filter((token) => token.length > 2 && !stopWords.has(token)),
  );
  const score = (weightedLocations ?? []).reduce(
    (sum, item) => sum + item.balanced_score,
    0,
  );
  return {
    maxConsecutiveMarks,
    uniqueSubstantiveMarks: uniqueSubstantive.size,
    totalMarks: marks.length,
    score,
  };
}

export function normalizePagefindFragment(
  fragment: PagefindSearchFragment,
  maxHitsPerPage?: number,
): NormalizedSearchHit[] {
  const { work, chunkId } = parseMetaWorkAndChunk(fragment);
  if (!work || EXCLUDED_EXTERNAL_WORKS.has(work)) {
    return [];
  }
  if (fragment.filters?.work?.some((w) => EXCLUDED_EXTERNAL_WORKS.has(w))) {
    return [];
  }

  const workMeta = getWorkDisplayMeta(work, PUBLIC_DOMAIN_WORK_TITLES[work]);
  const workTitle = PUBLIC_DOMAIN_WORK_TITLES[work] ?? workMeta.badgeLabel;
  const pageTitle = fragment.meta?.title;

  const anchoredHits: Array<{
    hit: NormalizedSearchHit;
    rank: {
      maxConsecutiveMarks: number;
      uniqueSubstantiveMarks: number;
      totalMarks: number;
      score: number;
    };
    order: number;
  }> = [];
  const seenNodeIds = new Set<string>();
  let sawExcludedSubResult = false;

  for (const [idx, sub] of (fragment.sub_results ?? []).entries()) {
    const rawId =
      sub.anchor?.id ?? extractCanonicalIdFromUrl(sub.url) ?? "";
    const parsed = splitCanonicalNodeId(rawId);
    if (parsed && EXCLUDED_EXTERNAL_WORKS.has(parsed.work)) {
      sawExcludedSubResult = true;
      continue;
    }
    if (!parsed) {
      continue;
    }
    if (seenNodeIds.has(parsed.canonicalId)) {
      continue;
    }
    seenNodeIds.add(parsed.canonicalId);
    const excerptHtml = sub.excerpt || fragment.excerpt || "";
    anchoredHits.push({
      hit: {
        id: `pf:${parsed.canonicalId}`,
        nodeId: parsed.canonicalId,
        work: parsed.work,
        workTitle:
          PUBLIC_DOMAIN_WORK_TITLES[parsed.work] ??
          getWorkDisplayMeta(parsed.work).badgeLabel,
        chunkId,
        title: sub.title || parsed.localId,
        chunkTitle: pageTitle,
        excerptHtml,
      },
      rank: scoreSubResult(excerptHtml, sub.weighted_locations),
      order: idx,
    });
  }

  if (anchoredHits.length > 0) {
    anchoredHits.sort((a, b) => {
      if (b.rank.uniqueSubstantiveMarks !== a.rank.uniqueSubstantiveMarks) {
        return b.rank.uniqueSubstantiveMarks - a.rank.uniqueSubstantiveMarks;
      }
      if (b.rank.maxConsecutiveMarks !== a.rank.maxConsecutiveMarks) {
        return b.rank.maxConsecutiveMarks - a.rank.maxConsecutiveMarks;
      }
      if (b.rank.totalMarks !== a.rank.totalMarks) {
        return b.rank.totalMarks - a.rank.totalMarks;
      }
      if (b.rank.score !== a.rank.score) {
        return b.rank.score - a.rank.score;
      }
      return a.order - b.order;
    });
    const limit = maxHitsPerPage ?? anchoredHits.length;
    return anchoredHits.slice(0, limit).map((entry) => entry.hit);
  }

  if (sawExcludedSubResult) {
    return [];
  }

  // Fallback when sub_results did not yield an anchored node ID
  const fallbackNodeId =
    resolveAnchorForWeightedLocations(fragment) ??
    (work === "douay-rheims" && chunkId ? `${work}:${chunkId}` : null);
  if (!fallbackNodeId) {
    return [];
  }
  const parsed = splitCanonicalNodeId(fallbackNodeId);
  if (!parsed || EXCLUDED_EXTERNAL_WORKS.has(parsed.work)) {
    return [];
  }

  return [
    {
      id: `pf:${parsed.canonicalId}`,
      nodeId: parsed.canonicalId,
      work: parsed.work,
      workTitle,
      chunkId,
      title: pageTitle || parsed.localId,
      chunkTitle: pageTitle,
      excerptHtml: fragment.excerpt || "",
    },
  ];
}

export class PagefindClient {
  private readonly pagefindUrl: string;
  private readonly loader: PagefindLoader;
  private modulePromise: Promise<PagefindModule> | null = null;
  private unavailableReason: string | null = null;

  constructor(options: PagefindClientOptions = {}) {
    this.pagefindUrl = options.pagefindUrl ?? getDefaultPagefindUrl();
    this.loader = options.loader ?? defaultPagefindLoader;
  }

  reset(): void {
    this.modulePromise = null;
    this.unavailableReason = null;
  }

  isUnavailable(): boolean {
    return this.unavailableReason !== null;
  }

  private async getModule(): Promise<PagefindModule> {
    if (!this.modulePromise) {
      this.modulePromise = (async () => {
        const mod = await this.loader(this.pagefindUrl);
        await mod.init?.();
        return mod;
      })();
    }
    try {
      return await this.modulePromise;
    } catch (err) {
      this.modulePromise = null;
      throw err;
    }
  }

  async search(
    query: string,
    options: SearchQueryOptions = {},
  ): Promise<PagefindSearchOutcome> {
    const trimmed = query.trim();
    if (!trimmed) {
      return {
        status: "ready",
        hits: [],
        totalResults: 0,
      };
    }

    const workFilter = options.workFilter ?? "all";
    if (EXCLUDED_EXTERNAL_WORKS.has(workFilter)) {
      return {
        status: "ready",
        hits: [],
        totalResults: 0,
        message:
          "External copyrighted works are excluded from full-text search per REQ-ARCH-03. Use Citation Jump (e.g., CCC 1384).",
      };
    }

    if (this.unavailableReason !== null) {
      return {
        status: "unavailable",
        hits: [],
        totalResults: 0,
        message: this.unavailableReason,
      };
    }

    let mod: PagefindModule;
    try {
      mod = await this.getModule();
    } catch {
      this.unavailableReason =
        "Full-text search index is not built in this dev session. Run `npm run build:search` in `web/` (citation jump remains available).";
      return {
        status: "unavailable",
        hits: [],
        totalResults: 0,
        message: this.unavailableReason,
      };
    }

    this.unavailableReason = null;

    const searchOpts: PagefindSearchOptions | undefined =
      workFilter !== "all" ? { filters: { work: workFilter } } : undefined;

    try {
      const response = await mod.search(trimmed, searchOpts);
      const maxPages = options.maxPages ?? 12;
      const maxHits = options.maxHits ?? 20;
      const maxHitsPerPage =
        options.maxHitsPerPage ?? (workFilter === "all" ? 3 : 6);

      const topResults = (response.results ?? []).slice(0, maxPages);
      const fragments = await Promise.all(topResults.map((item) => item.data()));

      const hits: NormalizedSearchHit[] = [];
      const seenNodeIds = new Set<string>();

      for (const fragment of fragments) {
        const normalized = normalizePagefindFragment(fragment, maxHitsPerPage);
        for (const hit of normalized) {
          if (seenNodeIds.has(hit.nodeId)) {
            continue;
          }
          seenNodeIds.add(hit.nodeId);
          hits.push(hit);
          if (hits.length >= maxHits) {
            break;
          }
        }
        if (hits.length >= maxHits) {
          break;
        }
      }

      return {
        status: "ready",
        hits,
        totalResults: response.results?.length ?? hits.length,
      };
    } catch (err) {
      const detail = err instanceof Error ? err.message : String(err);
      return {
        status: "error",
        hits: [],
        totalResults: 0,
        message: `Full-text search failed: ${detail}`,
      };
    }
  }
}

export function createPagefindClient(
  options?: PagefindClientOptions,
): PagefindClient {
  return new PagefindClient(options);
}

export const pagefindClient = createPagefindClient();
