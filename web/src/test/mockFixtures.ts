import type { FetchLike } from "../data/client";
import type {
  BookShardNodesData,
  BookShardRouteIndex,
  CatalogData,
  ChapterWorkTocData,
  ChunkLinksData,
  NodeWorkTocData,
  ReaderChunkData,
  RoutesManifestData,
  TocMasterData,
  WorkMapRouteIndex,
} from "../types/corpus";

export const MOCK_CATALOG: CatalogData = {
  schema_version: "1.0.0",
  project: "Canon Contextus",
  website: "https://canoncontextus.org",
  license: "The Unlicense (Public Domain)",
  stats: {
    work_count: 4,
    chunk_count: 1785,
    node_count: 43580,
    outgoing_edge_count: 390612,
    reverse_backlink_count: 390612,
    link_set_count: 6,
  },
  works: [
    {
      work: "douay-rheims",
      work_title: "Douay-Rheims Catholic Bible (1899)",
      text_status: "public_domain",
      language: "en",
      versification_scheme: "vulgate",
      edition: "John Murphy Company, Baltimore, 1899",
      toc_path: "toc/douay-rheims.json",
      routing_path: "routes/douay-rheims.json",
      chunk_count: 1336,
      node_count: 37149,
      default_chunk_id: "Gen.1",
      default_node_id: "douay-rheims:Gen.1.1",
      outgoing_edge_count: 376648,
      incoming_backlink_count: 387046,
    },
    {
      work: "baltimore-catechism",
      work_title: "Baltimore Catechism No. 3 (1885)",
      text_status: "public_domain",
      language: "en",
      citation_scheme: "vulgate",
      edition: "Benziger Brothers, 1885 / 1891",
      toc_path: "toc/baltimore-catechism.json",
      routing_path: "routes/baltimore-catechism.json",
      chunk_count: 39,
      node_count: 1423,
      default_chunk_id: "P",
      default_node_id: "baltimore-catechism:P.1",
      outgoing_edge_count: 91,
      incoming_backlink_count: 0,
    },
    {
      work: "catechism-of-trent",
      work_title: "Catechism of the Council of Trent (1923)",
      text_status: "public_domain",
      language: "en",
      citation_scheme: "vulgate",
      edition: "McHugh and Callan, Joseph F. Wagner, 1923",
      toc_path: "toc/catechism-of-trent.json",
      routing_path: "routes/catechism-of-trent.json",
      chunk_count: 42,
      node_count: 2143,
      default_chunk_id: "0.1",
      default_node_id: "catechism-of-trent:0.1.1",
      outgoing_edge_count: 1625,
      incoming_backlink_count: 0,
    },
    {
      work: "catechism-ccc",
      work_title: "Catechism of the Catholic Church (1992 Citation Index)",
      text_status: "external_copyrighted",
      language: "en",
      citation_scheme: "modern",
      official_external_url: "https://www.vatican.va/archive/ENG0015/_INDEX.HTM",
      toc_path: "toc/catechism-ccc.json",
      routing_path: "routes/catechism-ccc.json",
      chunk_count: 368,
      node_count: 2865,
      default_chunk_id: "1-3",
      default_node_id: "catechism-ccc:1",
      outgoing_edge_count: 12248,
      incoming_backlink_count: 3566,
    },
  ],
};

export const MOCK_MASTER_TOC: TocMasterData = {
  schema_version: "1.0.0",
  works: MOCK_CATALOG.works.map((w) => ({
    work: w.work,
    work_title: w.work_title,
    text_status: w.text_status,
    toc_path: w.toc_path,
    chunk_count: w.chunk_count,
    node_count: w.node_count,
    default_chunk_id: w.default_chunk_id,
    default_node_id: w.default_node_id,
  })),
};

export const MOCK_ROUTES_MANIFEST: RoutesManifestData = {
  schema_version: "1.0.0",
  works: {
    "douay-rheims": {
      strategy: "book_shard",
      index_path: "routes/douay-rheims.json",
      shard_pattern: "routes/douay-rheims/{book}.json",
    },
    "baltimore-catechism": {
      strategy: "work_map",
      index_path: "routes/baltimore-catechism.json",
    },
    "catechism-of-trent": {
      strategy: "work_map",
      index_path: "routes/catechism-of-trent.json",
    },
    "catechism-ccc": {
      strategy: "work_map",
      index_path: "routes/catechism-ccc.json",
    },
  },
};

