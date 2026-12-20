export type SchemaVersion = string;

export type TextStatus = "public_domain" | "external_copyrighted";

export type VersificationScheme = "vulgate" | "modern";

export type RoutingStrategy = "book_shard" | "work_map";

export const FORBIDDEN_EXTERNAL_PROSE_FIELDS = [
  "text",
  "body",
  "footnotes",
  "notes",
  "question",
  "answer",
  "prose",
  "quote",
  "content",
  "snippet",
  "preview",
] as const;

export type ForbiddenExternalProseField =
  (typeof FORBIDDEN_EXTERNAL_PROSE_FIELDS)[number];

export interface ExternalCopyrightGuard {
  text?: never;
  body?: never;
  footnotes?: never;
  notes?: never;
  question?: never;
  answer?: never;
  prose?: never;
  quote?: never;
  content?: never;
  snippet?: never;
  preview?: never;
}

export interface CatalogStats {
  work_count: number;
  chunk_count: number;
  node_count: number;
  outgoing_edge_count: number;
  reverse_backlink_count: number;
  link_set_count: number;
}

export interface CatalogWorkSummary {
  work: string;
  work_title: string;
  text_status: TextStatus;
  language: string;
  versification_scheme?: VersificationScheme;
  citation_scheme?: VersificationScheme;
  edition?: string;
  imprimatur?: string;
  notes_source?: string;
  official_external_url?: string;
  primary_sources?: string[];
  toc_path: string;
  routing_path: string;
  chunk_count: number;
  node_count: number;
  default_chunk_id: string;
  default_node_id: string;
  outgoing_edge_count: number;
  incoming_backlink_count: number;
}

export interface CatalogData {
  schema_version: SchemaVersion;
  project: string;
  website: string;
  license: string;
  stats: CatalogStats;
  works: CatalogWorkSummary[];
}

export interface TocMasterWorkEntry {
  work: string;
  work_title: string;
  text_status: TextStatus;
  toc_path: string;
  chunk_count: number;
  node_count: number;
  default_chunk_id: string;
  default_node_id: string;
}

export interface TocMasterData {
  schema_version: SchemaVersion;
  works: TocMasterWorkEntry[];
}

export interface BookMetadata {
  order: number;
  testament: "OT" | "NT";
  testament_order: number;
  code: string;
  osis: string;
  usfm: string;
  vulgate_title: string;
  modern_title: string;
  deuterocanonical: boolean;
  has_prologue: boolean;
}

export interface TocChapterEntry {
  chunk_id: string;
  chapter: string;
  label: string;
  first_node_id: string;
  verse_count: number;
  dual_label?: string;
  modern_chapters?: Array<number | string>;
}

export interface TocBookEntry extends BookMetadata {
  chapter_count: number;
  chapters: TocChapterEntry[];
}

export interface ChapterWorkTocData {
  schema_version: SchemaVersion;
  work: string;
  work_title: string;
  text_status: "public_domain";
  book_count: number;
  chunk_count: number;
  books: TocBookEntry[];
}

export interface LiturgicalMetadataFields {
  division?: string;
  division_title?: string;
  mass_id?: string;
  mass_title?: string;
  latin_incipit?: string;
  liturgical_rank?: string;
  liturgical_color?: string;
  roman_station?: string;
  feast_date?: string;
  season?: string;
}

export interface TocSectionEntry extends LiturgicalMetadataFields {
  chunk_id: string;
  title: string;
  breadcrumb: string;
  node_count: number;
  first_node_id: string;
  lesson?: number;
  question_range?: [number, number];
  part?: number;
  part_title?: string;
  chapter?: number;
  chapter_title?: string;
  section_title?: string;
  article_title?: string;
  subsection_title?: string;
  paragraph_range?: [number, number];
  external_url?: string;
}

export interface NodeWorkTocData {
  schema_version: SchemaVersion;
  work: string;
  work_title: string;
  text_status: TextStatus;
  chunk_count: number;
  sections: TocSectionEntry[];
}

export type WorkTocData = ChapterWorkTocData | NodeWorkTocData;

export function isChapterWorkToc(toc: WorkTocData): toc is ChapterWorkTocData {
  return "books" in toc && Array.isArray(toc.books);
}

export function isNodeWorkToc(toc: WorkTocData): toc is NodeWorkTocData {
  return "sections" in toc && Array.isArray(toc.sections);
}

export interface BookShardManifestEntry {
  strategy: "book_shard";
  index_path: string;
  shard_pattern: string;
}

export interface WorkMapManifestEntry {
  strategy: "work_map";
  index_path: string;
}

