import { splitCanonicalNodeId } from "../lib/hashRouter";
import {
  FORBIDDEN_EXTERNAL_PROSE_FIELDS,
  type BookShardNodesData,
  type BookShardRouteIndex,
  type CatalogData,
  type ChunkLinksData,
  type ReaderChunkData,
  type ResolvedNodeRoute,
  type RoutesManifestData,
  type TocMasterData,
  type VersificationBundleData,
  type WorkMapRouteIndex,
  type WorkTocData,
} from "../types/corpus";

export type DataClientErrorCode =
  | "INVALID_NODE_ID"
  | "INVALID_PATH"
  | "UNKNOWN_WORK"
  | "UNKNOWN_NODE"
  | "HTTP_ERROR"
  | "NETWORK_ERROR"
  | "INVALID_JSON"
  | "COPYRIGHT_VIOLATION";

export class DataClientError extends Error {
  readonly code: DataClientErrorCode;
  readonly status?: number;
  readonly url?: string;

  constructor(
    code: DataClientErrorCode,
    message: string,
    options?: { status?: number; url?: string },
  ) {
    super(message);
    this.name = "DataClientError";
    this.code = code;
    this.status = options?.status;
    this.url = options?.url;
  }
}

export type FetchLike = (
  input: RequestInfo | URL,
  init?: RequestInit,
) => Promise<Response>;

export interface DataClientOptions {
  baseUrl?: string;
  fetchFn?: FetchLike;
}

const SAFE_SEGMENT_RE = /^[A-Za-z0-9][A-Za-z0-9._-]*$/;

function defaultBaseDataUrl(): string {
  const viteBase =
    typeof import.meta !== "undefined" && import.meta.env?.BASE_URL
      ? import.meta.env.BASE_URL
      : "/";
  const normalized = viteBase.endsWith("/") ? viteBase : `${viteBase}/`;
  return `${normalized}data/`;
}

function normalizeRelativeDataPath(relPath: string): string {
  const cleaned = relPath.replace(/^\/+/, "").trim();
  if (!cleaned || cleaned.includes("..") || cleaned.includes("\\")) {
    throw new DataClientError(
      "INVALID_PATH",
      `Unsafe static data path requested: "${relPath}".`,
    );
  }
  return cleaned;
}

function validateSafeSegment(segment: string, kind: string): string {
  const trimmed = segment.trim();
  if (!SAFE_SEGMENT_RE.test(trimmed) || trimmed.includes("..")) {
    throw new DataClientError(
      "INVALID_PATH",
      `Invalid ${kind} identifier: "${segment}".`,
    );
  }
  return trimmed;
}

function assertNoProseOnRecord(
  record: Record<string, unknown>,
  context: string,
): void {
  for (const field of FORBIDDEN_EXTERNAL_PROSE_FIELDS) {
    if (Object.prototype.hasOwnProperty.call(record, field)) {
      throw new DataClientError(
        "COPYRIGHT_VIOLATION",
        `External copyrighted record (${context}) must not expose "${field}".`,
      );
    }
  }
}

function enforceExternalCopyrightGuardOnChunk(chunk: ReaderChunkData): void {
  if (chunk.text_status !== "external_copyrighted") {
    return;
  }
  assertNoProseOnRecord(
    chunk as unknown as Record<string, unknown>,
    `chunk ${chunk.work}/${chunk.chunk_id}`,
  );
  for (const node of chunk.nodes) {
    assertNoProseOnRecord(
      node as unknown as Record<string, unknown>,
      `node ${node.id}`,
    );
    if (
      typeof node.external_url !== "string" ||
      !node.external_url.startsWith("https://")
    ) {
      throw new DataClientError(
        "COPYRIGHT_VIOLATION",
        `External copyrighted node ${node.id} is missing a valid https:// external_url.`,
      );
    }
  }
}