const DR_ROUTE_INDEX: BookShardRouteIndex = {
  schema_version: "1.0.0",
  work: "douay-rheims",
  work_title: "Douay-Rheims Catholic Bible (1899)",
  chapter_count: 3,
  verse_count: 4,
  books: {
    John: "routes/douay-rheims/John.json",
    Sir: "routes/douay-rheims/Sir.json",
    Ps: "routes/douay-rheims/Ps.json",
  },
  chapters: {
    "douay-rheims:John.6": "John.6",
    "douay-rheims:John.5": "John.5",
    "douay-rheims:Sir.P": "Sir.P",
    "douay-rheims:Ps.22": "Ps.22",
  },
};

const JOHN_SHARD: BookShardNodesData = {
  schema_version: "1.0.0",
  work: "douay-rheims",
  osis: "John",
  node_count: 3,
  nodes: {
    "douay-rheims:John.5": "John.5",
    "douay-rheims:John.5.1": "John.5",
    "douay-rheims:John.6": "John.6",
    "douay-rheims:John.6.54": "John.6",
  },
};

const SIR_SHARD: BookShardNodesData = {
  schema_version: "1.0.0",
  work: "douay-rheims",
  osis: "Sir",
  node_count: 2,
  nodes: {
    "douay-rheims:Sir.P": "Sir.P",
    "douay-rheims:Sir.P.1": "Sir.P",
  },
};

const PS_SHARD: BookShardNodesData = {
  schema_version: "1.0.0",
  work: "douay-rheims",
  osis: "Ps",
  node_count: 2,
  nodes: {
    "douay-rheims:Ps.22": "Ps.22",
    "douay-rheims:Ps.22.1": "Ps.22",
  },
};

const BC_ROUTES: WorkMapRouteIndex = {
  schema_version: "1.0.0",
  work: "baltimore-catechism",
  work_title: "Baltimore Catechism No. 3 (1885)",
  node_count: 2,
  nodes: {
    "baltimore-catechism:P.1": "P",
    "baltimore-catechism:L23.Q905": "L23",
  },
};

const TRENT_ROUTES: WorkMapRouteIndex = {
  schema_version: "1.0.0",
  work: "catechism-of-trent",
  work_title: "Catechism of the Council of Trent (1923)",
  node_count: 1,
  nodes: {
    "catechism-of-trent:2.4.25": "2.4",
  },
};

const CCC_ROUTES: WorkMapRouteIndex = {
  schema_version: "1.0.0",
  work: "catechism-ccc",
  work_title: "Catechism of the Catholic Church (1992 Citation Index)",
  node_count: 1,
  nodes: {
    "catechism-ccc:1384": "1382-1401",
    "catechism-ccc:2835": "2828-2837",
  },
  ranges: [
    { start: 1382, end: 1401, chunk_id: "1382-1401" },
    { start: 2828, end: 2837, chunk_id: "2828-2837" },
  ],
};

const DR_TOC: ChapterWorkTocData = {
  schema_version: "1.0.0",
  work: "douay-rheims",
  work_title: "Douay-Rheims Catholic Bible (1899)",
  text_status: "public_domain",
  book_count: 2,
  chunk_count: 2,
  books: [
    {
      order: 26,
      testament: "OT",
      testament_order: 26,
      code: "OT-26_Sirach",
      osis: "Sir",
      usfm: "SIR",
      vulgate_title: "Ecclesiasticus",
      modern_title: "Sirach",
      deuterocanonical: true,
      has_prologue: true,
      chapter_count: 1,
      chapters: [
        {
          chunk_id: "Sir.P",
          chapter: "P",
          label: "Ecclesiasticus Prologue",
          dual_label: "Ecclesiasticus Prologue (Modern Sirach Prologue)",
          first_node_id: "douay-rheims:Sir.P.1",
          verse_count: 1,
        },
      ],
    },
    {
      order: 50,
      testament: "NT",
      testament_order: 4,
      code: "NT-04_John",
      osis: "John",
      usfm: "JHN",
      vulgate_title: "John",
      modern_title: "John",
      deuterocanonical: false,
      has_prologue: false,
      chapter_count: 1,
      chapters: [
        {
          chunk_id: "John.6",
          chapter: "6",
          label: "John 6",
          first_node_id: "douay-rheims:John.6.1",
          verse_count: 72,
        },
      ],
    },
  ],
};