export type RoutesManifestEntry = BookShardManifestEntry | WorkMapManifestEntry;

export interface RoutesManifestData {
  schema_version: SchemaVersion;
  works: Record<string, RoutesManifestEntry>;
}

export interface BookShardRouteIndex {
  schema_version: SchemaVersion;
  work: string;
  work_title: string;
  chapter_count: number;
  verse_count: number;
  books: Record<string, string>;
  chapters: Record<string, string>;
}

export interface BookShardNodesData {
  schema_version: SchemaVersion;
  work: string;
  osis: string;
  node_count: number;
  nodes: Record<string, string>;
}

export interface WorkMapRangeEntry {
  start: number;
  end: number;
  chunk_id: string;
}

export interface WorkMapRouteIndex {
  schema_version: SchemaVersion;
  work: string;
  work_title: string;
  node_count: number;
  nodes: Record<string, string>;
  ranges?: WorkMapRangeEntry[];
}

export interface ResolvedNodeRoute {
  work: string;
  chunkId: string;
  focusNodeId: string;
}

export interface ScriptureCitation {
  raw?: string;
  label?: string;
  display?: string;
  scheme?: VersificationScheme | string;
  osis?: string;
  chapter?: number | string;
  chapter_end?: number | string;
  verse?: number;
  verse_end?: number;
  subverse?: string;
  subverse_end?: string;
  following?: boolean;
  granularity?: string;
  qualifier?: string;
  is_superscription?: boolean;
  exact?: boolean;
  note?: string;
  dual_label?: string;
  target_work?: string;
  paragraph?: number;
  relationship?: string;
  target: string;
  targets?: string[];
}

export interface ModernVerseRef {
  chapter: number | string;
  verse: number;
  label: string;
  verse_end?: number;
  is_superscription?: boolean;
  note?: string;
}

export interface ChapterVersificationMeta {
  scheme: VersificationScheme;
  title_differs: boolean;
  chapter_differs: boolean;
  vulgate_title: string;
  modern_title: string;
  modern_abbrev: string;
  modern_chapters: Array<number | string>;
  dual_label: string;
  has_verse_differences: boolean;
}

export interface DouayRheimsVerseNode {
  id: string;
  verse: string;
  verse_number: number;
  label: string;
  dual_label?: string;
  modern_ref?: ModernVerseRef;
  text: string;
  paragraph_start?: boolean;
  poetry?: boolean;
  stanza_start?: boolean;
  footnotes?: string[];
  citations?: ScriptureCitation[];
  outgoing_count: number;
  backlink_count: number;
}

export interface BaltimoreCatechismNode {
  id: string;
  type: "prayer" | "lesson_intro" | "qa";
  lesson: number;
  prayer_number?: number;
  question_number?: number;
  council_question?: number;
  title?: string;
  section_title?: string;
  question?: string;
  text: string;
  notes?: string[];
  citations?: ScriptureCitation[];
  label: string;
  outgoing_count: number;
  backlink_count: number;
}

export interface CatechismOfTrentNode {
  id: string;
  part: number;
  chapter: number;
  paragraph: number;
  part_title: string;
  chapter_title: string;
  section_title?: string;
  breadcrumb: string;
  text: string;
  footnotes?: string[];
  citations?: ScriptureCitation[];
  label: string;
  outgoing_count: number;
  backlink_count: number;
}

export interface CatechismCccNode extends ExternalCopyrightGuard {
  id: string;
  paragraph: number;
  label: string;
  part: number;
  part_title: string;
  section_title?: string;
  chapter_title?: string;
  article_title?: string;
  subsection_title?: string;
  breadcrumb: string;
  external_url: string;
  citations?: ScriptureCitation[];
  outgoing_count: number;
  backlink_count: number;
}

export interface GenericPublicDomainNode extends LiturgicalMetadataFields {
  id: string;
  label: string;
  title?: string;
  section_title?: string;
  breadcrumb?: string;
  latin_text?: string;
  rubrics?: string[];
  poetry?: boolean;
  stanza_start?: boolean;
  text: string;
  footnotes?: string[];
  notes?: string[];
  citations?: ScriptureCitation[];
  outgoing_count: number;
  backlink_count: number;
}

export type ReaderNode =
  | DouayRheimsVerseNode
  | BaltimoreCatechismNode
  | CatechismOfTrentNode
  | CatechismCccNode
  | GenericPublicDomainNode;

export interface ReaderChunkBase {
  schema_version: SchemaVersion;
  work: string;
  work_title: string;
  text_status: TextStatus;
  chunk_id: string;
  title: string;
  breadcrumb: string;
  prev_chunk_id: string | null;
  next_chunk_id: string | null;
  links_path: string;
  outgoing_count: number;
  backlink_count: number;
  node_count: number;
}

