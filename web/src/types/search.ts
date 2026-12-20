import type { NodeWorkTocData, WorkMapRouteIndex } from "./corpus";

export type JumpSchemeMode = "auto" | "modern" | "vulgate";

export type JumpCandidateKind = "scripture" | "catechism" | "liturgy";

export interface JumpCandidate {
  id: string;
  kind: JumpCandidateKind;
  work: string;
  workTitle: string;
  nodeId: string;
  label: string;
  secondaryLabel?: string;
  schemeNote?: string;
  matchedScheme: "vulgate" | "modern" | "catechism" | "liturgy";
  exact: boolean;
  isExternal: boolean;
}

export interface CatechismJumpContext {
  baltimoreToc?: NodeWorkTocData | null;
  baltimoreRoutes?: WorkMapRouteIndex | null;
  trentRoutes?: WorkMapRouteIndex | null;
  cccRoutes?: WorkMapRouteIndex | null;
}

export interface MissalJumpContext {
  missalToc?: NodeWorkTocData | null;
  missalRoutes?: WorkMapRouteIndex | null;
}

export type PagefindWorkFilter =
  | "all"
  | "douay-rheims"
  | "baltimore-catechism"
  | "catechism-of-trent"
  | "roman-missal";

export interface PagefindAnchor {
  element: string;
  id: string;
  text: string;
  location: number;
}

export interface PagefindWeightedLocation {
  weight: number;
  balanced_score: number;
  location: number;
}

export interface PagefindSubResult {
  title: string;
  url: string;
  excerpt: string;
  weighted_locations?: PagefindWeightedLocation[];
  locations?: number[];
  anchor?: PagefindAnchor;
}

export interface PagefindSearchFragment {
  url: string;
  raw_url?: string;
  content?: string;
  word_count?: number;
  filters?: Record<string, string[]>;
  meta?: Record<string, string>;
  anchors?: PagefindAnchor[];
  weighted_locations?: PagefindWeightedLocation[];
  locations?: number[];
  excerpt: string;
  sub_results?: PagefindSubResult[];
}

export interface PagefindRawResult {
  id: string;
  score?: number;
  words?: number[];
  data: () => Promise<PagefindSearchFragment>;
}

export interface PagefindSearchOptions {
  filters?: Record<string, string | string[]>;
}

export interface PagefindSearchResponse {
  results: PagefindRawResult[];
  unfilteredResultCount?: number;
  filters?: Record<string, Record<string, number>>;
  totalFilters?: Record<string, Record<string, number>>;
}

export interface PagefindModule {
  init?: () => Promise<void>;
  options?: (opts: Record<string, unknown>) => Promise<void>;
  search: (
    term: string,
    options?: PagefindSearchOptions,
  ) => Promise<PagefindSearchResponse>;
  debouncedSearch?: (
    term: string,
    options?: PagefindSearchOptions,
    debounceTimeoutMs?: number,
  ) => Promise<PagefindSearchResponse | null>;
  filters?: () => Promise<Record<string, Record<string, number>>>;
}

export interface NormalizedSearchHit {
  id: string;
  nodeId: string;
  work: string;
  workTitle: string;
  chunkId: string;
  title: string;
  chunkTitle?: string;
  excerptHtml: string;
}

export type PagefindSearchStatus = "ready" | "unavailable" | "error";

export interface PagefindSearchOutcome {
  status: PagefindSearchStatus;
  hits: NormalizedSearchHit[];
  totalResults: number;
  message?: string;
}