const BC_TOC: NodeWorkTocData = {
  schema_version: "1.0.0",
  work: "baltimore-catechism",
  work_title: "Baltimore Catechism No. 3 (1885)",
  text_status: "public_domain",
  chunk_count: 2,
  sections: [
    {
      chunk_id: "P",
      title: "Preliminary Prayers",
      breadcrumb: "Preliminary Prayers",
      node_count: 11,
      first_node_id: "baltimore-catechism:P.1",
      lesson: 0,
    },
    {
      chunk_id: "L23",
      title: "Lesson 23: On the Ends for which the Holy Eucharist was Instituted",
      breadcrumb: "Lesson 23: On the Ends for which the Holy Eucharist was Instituted",
      node_count: 21,
      first_node_id: "baltimore-catechism:L23.Q905",
      lesson: 23,
      question_range: [895, 915],
    },
  ],
};

const TRENT_TOC: NodeWorkTocData = {
  schema_version: "1.0.0",
  work: "catechism-of-trent",
  work_title: "Catechism of the Council of Trent (1923)",
  text_status: "public_domain",
  chunk_count: 1,
  sections: [
    {
      chunk_id: "2.4",
      title: "The Sacrament of the Eucharist",
      breadcrumb: "Part II: The Sacraments > The Sacrament of the Eucharist",
      node_count: 184,
      first_node_id: "catechism-of-trent:2.4.25",
      part: 2,
      part_title: "Part II: The Sacraments",
      chapter: 4,
      chapter_title: "The Sacrament of the Eucharist",
    },
  ],
};

const CCC_TOC: NodeWorkTocData = {
  schema_version: "1.0.0",
  work: "catechism-ccc",
  work_title: "Catechism of the Catholic Church (1992 Citation Index)",
  text_status: "external_copyrighted",
  chunk_count: 1,
  sections: [
    {
      chunk_id: "1382-1401",
      title: "VI. The Paschal Banquet",
      breadcrumb: "Part II > Section Two > Chapter One > Article 3 > VI. The Paschal Banquet",
      node_count: 20,
      first_node_id: "catechism-ccc:1384",
      part: 2,
      part_title: "Part II: The Celebration of the Christian Mystery",
      paragraph_range: [1382, 1401],
      external_url: "https://www.vatican.va/archive/ENG0015/__P42.HTM",
    },
  ],
};

const CHUNK_JOHN_6: ReaderChunkData = {
  schema_version: "1.0.0",
  work: "douay-rheims",
  work_title: "Douay-Rheims Catholic Bible (1899)",
  text_status: "public_domain",
  chunk_id: "John.6",
  node_id: "douay-rheims:John.6",
  title: "John 6",
  breadcrumb: "Douay-Rheims Catholic Bible (1899) > John > John 6",
  book: {
    order: 50,
    testament: "NT",
    testament_order: 4,
    code: "NT-04_John",
    osis: "John",
    usfm: "JHN",
    vulgate_title: "John",
    modern_title: "John",
    deuterocanonical: false,
    has_prologue: false,
  },
  chapter: "6",
  versification: {
    scheme: "vulgate",
    title_differs: false,
    chapter_differs: false,
    vulgate_title: "John",
    modern_title: "John",
    modern_abbrev: "Jn",
    modern_chapters: [6],
    dual_label: "John 6",
    has_verse_differences: true,
  },
  prev_chunk_id: "John.5",
  next_chunk_id: null,
  links_path: "links/douay-rheims/John.6.json",
  outgoing_count: 1,
  backlink_count: 2,
  node_count: 1,
  nodes: [
    {
      id: "douay-rheims:John.6.54",
      verse: "54",
      verse_number: 54,
      label: "John 6:54",
      dual_label: "John 6:54 (Modern Jn 6:53)",
      modern_ref: {
        chapter: 6,
        verse: 53,
        label: "Jn 6:53",
      },
      text: "Then Jesus said to them: Amen, amen I say unto you: Except you eat the flesh of the Son of man, and drink his blood, you shall not have life in you.",
      outgoing_count: 1,
      backlink_count: 2,
    },
  ],
};