export interface ChapterChunkData extends ReaderChunkBase {
  work: "douay-rheims";
  text_status: "public_domain";
  node_id: string;
  dual_label?: string;
  book: BookMetadata;
  chapter: string;
  versification: ChapterVersificationMeta;
  chapter_backlink_count?: number;
  nodes: DouayRheimsVerseNode[];
}

export interface BaltimoreCatechismChunkData extends ReaderChunkBase {
  work: "baltimore-catechism";
  text_status: "public_domain";
  lesson: number;
  question_range?: [number, number];
  nodes: BaltimoreCatechismNode[];
}

export interface CatechismOfTrentChunkData extends ReaderChunkBase {
  work: "catechism-of-trent";
  text_status: "public_domain";
  part: number;
  part_title: string;
  chapter: number;
  chapter_title: string;
  chapter_quote?: string;
  nodes: CatechismOfTrentNode[];
}

export interface CatechismCccChunkData
  extends ReaderChunkBase,
    ExternalCopyrightGuard {
  work: string;
  text_status: "external_copyrighted";
  part?: number;
  part_title?: string;
  section_title?: string;
  chapter_title?: string;
  article_title?: string;
  subsection_title?: string;
  paragraph_range?: [number, number];
  external_url?: string;
  nodes: CatechismCccNode[];
}

export interface GenericPublicDomainChunkData
  extends ReaderChunkBase,
    LiturgicalMetadataFields {
  text_status: "public_domain";
  nodes: GenericPublicDomainNode[];
}

export type ReaderChunkData =
  | ChapterChunkData
  | BaltimoreCatechismChunkData
  | CatechismOfTrentChunkData
  | CatechismCccChunkData
  | GenericPublicDomainChunkData;

export interface OutgoingEdgeRecord {
  target: string;
  target_work: string;
  target_work_title: string;
  target_text_status: TextStatus;
  target_chunk_id: string;
  target_label: string;
  target_dual_label?: string;
  target_breadcrumb: string;
  relationship: string;
  origin: string;
  citation_label?: string;
  qualifier?: string;
  note?: string;
  link_set?: string;
  exact?: boolean;
  external_url?: string;
  snippet?: string;
}

export interface BacklinkEdgeRecord {
  source: string;
  source_work: string;
  source_work_title: string;
  source_text_status: TextStatus;
  source_chunk_id: string;
  source_label: string;
  source_dual_label?: string;
  source_breadcrumb: string;
  relationship: string;
  origin: string;
  citation_label?: string;
  qualifier?: string;
  note?: string;
  link_set?: string;
  exact?: boolean;
  external_url?: string;
  snippet?: string;
}

export interface ChunkLinksData {
  schema_version: SchemaVersion;
  work: string;
  work_title: string;
  text_status: TextStatus;
  chunk_id: string;
  outgoing_count: number;
  backlink_count: number;
  outgoing: Record<string, OutgoingEdgeRecord[]>;
  backlinks: Record<string, BacklinkEdgeRecord[]>;
}

export interface VersificationBookEntry extends BookMetadata {
  vulgate_abbrev: string;
  vulgate_abbreviations: string[];
  modern_abbrev: string;
  modern_abbreviations: string[];
  aliases?: string[];
  vulgate_chapters: number;
  modern_chapters: number;
  vulgate_chapter_verses: Record<string, number>;
  title_differs: boolean;
}

export interface VersificationSegment {
  v_chapter: number | string;
  v_start: number;
  v_end: number;
  m_chapter: number | string;
  m_start: number;
  m_end: number;
  note?: string;
}

export interface PsalmVersificationEntry {
  vulgate_chapter: number;
  vulgate_verses: number;
  modern_chapters: number[];
  superscription_mode: "none" | "inline_v1" | "separate_v1" | "separate_v1_v2";
  segments: VersificationSegment[];
}

export interface BookRuleEntry {
  osis: string;
  description: string;
  segments: VersificationSegment[];
}

export interface VersificationBundleData {
  schema_version: SchemaVersion;
  work: string;
  work_title: string;
  vulgate_scheme: VersificationScheme;
  modern_scheme: VersificationScheme;
  book_count: number;
  books: VersificationBookEntry[];
  lookup: {
    vulgate: Record<string, string>;
    modern: Record<string, string>;
    alias: Record<string, string>;
  };
  english_modern_boundary_books: string[];
  psalms: {
    description?: string;
    entries: PsalmVersificationEntry[];
  };
  book_rules: BookRuleEntry[];
}