function enforceExternalCopyrightGuardOnLinks(links: ChunkLinksData): void {
  for (const [sourceId, edges] of Object.entries(links.outgoing)) {
    for (const edge of edges) {
      if (edge.target_text_status === "external_copyrighted") {
        assertNoProseOnRecord(
          edge as unknown as Record<string, unknown>,
          `outgoing ${sourceId} -> ${edge.target}`,
        );
      }
    }
  }
  for (const [targetId, edges] of Object.entries(links.backlinks)) {
    for (const edge of edges) {
      if (edge.source_text_status === "external_copyrighted") {
        assertNoProseOnRecord(
          edge as unknown as Record<string, unknown>,
          `backlink ${edge.source} -> ${targetId}`,
        );
      }
    }
  }
}

export class StaticDataClient {
  private readonly baseUrl: string;
  private readonly customFetch?: FetchLike;
  private readonly valueCache = new Map<string, unknown>();
  private readonly inflightCache = new Map<string, Promise<unknown>>();

  constructor(options: DataClientOptions = {}) {
    const rawBase = options.baseUrl ?? defaultBaseDataUrl();
    this.baseUrl = rawBase.endsWith("/") ? rawBase : `${rawBase}/`;
    this.customFetch = options.fetchFn;
  }

  clearCache(): void {
    this.valueCache.clear();
    this.inflightCache.clear();
  }

  private resolveUrl(relPath: string): string {
    return `${this.baseUrl}${normalizeRelativeDataPath(relPath)}`;
  }

  private invokeFetch(url: string): Promise<Response> {
    if (this.customFetch) {
      return this.customFetch(url);
    }
    return globalThis.fetch(url);
  }

  async fetchJson<T>(
    relPath: string,
    validate?: (data: T) => void,
  ): Promise<T> {
    const normalizedPath = normalizeRelativeDataPath(relPath);
    if (this.valueCache.has(normalizedPath)) {
      return this.valueCache.get(normalizedPath) as T;
    }

    const existingInflight = this.inflightCache.get(normalizedPath);
    if (existingInflight) {
      return existingInflight as Promise<T>;
    }

    const url = this.resolveUrl(normalizedPath);
    const requestPromise = (async () => {
      let response: Response;
      try {
        response = await this.invokeFetch(url);
      } catch (err) {
        const detail = err instanceof Error ? err.message : String(err);
        throw new DataClientError(
          "NETWORK_ERROR",
          `Network error while loading ${normalizedPath}: ${detail}`,
          { url },
        );
      }

      if (!response.ok) {
        throw new DataClientError(
          "HTTP_ERROR",
          `Failed to load ${normalizedPath} (HTTP ${response.status} ${response.statusText}).`,
          { status: response.status, url },
        );
      }

      let parsed: T;
      try {
        parsed = (await response.json()) as T;
      } catch (err) {
        const detail = err instanceof Error ? err.message : String(err);
        throw new DataClientError(
          "INVALID_JSON",
          `Malformed JSON in ${normalizedPath}: ${detail}`,
          { url },
        );
      }

      if (validate) {
        validate(parsed);
      }

      this.valueCache.set(normalizedPath, parsed);
      return parsed;
    })();

    this.inflightCache.set(normalizedPath, requestPromise);

    try {
      return await requestPromise;
    } finally {
      this.inflightCache.delete(normalizedPath);
    }
  }

  getCatalog(): Promise<CatalogData> {
    return this.fetchJson<CatalogData>("catalog.json");
  }

  getMasterToc(): Promise<TocMasterData> {
    return this.fetchJson<TocMasterData>("toc.json");
  }

  getWorkToc(work: string): Promise<WorkTocData> {
    const safeWork = validateSafeSegment(work, "work");
    return this.fetchJson<WorkTocData>(`toc/${safeWork}.json`);
  }

  getRoutesManifest(): Promise<RoutesManifestData> {
    return this.fetchJson<RoutesManifestData>("routes.json");
  }

  getBookShardRouteIndex(work: string): Promise<BookShardRouteIndex> {
    const safeWork = validateSafeSegment(work, "work");
    return this.fetchJson<BookShardRouteIndex>(`routes/${safeWork}.json`);
  }

  getBookShardNodes(work: string, osis: string): Promise<BookShardNodesData> {
    const safeWork = validateSafeSegment(work, "work");
    const safeOsis = validateSafeSegment(osis, "book OSIS");
    return this.fetchJson<BookShardNodesData>(
      `routes/${safeWork}/${safeOsis}.json`,
    );
  }