const CHUNK_JOHN_5: ReaderChunkData = {
  ...CHUNK_JOHN_6,
  chunk_id: "John.5",
  node_id: "douay-rheims:John.5",
  title: "John 5",
  chapter: "5",
  prev_chunk_id: null,
  next_chunk_id: "John.6",
  links_path: "links/douay-rheims/John.5.json",
  nodes: [
    {
      id: "douay-rheims:John.5.1",
      verse: "1",
      verse_number: 1,
      label: "John 5:1",
      text: "After these things was a festival day of the Jews, and Jesus went up to Jerusalem.",
      outgoing_count: 0,
      backlink_count: 0,
    },
  ],
};

const CHUNK_SIR_P: ReaderChunkData = {
  schema_version: "1.0.0",
  work: "douay-rheims",
  work_title: "Douay-Rheims Catholic Bible (1899)",
  text_status: "public_domain",
  chunk_id: "Sir.P",
  node_id: "douay-rheims:Sir.P",
  title: "Ecclesiasticus Prologue",
  dual_label: "Ecclesiasticus Prologue (Modern Sirach Prologue)",
  breadcrumb:
    "Douay-Rheims Catholic Bible (1899) > Ecclesiasticus > Ecclesiasticus Prologue",
  book: {
    order: 26,
    testament: "OT",
    testament_order: 26,
    code: "OT-26_Sirach",
    osis: "Sir",
    usfm: "SIR",
    vulgate_title: "Ecclesiasticus",
    modern_title: "Sirach",
    deuterocanonical: true,
    has_prologue: true,
  },
  chapter: "P",
  versification: {
    scheme: "vulgate",
    title_differs: true,
    chapter_differs: false,
    vulgate_title: "Ecclesiasticus",
    modern_title: "Sirach",
    modern_abbrev: "Sir",
    modern_chapters: ["P"],
    dual_label: "Ecclesiasticus Prologue (Modern Sirach Prologue)",
    has_verse_differences: true,
  },
  prev_chunk_id: null,
  next_chunk_id: null,
  links_path: "links/douay-rheims/Sir.P.json",
  outgoing_count: 0,
  backlink_count: 0,
  node_count: 1,
  nodes: [
    {
      id: "douay-rheims:Sir.P.1",
      verse: "1",
      verse_number: 1,
      label: "Ecclesiasticus Prologue:1",
      dual_label: "Ecclesiasticus Prologue:1 (Modern Sir Prol:1)",
      text: "The knowledge of many and great things hath been shewn us by the law.",
      outgoing_count: 0,
      backlink_count: 0,
    },
  ],
};

const CHUNK_TRENT_2_4: ReaderChunkData = {
  schema_version: "1.0.0",
  work: "catechism-of-trent",
  work_title: "Catechism of the Council of Trent (1923)",
  text_status: "public_domain",
  chunk_id: "2.4",
  title: "The Sacrament of the Eucharist",
  breadcrumb: "Part II: The Sacraments > The Sacrament of the Eucharist",
  part: 2,
  part_title: "Part II: The Sacraments",
  chapter: 4,
  chapter_title: "The Sacrament of the Eucharist",
  prev_chunk_id: null,
  next_chunk_id: null,
  links_path: "links/catechism-of-trent/2.4.json",
  outgoing_count: 1,
  backlink_count: 0,
  node_count: 1,
  nodes: [
    {
      id: "catechism-of-trent:2.4.25",
      part: 2,
      chapter: 4,
      paragraph: 25,
      part_title: "Part II: The Sacraments",
      chapter_title: "The Sacrament of the Eucharist",
      section_title: "Real Presence",
      breadcrumb: "Part II: The Sacraments > The Sacrament of the Eucharist",
      text: "Christ Our Lord instituted this *most holy* Sacrament at the Last Supper.",
      citations: [
        {
          raw: "John 6:54",
          label: "John 6:54",
          scheme: "vulgate",
          osis: "John",
          chapter: 6,
          verse: 54,
          target: "douay-rheims:John.6.54",
          targets: ["douay-rheims:John.6.54"],
        },
      ],
      label: "Trent 2.4.25",
      outgoing_count: 1,
      backlink_count: 0,
    },
  ],
};

const CHUNK_BC_L23: ReaderChunkData = {
  schema_version: "1.0.0",
  work: "baltimore-catechism",
  work_title: "Baltimore Catechism No. 3 (1885)",
  text_status: "public_domain",
  chunk_id: "L23",
  title: "Lesson 23: On the Ends for which the Holy Eucharist was Instituted",
  breadcrumb: "Lesson 23: On the Ends for which the Holy Eucharist was Instituted",
  lesson: 23,
  question_range: [895, 915],
  prev_chunk_id: "P",
  next_chunk_id: null,
  links_path: "links/baltimore-catechism/L23.json",
  outgoing_count: 0,
  backlink_count: 0,
  node_count: 1,
  nodes: [
    {
      id: "baltimore-catechism:L23.Q905",
      type: "qa",
      lesson: 23,
      question_number: 905,
      question: "How should we prepare to receive Holy Communion?",
      text: "To receive Holy Communion worthily, it is necessary to be in the state of grace and to be fasting.",
      label: "Lesson 23, Q. 905",
      outgoing_count: 0,
      backlink_count: 0,
    },
  ],
};

const CHUNK_BC_P: ReaderChunkData = {
  schema_version: "1.0.0",
  work: "baltimore-catechism",
  work_title: "Baltimore Catechism No. 3 (1885)",
  text_status: "public_domain",
  chunk_id: "P",
  title: "Preliminary Prayers",
  breadcrumb: "Preliminary Prayers",
  lesson: 0,
  prev_chunk_id: null,
  next_chunk_id: "L23",
  links_path: "links/baltimore-catechism/P.json",
  outgoing_count: 0,
  backlink_count: 0,
  node_count: 1,
  nodes: [
    {
      id: "baltimore-catechism:P.1",
      type: "prayer",
      lesson: 0,
      prayer_number: 1,
      title: "The Lord's Prayer",
      text: "Our Father, who art in heaven, hallowed be Thy name.",
      label: "Prayer 1: The Lord's Prayer",
      outgoing_count: 0,
      backlink_count: 0,
    },
  ],
};

const CHUNK_CCC_1382: ReaderChunkData = {
  schema_version: "1.0.0",
  work: "catechism-ccc",
  work_title: "Catechism of the Catholic Church (1992 Citation Index)",
  text_status: "external_copyrighted",
  chunk_id: "1382-1401",
  title: "VI. The Paschal Banquet",
  breadcrumb:
    "Part II: The Celebration of the Christian Mystery > VI. The Paschal Banquet",
  part: 2,
  part_title: "Part II: The Celebration of the Christian Mystery",
  paragraph_range: [1382, 1401],
  external_url: "https://www.vatican.va/archive/ENG0015/__P42.HTM",
  prev_chunk_id: null,
  next_chunk_id: null,
  links_path: "links/catechism-ccc/1382-1401.json",
  outgoing_count: 2,
  backlink_count: 0,
  node_count: 1,
  nodes: [
    {
      id: "catechism-ccc:1384",
      paragraph: 1384,
      label: "CCC 1384",
      part: 2,
      part_title: "Part II: The Celebration of the Christian Mystery",
      subsection_title: "VI. The Paschal Banquet",
      breadcrumb:
        "Part II: The Celebration of the Christian Mystery > VI. The Paschal Banquet",
      external_url: "https://www.vatican.va/archive/ENG0015/__P42.HTM",
      citations: [
        {
          label: "CCC 2835",
          target_work: "catechism-ccc",
          paragraph: 2835,
          relationship: "cross_reference",
          target: "catechism-ccc:2835",
          targets: ["catechism-ccc:2835"],
        },
        {
          raw: "John 6:53",
          label: "John 6:53",
          scheme: "modern",
          osis: "John",
          chapter: 6,
          verse: 53,
          target: "douay-rheims:John.6.54",
          targets: ["douay-rheims:John.6.54"],
        },
      ],
      outgoing_count: 2,
      backlink_count: 0,
    },
  ],
};