  getWorkMapRoutes(work: string): Promise<WorkMapRouteIndex> {
    const safeWork = validateSafeSegment(work, "work");
    return this.fetchJson<WorkMapRouteIndex>(`routes/${safeWork}.json`);
  }

  getVersification(): Promise<VersificationBundleData> {
    return this.fetchJson<VersificationBundleData>("versification.json");
  }

  getChunk(work: string, chunkId: string): Promise<ReaderChunkData> {
    const safeWork = validateSafeSegment(work, "work");
    const safeChunk = validateSafeSegment(chunkId, "chunk");
    return this.fetchJson<ReaderChunkData>(
      `chunks/${safeWork}/${safeChunk}.json`,
      enforceExternalCopyrightGuardOnChunk,
    );
  }

  getChunkLinks(work: string, chunkId: string): Promise<ChunkLinksData> {
    const safeWork = validateSafeSegment(work, "work");
    const safeChunk = validateSafeSegment(chunkId, "chunk");
    return this.fetchJson<ChunkLinksData>(
      `links/${safeWork}/${safeChunk}.json`,
      enforceExternalCopyrightGuardOnLinks,
    );
  }

  /**
   * Resolve any canonical node ID (`<work>:<local_id>`) in O(1) across both
   * `book_shard` and `work_map` routing strategies.
   */
  async resolveNodeRoute(canonicalNodeId: string): Promise<ResolvedNodeRoute> {
    const parsed = splitCanonicalNodeId(canonicalNodeId);
    if (!parsed) {
      throw new DataClientError(
        "INVALID_NODE_ID",
        `Invalid canonical node ID "${canonicalNodeId}". Expected "<work>:<local_id>".`,
      );
    }

    const { work, localId, canonicalId } = parsed;
    const routesManifest = await this.getRoutesManifest();
    const routeEntry = Object.prototype.hasOwnProperty.call(
      routesManifest.works,
      work,
    )
      ? routesManifest.works[work]
      : undefined;

    if (!routeEntry) {
      throw new DataClientError(
        "UNKNOWN_WORK",
        `Work "${work}" is not registered in routes.json.`,
      );
    }

    if (routeEntry.strategy === "book_shard") {
      const index = await this.fetchJson<BookShardRouteIndex>(
        routeEntry.index_path,
      );
      if (
        index.chapters &&
        Object.prototype.hasOwnProperty.call(index.chapters, canonicalId)
      ) {
        return {
          work,
          chunkId: index.chapters[canonicalId],
          focusNodeId: canonicalId,
        };
      }

      const osis = localId.split(".", 1)[0] ?? "";
      const shardPath = Object.prototype.hasOwnProperty.call(index.books, osis)
        ? index.books[osis]
        : undefined;
      if (!shardPath) {
        throw new DataClientError(
          "UNKNOWN_NODE",
          `Book "${osis}" was not found in "${work}" routing index for "${canonicalId}".`,
        );
      }

      const shard = await this.fetchJson<BookShardNodesData>(shardPath);
      const chunkId = Object.prototype.hasOwnProperty.call(
        shard.nodes,
        canonicalId,
      )
        ? shard.nodes[canonicalId]
        : undefined;
      if (!chunkId) {
        throw new DataClientError(
          "UNKNOWN_NODE",
          `Passage "${canonicalId}" was not found in "${work}" (${osis}).`,
        );
      }

      return {
        work,
        chunkId,
        focusNodeId: canonicalId,
      };
    }

    const workMap = await this.fetchJson<WorkMapRouteIndex>(
      routeEntry.index_path,
    );
    const chunkId = Object.prototype.hasOwnProperty.call(
      workMap.nodes,
      canonicalId,
    )
      ? workMap.nodes[canonicalId]
      : undefined;
    if (!chunkId) {
      throw new DataClientError(
        "UNKNOWN_NODE",
        `Passage "${canonicalId}" was not found in "${work}".`,
      );
    }

    return {
      work,
      chunkId,
      focusNodeId: canonicalId,
    };
  }
}

export function createDataClient(
  options?: DataClientOptions,
): StaticDataClient {
  return new StaticDataClient(options);
}

export const dataClient = createDataClient();