const CHUNK_CCC_2828: ReaderChunkData = {
  schema_version: "1.0.0",
  work: "catechism-ccc",
  work_title: "Catechism of the Catholic Church (1992 Citation Index)",
  text_status: "external_copyrighted",
  chunk_id: "2828-2837",
  title: "IV. \"Give Us This Day Our Daily Bread\"",
  breadcrumb: "Part IV: Christian Prayer > Give Us This Day Our Daily Bread",
  part: 4,
  part_title: "Part IV: Christian Prayer",
  paragraph_range: [2828, 2837],
  external_url: "https://www.vatican.va/archive/ENG0015/__PAA.HTM",
  prev_chunk_id: null,
  next_chunk_id: null,
  links_path: "links/catechism-ccc/2828-2837.json",
  outgoing_count: 0,
  backlink_count: 1,
  node_count: 1,
  nodes: [
    {
      id: "catechism-ccc:2835",
      paragraph: 2835,
      label: "CCC 2835",
      part: 4,
      part_title: "Part IV: Christian Prayer",
      breadcrumb: "Part IV: Christian Prayer > Give Us This Day Our Daily Bread",
      external_url: "https://www.vatican.va/archive/ENG0015/__PAA.HTM",
      outgoing_count: 0,
      backlink_count: 1,
    },
  ],
};

const LINKS_JOHN_6: ChunkLinksData = {
  schema_version: "1.0.0",
  work: "douay-rheims",
  work_title: "Douay-Rheims Catholic Bible (1899)",
  text_status: "public_domain",
  chunk_id: "John.6",
  outgoing_count: 0,
  backlink_count: 1,
  outgoing: {},
  backlinks: {
    "douay-rheims:John.6.54": [
      {
        source: "catechism-ccc:1384",
        source_work: "catechism-ccc",
        source_work_title: "Catechism of the Catholic Church (1992 Citation Index)",
        source_text_status: "external_copyrighted",
        source_chunk_id: "1382-1401",
        source_label: "CCC 1384",
        source_breadcrumb: "Part II > VI. The Paschal Banquet",
        relationship: "citation",
        origin: "inline_citation",
        citation_label: "John 6:53",
        external_url: "https://www.vatican.va/archive/ENG0015/__P42.HTM",
      },
    ],
  },
};

export function createFixtureMap(): Record<string, unknown> {
  return {
    "/data/catalog.json": MOCK_CATALOG,
    "/data/toc.json": MOCK_MASTER_TOC,
    "/data/toc/douay-rheims.json": DR_TOC,
    "/data/toc/baltimore-catechism.json": BC_TOC,
    "/data/toc/catechism-of-trent.json": TRENT_TOC,
    "/data/toc/catechism-ccc.json": CCC_TOC,
    "/data/routes.json": MOCK_ROUTES_MANIFEST,
    "/data/routes/douay-rheims.json": DR_ROUTE_INDEX,
    "/data/routes/douay-rheims/John.json": JOHN_SHARD,
    "/data/routes/douay-rheims/Sir.json": SIR_SHARD,
    "/data/routes/douay-rheims/Ps.json": PS_SHARD,
    "/data/routes/baltimore-catechism.json": BC_ROUTES,
    "/data/routes/catechism-of-trent.json": TRENT_ROUTES,
    "/data/routes/catechism-ccc.json": CCC_ROUTES,
    "/data/chunks/douay-rheims/John.6.json": CHUNK_JOHN_6,
    "/data/chunks/douay-rheims/John.5.json": CHUNK_JOHN_5,
    "/data/chunks/douay-rheims/Sir.P.json": CHUNK_SIR_P,
    "/data/chunks/catechism-of-trent/2.4.json": CHUNK_TRENT_2_4,
    "/data/chunks/baltimore-catechism/L23.json": CHUNK_BC_L23,
    "/data/chunks/baltimore-catechism/P.json": CHUNK_BC_P,
    "/data/chunks/catechism-ccc/1382-1401.json": CHUNK_CCC_1382,
    "/data/chunks/catechism-ccc/2828-2837.json": CHUNK_CCC_2828,
    "/data/links/douay-rheims/John.6.json": LINKS_JOHN_6,
  };
}

export function createMockFetch(
  fixtures: Record<string, unknown>,
  calls?: string[],
): FetchLike {
  return async (input) => {
    const url = typeof input === "string" ? input : input.toString();
    if (calls) {
      calls.push(url);
    }
    if (!Object.prototype.hasOwnProperty.call(fixtures, url)) {
      return new Response(JSON.stringify({ error: "Not found" }), {
        status: 404,
        statusText: "Not Found",
        headers: { "Content-Type": "application/json" },
      });
    }
    return new Response(JSON.stringify(fixtures[url]), {
      status: 200,
      statusText: "OK",
      headers: { "Content-Type": "application/json" },
    });
  };
}
