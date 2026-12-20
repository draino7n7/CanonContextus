import { render, screen, waitFor, within } from "@testing-library/react";
import userEvent from "@testing-library/user-event";
import { afterEach, beforeEach, describe, expect, it, vi } from "vitest";
import App from "../App";
import { createDataClient } from "../data/client";
import { READER_MODE_STORAGE_KEY } from "../lib/readerMode";
import { READER_SETTINGS_STORAGE_KEY } from "../lib/readerSettings";
import globalCss from "../styles/global.css?raw";
import {
  createExtendedFixtureMap,
  createMockFetch,
} from "../test/mockFixtures";
import type { ChapterChunkData } from "../types/corpus";

function createReadEreaderFixtureMap(): Record<string, unknown> {
  const base = createExtendedFixtureMap();

  const drRouteIndex = base["/data/routes/douay-rheims.json"] as {
    books: Record<string, string>;
    chapters: Record<string, string>;
  };

  const updatedDrRouteIndex = {
    ...drRouteIndex,
    books: {
      ...drRouteIndex.books,
      Song: "routes/douay-rheims/Song.json",
      Job: "routes/douay-rheims/Job.json",
    },
    chapters: {
      ...drRouteIndex.chapters,
      "douay-rheims:Song.1": "Song.1",
      "douay-rheims:Ps.3": "Ps.3",
      "douay-rheims:Job.42": "Job.42",
    },
  };

  const songShard = {
    schema_version: "1.0.0",
    work: "douay-rheims",
    osis: "Song",
    node_count: 4,
    nodes: {
      "douay-rheims:Song.1": "Song.1",
      "douay-rheims:Song.1.1": "Song.1",
      "douay-rheims:Song.1.2": "Song.1",
      "douay-rheims:Song.1.6": "Song.1",
    },
  };

  const jobShard = {
    schema_version: "1.0.0",
    work: "douay-rheims",
    osis: "Job",
    node_count: 5,
    nodes: {
      "douay-rheims:Job.42": "Job.42",
      "douay-rheims:Job.42.1": "Job.42",
      "douay-rheims:Job.42.7": "Job.42",
    },
  };

  const johnShard = base["/data/routes/douay-rheims/John.json"] as {
    nodes: Record<string, string>;
  };
  const updatedJohnShard = {
    ...johnShard,
    nodes: {
      ...johnShard.nodes,
      "douay-rheims:John.6.1": "John.6",
      "douay-rheims:John.6.2": "John.6",
      "douay-rheims:John.6.52": "John.6",
      "douay-rheims:John.6.53": "John.6",
    },
  };

  const psShard = base["/data/routes/douay-rheims/Ps.json"] as {
    nodes: Record<string, string>;
  };
  const updatedPsShard = {
    ...psShard,
    nodes: {
      ...psShard.nodes,
      "douay-rheims:Ps.3": "Ps.3",
      "douay-rheims:Ps.3.1": "Ps.3",
    },
  };

  const chunkJohn6: ChapterChunkData = {
    ...(base["/data/chunks/douay-rheims/John.6.json"] as ChapterChunkData),
    prev_chunk_id: "John.5",
    next_chunk_id: "Song.1",
    node_count: 5,
    nodes: [
      {
        id: "douay-rheims:John.6.1",
        verse: "1",
        verse_number: 1,
        label: "John 6:1",
        text: "After these things Jesus went over the sea of Galilee.",
        paragraph_start: true,
        outgoing_count: 2,
        backlink_count: 1,
      },
      {
        id: "douay-rheims:John.6.2",
        verse: "2",
        verse_number: 2,
        label: "John 6:2",
        text: "And a great multitude followed him.",
        outgoing_count: 1,
        backlink_count: 0,
      },
      {
        id: "douay-rheims:John.6.52",
        verse: "52",
        verse_number: 52,
        label: "John 6:52",
        dual_label: "John 6:52 (Modern Jn 6:51)",
        modern_ref: { chapter: 6, verse: 51, label: "Jn 6:51" },
        text: "If any man eat of this bread, he shall live for ever.",
        paragraph_start: true,
        outgoing_count: 3,
        backlink_count: 4,
      },
      {
        id: "douay-rheims:John.6.53",
        verse: "53",
        verse_number: 53,
        label: "John 6:53",
        dual_label: "John 6:53 (Modern Jn 6:52)",
        modern_ref: { chapter: 6, verse: 52, label: "Jn 6:52" },
        text: "The Jews therefore strove among themselves.",
        outgoing_count: 1,
        backlink_count: 2,
      },
      {
        id: "douay-rheims:John.6.54",
        verse: "54",
        verse_number: 54,
        label: "John 6:54",
        dual_label: "John 6:54 (Modern Jn 6:53)",
        modern_ref: { chapter: 6, verse: 53, label: "Jn 6:53" },
        text: "Then Jesus said to them: Amen, amen I say unto you: *Except* you eat the flesh of the Son of man.",
        paragraph_start: true,
        footnotes: [
          "Except you eat.... To receive the body and blood of Christ is a divine precept.",
        ],
        citations: [
          {
            raw: "Ver. 52",
            label: "John 6:52",
            target: "douay-rheims:John.6.52",
            targets: ["douay-rheims:John.6.52"],
          },
        ],
        outgoing_count: 4,
        backlink_count: 6,
      },
    ],
  };

  const chunkGen1: ChapterChunkData = {
    schema_version: "1.0.0",
    work: "douay-rheims",
    work_title: "Douay-Rheims Catholic Bible (1899)",
    text_status: "public_domain",
    chunk_id: "Gen.1",
    node_id: "douay-rheims:Gen.1",
    title: "Genesis 1",
    breadcrumb: "Douay-Rheims Catholic Bible (1899) > Genesis > Genesis 1",
    book: {
      order: 1,
      testament: "OT",
      testament_order: 1,
      code: "OT-01_Genesis",
      osis: "Gen",
      usfm: "GEN",
      vulgate_title: "Genesis",
      modern_title: "Genesis",
      deuterocanonical: false,
      has_prologue: false,
    },
    chapter: "1",
    versification: {
      scheme: "vulgate",
      title_differs: false,
      chapter_differs: false,
      vulgate_title: "Genesis",
      modern_title: "Genesis",
      modern_abbrev: "Gn",
      modern_chapters: [1],
      dual_label: "Genesis 1",
      has_verse_differences: false,
    },
    prev_chunk_id: null,
    next_chunk_id: null,
    links_path: "links/douay-rheims/Gen.1.json",
    outgoing_count: 0,
    backlink_count: 0,
    node_count: 2,
    nodes: [
      {
        id: "douay-rheims:Gen.1.1",
        verse: "1",
        verse_number: 1,
        label: "Genesis 1:1",
        text: "In the beginning God created heaven, and earth.",
        outgoing_count: 0,
        backlink_count: 0,
      },
      {
        id: "douay-rheims:Gen.1.2",
        verse: "2",
        verse_number: 2,
        label: "Genesis 1:2",
        text: "And the earth was void and empty.",
        outgoing_count: 0,
        backlink_count: 0,
      },
    ],
  };

  const chunkSong1: ChapterChunkData = {
    schema_version: "1.0.0",
    work: "douay-rheims",
    work_title: "Douay-Rheims Catholic Bible (1899)",
    text_status: "public_domain",
    chunk_id: "Song.1",
    node_id: "douay-rheims:Song.1",
    title: "Canticle of Canticles 1",
    dual_label: "Canticle of Canticles 1 (Modern Song of Songs 1)",
    breadcrumb:
      "Douay-Rheims Catholic Bible (1899) > Canticle of Canticles > Canticle of Canticles 1",
    book: {
      order: 24,
      testament: "OT",
      testament_order: 24,
      code: "OT-24_Song-of-Songs",
      osis: "Song",
      usfm: "SNG",
      vulgate_title: "Canticle of Canticles",
      modern_title: "Song of Songs",
      deuterocanonical: false,
      has_prologue: false,
    },
    chapter: "1",
    versification: {
      scheme: "vulgate",
      title_differs: true,
      chapter_differs: false,
      vulgate_title: "Canticle of Canticles",
      modern_title: "Song of Songs",
      modern_abbrev: "Sg",
      modern_chapters: [1],
      dual_label: "Canticle of Canticles 1 (Modern Song of Songs 1)",
      has_verse_differences: true,
    },
    prev_chunk_id: "John.6",
    next_chunk_id: "Ps.22",
    links_path: "links/douay-rheims/Song.1.json",
    outgoing_count: 1,
    backlink_count: 0,
    node_count: 3,
    nodes: [
      {
        id: "douay-rheims:Song.1.1",
        verse: "1",
        verse_number: 1,
        label: "Canticle of Canticles 1:1",
        dual_label: "Canticle of Canticles 1:1 (Modern Sg 1:1-2)",
        modern_ref: {
          chapter: 1,
          verse: 1,
          verse_end: 2,
          label: "Sg 1:1-2",
          note: "Modern Song 1:1 is the superscription; Douay-Rheims starts at 1:1 (Modern 1:2)",
        },
        text: "Let him kiss me with the kiss of his mouth: for thy breasts are better than wine,",
        poetry: true,
        stanza_start: true,
        footnotes: [
          "Let him kiss me.... The church, the spouse of Christ, prays that he may love her.",
        ],
        outgoing_count: 1,
        backlink_count: 0,
      },
      {
        id: "douay-rheims:Song.1.2",
        verse: "2",
        verse_number: 2,
        label: "Canticle of Canticles 1:2",
        modern_ref: { chapter: 1, verse: 3, label: "Sg 1:3" },
        text: "Smelling sweet of the best ointments.",
        poetry: true,
        outgoing_count: 0,
        backlink_count: 0,
      },
      {
        id: "douay-rheims:Song.1.6",
        verse: "6",
        verse_number: 6,
        label: "Canticle of Canticles 1:6",
        modern_ref: { chapter: 1, verse: 7, label: "Sg 1:7" },
        text: "Shew me, O thou whom my soul loveth, where thou feedest.",
        poetry: true,
        stanza_start: true,
        outgoing_count: 0,
        backlink_count: 0,
      },
    ],
  };

  const chunkPs3: ChapterChunkData = {
    schema_version: "1.0.0",
    work: "douay-rheims",
    work_title: "Douay-Rheims Catholic Bible (1899)",
    text_status: "public_domain",
    chunk_id: "Ps.3",
    node_id: "douay-rheims:Ps.3",
    title: "Psalm 3",
    breadcrumb: "Douay-Rheims Catholic Bible (1899) > Psalms > Psalm 3",
    book: {
      order: 21,
      testament: "OT",
      testament_order: 21,
      code: "OT-21_Psalms",
      osis: "Ps",
      usfm: "PSA",
      vulgate_title: "Psalms",
      modern_title: "Psalms",
      deuterocanonical: false,
      has_prologue: false,
    },
    chapter: "3",
    versification: {
      scheme: "vulgate",
      title_differs: false,
      chapter_differs: false,
      vulgate_title: "Psalms",
      modern_title: "Psalms",
      modern_abbrev: "Ps",
      modern_chapters: [3],
      dual_label: "Psalm 3",
      has_verse_differences: true,
    },
    prev_chunk_id: null,
    next_chunk_id: "Ps.22",
    links_path: "links/douay-rheims/Ps.3.json",
    outgoing_count: 0,
    backlink_count: 0,
    node_count: 2,
    nodes: [
      {
        id: "douay-rheims:Ps.3.1",
        verse: "1",
        verse_number: 1,
        label: "Psalm 3:1",
        dual_label: "Psalm 3:1 (Modern Ps 3 Title)",
        modern_ref: {
          chapter: 3,
          verse: 0,
          label: "Ps 3 Title",
          is_superscription: true,
          note: "Psalm superscription",
        },
        text: "The psalm of David when he fled from the face of his son Absalom.",
        poetry: true,
        stanza_start: true,
        outgoing_count: 0,
        backlink_count: 0,
      },
      {
        id: "douay-rheims:Ps.3.2",
        verse: "2",
        verse_number: 2,
        label: "Psalm 3:2",
        dual_label: "Psalm 3:2 (Modern Ps 3:1)",
        modern_ref: { chapter: 3, verse: 1, label: "Ps 3:1" },
        text: "Why, O Lord, are they multiplied that afflict me?",
        poetry: true,
        outgoing_count: 0,
        backlink_count: 0,
      },
    ],
  };

  const chunkPs22Base = base[
    "/data/chunks/douay-rheims/Ps.22.json"
  ] as ChapterChunkData;
  const chunkPs22: ChapterChunkData = {
    ...chunkPs22Base,
    prev_chunk_id: "Song.1",
    nodes: chunkPs22Base.nodes.map((node, idx) => ({
      ...node,
      poetry: true,
      stanza_start: idx === 0,
    })),
  };

  const chunkJob42: ChapterChunkData = {
    schema_version: "1.0.0",
    work: "douay-rheims",
    work_title: "Douay-Rheims Catholic Bible (1899)",
    text_status: "public_domain",
    chunk_id: "Job.42",
    node_id: "douay-rheims:Job.42",
    title: "Job 42",
    breadcrumb: "Douay-Rheims Catholic Bible (1899) > Job > Job 42",
    book: {
      order: 20,
      testament: "OT",
      testament_order: 20,
      code: "OT-20_Job",
      osis: "Job",
      usfm: "JOB",
      vulgate_title: "Job",
      modern_title: "Job",
      deuterocanonical: false,
      has_prologue: false,
    },
    chapter: "42",
    versification: {
      scheme: "vulgate",
      title_differs: false,
      chapter_differs: false,
      vulgate_title: "Job",
      modern_title: "Job",
      modern_abbrev: "Jb",
      modern_chapters: [42],
      dual_label: "Job 42",
      has_verse_differences: false,
    },
    prev_chunk_id: null,
    next_chunk_id: null,
    links_path: "links/douay-rheims/Job.42.json",
    outgoing_count: 0,
    backlink_count: 0,
    node_count: 4,
    nodes: [
      {
        id: "douay-rheims:Job.42.1",
        verse: "1",
        verse_number: 1,
        label: "Job 42:1",
        text: "Then Job answered the Lord, and said:",
        poetry: true,
        stanza_start: true,
        outgoing_count: 0,
        backlink_count: 0,
      },
      {
        id: "douay-rheims:Job.42.2",
        verse: "2",
        verse_number: 2,
        label: "Job 42:2",
        text: "I know that thou canst do all things.",
        poetry: true,
        outgoing_count: 0,
        backlink_count: 0,
      },
      {
        id: "douay-rheims:Job.42.7",
        verse: "7",
        verse_number: 7,
        label: "Job 42:7",
        text: "And after the Lord had spoken these words to Job, he said to Eliphaz.",
        paragraph_start: true,
        outgoing_count: 0,
        backlink_count: 0,
      },
      {
        id: "douay-rheims:Job.42.8",
        verse: "8",
        verse_number: 8,
        label: "Job 42:8",
        text: "Take unto you therefore seven oxen, and seven rams.",
        outgoing_count: 0,
        backlink_count: 0,
      },
    ],
  };

  return {
    ...base,
    "/data/routes/douay-rheims.json": updatedDrRouteIndex,
    "/data/routes/douay-rheims/John.json": updatedJohnShard,
    "/data/routes/douay-rheims/Ps.json": updatedPsShard,
    "/data/routes/douay-rheims/Song.json": songShard,
    "/data/routes/douay-rheims/Job.json": jobShard,
    "/data/chunks/douay-rheims/John.6.json": chunkJohn6,
    "/data/chunks/douay-rheims/Gen.1.json": chunkGen1,
    "/data/chunks/douay-rheims/Song.1.json": chunkSong1,
    "/data/chunks/douay-rheims/Ps.3.json": chunkPs3,
    "/data/chunks/douay-rheims/Ps.22.json": chunkPs22,
    "/data/chunks/douay-rheims/Job.42.json": chunkJob42,
  };
}

describe("Distraction-Free Read Mode E-Reader", () => {
  beforeEach(() => {
    window.history.replaceState(null, "", "/");
    window.localStorage.clear();
    window.localStorage.setItem(READER_MODE_STORAGE_KEY, "read");
    document.documentElement.dataset.theme = "";
    document.documentElement.dataset.readerMode = "";
    document.documentElement.dataset.readerFontSize = "";
  });

  afterEach(() => {
    vi.restoreAllMocks();
  });

  it("joins Douay-Rheims prose verses into flowing paragraphs without study clutter, highlights jumped verse, and suppresses Versification Note on Gen.1", async () => {
    const scrollIntoViewMock = vi.fn();
    Element.prototype.scrollIntoView = scrollIntoViewMock;

    window.location.hash = "#douay-rheims:John.6.54";
    const client = createDataClient({
      baseUrl: "/data/",
      fetchFn: createMockFetch(createReadEreaderFixtureMap()),
    });

    const { container } = render(<App client={client} />);

    // Focused verse 54 loads inside a flowing paragraph with *italics* preserved
    const italicWord = await screen.findByText("Except");
    expect(italicWord.tagName).toBe("EM");

    // Zero study clutter in Read Mode
    expect(container.querySelector(".study-node")).toBeNull();
    expect(container.querySelector(".node-links-badge")).toBeNull();
    expect(container.querySelector(".study-node__citations")).toBeNull();
    expect(container.querySelector(".dr-chapter-banner")).toBeNull();
    expect(
      screen.queryByRole("button", { name: /Challoner Footnote \(1\)/i }),
    ).not.toBeInTheDocument();

    // Paragraph joining: vv. 1-2 in first <p>, vv. 52-53 in second <p>, v. 54 in third <p>
    const paragraphs = container.querySelectorAll(".read-dr-prose .read-prose__para");
    expect(paragraphs).toHaveLength(3);
    expect(paragraphs[0].textContent).toContain("After these things");
    expect(paragraphs[0].textContent).toContain("And a great multitude");
    expect(paragraphs[1].textContent).toContain("If any man eat");
    expect(paragraphs[1].textContent).toContain("The Jews therefore strove");

    // Verse numbers are hidden by default (showNumbers: false)
    expect(container.querySelectorAll("sup.read-verse-num")).toHaveLength(0);

    // Targeted verse 54 gets data-node-id, aria-current, gentle focus class, and scrollIntoView
    const verse54 = container.querySelector(
      '[data-node-id="douay-rheims:John.6.54"]',
    );
    expect(verse54).not.toBeNull();
    expect(verse54).toHaveAttribute("aria-current", "location");
    expect(verse54).toHaveClass("read-verse--focused");
    expect(scrollIntoViewMock).toHaveBeenCalled();

    // End-of-chapter notes: both Versification Note and Challoner endnote render at bottom
    expect(
      screen.getByRole("note", { name: "Versification Note" }),
    ).toHaveTextContent(/vv\. 52-54 correspond to Modern John 6:51-53/i);
    expect(screen.getByText("Challoner Footnotes")).toBeInTheDocument();
    expect(screen.getByText("v. 54")).toBeInTheDocument();
    expect(
      screen.getByText(/To receive the body and blood of Christ/i),
    ).toBeInTheDocument();

    // Navigate to Gen.1 (identical versification, fallback prose paragraph grouping without paragraph_start)
    window.location.hash = "#douay-rheims:Gen.1.1";
    window.dispatchEvent(new HashChangeEvent("hashchange"));
    expect(
      await screen.findByText(/In the beginning God created heaven/i),
    ).toBeInTheDocument();
    expect(
      container.querySelectorAll(".read-dr-prose .read-prose__para"),
    ).toHaveLength(1);
    expect(
      container.querySelector('[data-node-id="douay-rheims:Gen.1.1"]'),
    ).not.toHaveClass("read-verse--focused");
    expect(
      screen.queryByRole("note", { name: "Versification Note" }),
    ).not.toBeInTheDocument();
  });

  it("renders Psalter poetry stanzas, Psalm superscriptions, mixed Job 42 poetry+prose, and bottom navigation scroll-to-top", async () => {
    const user = userEvent.setup();
    const scrollIntoViewMock = vi.fn();
    Element.prototype.scrollIntoView = scrollIntoViewMock;

    window.location.hash = "#douay-rheims:Song.1.1";
    const client = createDataClient({
      baseUrl: "/data/",
      fetchFn: createMockFetch(createReadEreaderFixtureMap()),
    });

    const { container } = render(<App client={client} />);

    expect(
      await screen.findByText(/Let him kiss me with the kiss of his mouth/i),
    ).toBeInTheDocument();

    // Opening verse 1 is NOT highlighted so the book page stays visually clean
    expect(
      container.querySelector('[data-node-id="douay-rheims:Song.1.1"]'),
    ).not.toHaveClass("read-verse--focused");

    // Stanza grouping: v.1-2 in stanza 1, v.6 in stanza 2
    const stanzas = container.querySelectorAll(".read-poetry__stanza");
    expect(stanzas).toHaveLength(2);
    expect(stanzas[0].querySelectorAll(".read-poetry__line")).toHaveLength(2);
    expect(stanzas[1].querySelectorAll(".read-poetry__line")).toHaveLength(1);

    // Song 1 versification note summarizes Canticle of Canticles -> Song of Songs
    expect(
      screen.getByRole("note", { name: "Versification Note" }),
    ).toHaveTextContent(/Canticle of Canticles 1 corresponds to Song of Songs 1/i);

    // Bottom Next button steps to Psalm 22 and scrolls to top of the reading frame
    scrollIntoViewMock.mockClear();
    const nextButtons = screen.getAllByRole("button", { name: "Next" });
    await user.click(nextButtons[1]);
    await waitFor(() => {
      expect(window.location.hash).toBe("#douay-rheims:Ps.22.1");
    });
    expect(
      await screen.findByText(/A psalm for David\./i),
    ).toBeInTheDocument();
    expect(scrollIntoViewMock).toHaveBeenCalledWith({
      behavior: "smooth",
      block: "start",
    });

    // Bottom "Chapters" quick TOC access opens TocDrawer
    await user.click(screen.getByRole("button", { name: "Chapters" }));
    expect(
      await screen.findByRole("dialog", { name: "Table of Contents" }),
    ).toBeInTheDocument();
    await user.keyboard("{Escape}");

    // Psalm 3 renders italicized superscription
    window.location.hash = "#douay-rheims:Ps.3.1";
    window.dispatchEvent(new HashChangeEvent("hashchange"));
    expect(
      await screen.findByText(
        /The psalm of David when he fled from the face of his son Absalom/i,
      ),
    ).toBeInTheDocument();
    expect(
      container.querySelector(".read-poetry__superscription"),
    ).toBeInTheDocument();

    // Job 42 mixes poetry block (vv. 1-2) and prose paragraph block (vv. 7-8)
    window.location.hash = "#douay-rheims:Job.42.1";
    window.dispatchEvent(new HashChangeEvent("hashchange"));
    expect(
      await screen.findByText(/Then Job answered the Lord/i),
    ).toBeInTheDocument();
    expect(container.querySelectorAll(".read-poetry")).toHaveLength(1);
    expect(container.querySelectorAll(".read-dr-prose")).toHaveLength(1);
    expect(
      container.querySelectorAll(".read-poetry__line"),
    ).toHaveLength(2);
    expect(
      container.querySelectorAll(".read-dr-prose .read-prose__para"),
    ).toHaveLength(1);
  });

  it("toggles Aa appearance controls, persists settings, closes on Escape/outside click, and keeps Versification Note visible when footnotes are off", async () => {
    const user = userEvent.setup();
    window.location.hash = "#douay-rheims:Ps.22.1";

    const client = createDataClient({
      baseUrl: "/data/",
      fetchFn: createMockFetch(createReadEreaderFixtureMap()),
    });

    const { container } = render(<App client={client} />);
    await screen.findByText(/A psalm for David\./i);

    const paper = container.querySelector(".read-book__paper");
    expect(paper).toHaveAttribute("data-font-size", "md");
    expect(container.querySelectorAll("sup.read-verse-num")).toHaveLength(0);
    expect(screen.getByText("Challoner Footnotes")).toBeInTheDocument();
    expect(
      screen.getByRole("note", { name: "Versification Note" }),
    ).toBeInTheDocument();

    // Open Aa popover
    const aaBtn = screen.getByRole("button", { name: "Aa Display Options" });
    await user.click(aaBtn);
    const dialog = screen.getByRole("dialog", { name: "Display Options" });
    expect(dialog).toBeInTheDocument();

    // Change font size to XL
    await user.click(
      within(dialog).getByRole("button", { name: "Text size Extra Large" }),
    );
    expect(paper).toHaveAttribute("data-font-size", "xl");
    expect(document.documentElement.dataset.readerFontSize).toBe("xl");

    // Toggle verse & paragraph numbers ON
    const numbersToggle = within(dialog).getByRole("checkbox", {
      name: /Verse & paragraph numbers/i,
    });
    await user.click(numbersToggle);
    const supNumbers = container.querySelectorAll("sup.read-verse-num");
    expect(supNumbers.length).toBeGreaterThanOrEqual(2);
    expect(supNumbers[0].textContent).toBe("1");

    // Toggle end-of-chapter footnotes OFF (Versification Note MUST remain visible!)
    const footnotesToggle = within(dialog).getByRole("checkbox", {
      name: /End-of-chapter footnotes/i,
    });
    await user.click(footnotesToggle);
    expect(screen.queryByText("Challoner Footnotes")).not.toBeInTheDocument();
    expect(
      screen.getByRole("note", { name: "Versification Note" }),
    ).toHaveTextContent(/Psalm 22 corresponds to Psalm 23/i);

    // Toggle Missal Language segmented selector to Latin
    const missalGroup = within(dialog).getByRole("group", {
      name: "Missal Language",
    });
    const parallelBtn = within(missalGroup).getByRole("button", {
      name: "Missal language Parallel",
    });
    const englishBtn = within(missalGroup).getByRole("button", {
      name: "Missal language English",
    });
    const latinBtn = within(missalGroup).getByRole("button", {
      name: "Missal language Latin",
    });
    expect(parallelBtn).toHaveAttribute("aria-pressed", "true");
    expect(englishBtn).toHaveAttribute("aria-pressed", "false");
    expect(latinBtn).toHaveAttribute("aria-pressed", "false");

    await user.click(latinBtn);
    expect(latinBtn).toHaveAttribute("aria-pressed", "true");
    expect(parallelBtn).toHaveAttribute("aria-pressed", "false");
    expect(document.documentElement.dataset.missalLanguage).toBe("latin");

    // Check persistence in localStorage
    expect(
      JSON.parse(
        window.localStorage.getItem(READER_SETTINGS_STORAGE_KEY) ?? "{}",
      ),
    ).toEqual({
      fontSize: "xl",
      showNumbers: true,
      showFootnotes: false,
      missalLanguage: "latin",
    });

    // Escape closes popover
    await user.keyboard("{Escape}");
    expect(
      screen.queryByRole("dialog", { name: "Display Options" }),
    ).not.toBeInTheDocument();

    // Reopen and outside click closes popover
    await user.click(aaBtn);
    expect(
      screen.getByRole("dialog", { name: "Display Options" }),
    ).toBeInTheDocument();
    await user.click(screen.getByRole("heading", { name: "Psalm 22" }));
    expect(
      screen.queryByRole("dialog", { name: "Display Options" }),
    ).not.toBeInTheDocument();
  });

  it("renders Catechism of Trent, Baltimore Catechism, and CCC (REQ-ARCH-03) cleanly in Read Mode", async () => {
    const user = userEvent.setup();
    window.location.hash = "#catechism-of-trent:1.2.1";

    const client = createDataClient({
      baseUrl: "/data/",
      fetchFn: createMockFetch(createReadEreaderFixtureMap()),
    });

    const { container } = render(<App client={client} />);

    // Catechism of Trent Read Mode: epigraph, section heading, flowing paragraphs, bottom notes
    expect(
      await screen.findByText(
        '"I believe in God, the Father Almighty, Creator of heaven and earth."',
      ),
    ).toBeInTheDocument();
    expect(
      screen.getByRole("heading", { name: "Meaning of This Article" }),
    ).toBeInTheDocument();
    expect(container.querySelector(".study-node")).toBeNull();
    expect(container.querySelector(".node-links-badge")).toBeNull();
    expect(
      screen.getByText("McHugh & Callan Footnotes (1923)"),
    ).toBeInTheDocument();
    expect(screen.getByText("Para. 1")).toBeInTheDocument();
    expect(
      screen.getByText(/See St\. Thomas, Summa Theol\. i\. q\. 25\./i),
    ).toBeInTheDocument();

    // Toggle numbers ON in Trent -> paragraph superscripts appear
    await user.click(
      screen.getByRole("button", { name: "Aa Display Options" }),
    );
    await user.click(
      screen.getByRole("checkbox", { name: /Verse & paragraph numbers/i }),
    );
    expect(container.querySelector("sup.read-verse-num")?.textContent).toBe("1");
    await user.keyboard("{Escape}");

    // Baltimore Catechism Lesson 1: intro, section heading, Q&A without Council Q. pills, Kinkead endnotes
    window.location.hash = "#baltimore-catechism:L1.Q130";
    window.dispatchEvent(new HashChangeEvent("hashchange"));
    expect(
      await screen.findByText(/Who made the world\?/i),
    ).toBeInTheDocument();
    expect(screen.getByText("Lesson 1 Introduction")).toBeInTheDocument();
    expect(screen.queryByText(/Council Q\./i)).not.toBeInTheDocument();
    expect(container.querySelector(".node-links-badge")).toBeNull();
    expect(container.querySelector(".read-bc-qa__marker")?.textContent).toBe(
      "Q. 130",
    );
    expect(screen.getAllByText("Q. 130")).toHaveLength(2);
    expect(screen.getByText("1891 Kinkead Explanations")).toBeInTheDocument();

    // Toggle numbers OFF -> clean "Q." without number
    await user.click(
      screen.getByRole("button", { name: "Aa Display Options" }),
    );
    await user.click(
      screen.getByRole("checkbox", { name: /Verse & paragraph numbers/i }),
    );
    expect(container.querySelector(".read-bc-qa__marker")?.textContent).toBe(
      "Q.",
    );
    await user.keyboard("{Escape}");

    // Baltimore Preliminary Prayers
    window.location.hash = "#baltimore-catechism:P.1";
    window.dispatchEvent(new HashChangeEvent("hashchange"));
    expect(await screen.findByText("The Lord's Prayer")).toBeInTheDocument();
    expect(
      screen.getByText(/Our Father, who art in heaven/i),
    ).toBeInTheDocument();

    // CCC Read Mode: REQ-ARCH-03 zero copyrighted prose, Vatican.va links, Switch to Study Mode
    window.location.hash = "#catechism-ccc:1384";
    window.dispatchEvent(new HashChangeEvent("hashchange"));
    expect(
      await screen.findByText(/External Vatican\.va Edition \(REQ-ARCH-03\)/i),
    ).toBeInTheDocument();
    expect(container.querySelector(".study-node__citations")).toBeNull();
    expect(container.querySelector(".node-links-badge")).toBeNull();

    const vaticanLink = screen.getByRole("link", {
      name: "Read on Vatican.va",
    });
    expect(vaticanLink).toHaveAttribute(
      "href",
      "https://www.vatican.va/archive/ENG0015/__P42.HTM",
    );
    expect(vaticanLink).toHaveAttribute("target", "_blank");
    expect(vaticanLink).toHaveAttribute("rel", "noopener noreferrer");

    // One-tap Switch to Study Mode reveals cross-references
    await user.click(
      screen.getByRole("button", { name: "Switch to Study Mode" }),
    );
    expect(document.documentElement.dataset.readerMode).toBe("study");
    expect(
      await screen.findByText("Scripture Citations:"),
    ).toBeInTheDocument();
    expect(screen.getByText("CCC Cross-References:")).toBeInTheDocument();
  });

  it("indents all Douay-Rheims prose paragraphs including chapter lead and post-poetry paragraphs while keeping Trent prose and poetry lines unaffected", async () => {
    const extractRuleBody = (selector: string): string => {
      const normalized = globalCss.replace(/\r\n/g, "\n");
      const escaped = selector.replace(/[.*+?^${}()|[\]\\]/g, "\\$&");
      const match = new RegExp(`^${escaped}\\s*\\{([\\s\\S]*?)^\\}`, "m").exec(
        normalized,
      );
      expect(match, `Missing CSS rule for "${selector}"`).not.toBeNull();
      return match![1];
    };

    const drParaRule = extractRuleBody(".read-dr-prose .read-prose__para");
    expect(drParaRule).toMatch(/text-indent:\s*1\.25em\s*;/);
    expect(drParaRule).not.toMatch(/margin-top\s*:/);

    const drSiblingRule = extractRuleBody(
      ".read-dr-prose .read-prose__para + .read-prose__para",
    );
    expect(drSiblingRule).toMatch(/margin-top:\s*0\.55em\s*;/);
    expect(drSiblingRule).not.toMatch(/text-indent\s*:/);

    const trentSiblingRule = extractRuleBody(
      ".read-trent-prose .read-prose__para + .read-prose__para",
    );
    expect(trentSiblingRule).toMatch(/margin-top:\s*0\.9em\s*;/);
    expect(trentSiblingRule).not.toMatch(/text-indent\s*:/);
    expect(globalCss).not.toMatch(/\.read-trent-prose[^{]*\{[^}]*text-indent:/);

    const poetryLineRule = extractRuleBody(".read-poetry__line");
    expect(poetryLineRule).toMatch(/text-indent:\s*-1\.5rem\s*;/);

    const styleEl = document.createElement("style");
    styleEl.textContent = globalCss;
    document.head.appendChild(styleEl);

    try {
      const user = userEvent.setup();
      Element.prototype.scrollIntoView = vi.fn();
      window.location.hash = "#douay-rheims:John.6.1";

      const client = createDataClient({
        baseUrl: "/data/",
        fetchFn: createMockFetch(createReadEreaderFixtureMap()),
      });

      const { container } = render(<App client={client} />);
      await screen.findByText(/After these things Jesus went over/i);

      const drParagraphs = container.querySelectorAll(
        ".read-dr-prose .read-prose__para",
      );
      expect(drParagraphs).toHaveLength(3);
      const firstIndent = window.getComputedStyle(drParagraphs[0]).textIndent;
      expect(Number.parseFloat(firstIndent)).toBeGreaterThan(0);
      for (const para of drParagraphs) {
        expect(window.getComputedStyle(para).textIndent).toBe(firstIndent);
      }
      expect(
        Number.parseFloat(window.getComputedStyle(drParagraphs[0]).marginTop),
      ).toBe(0);
      expect(
        Number.parseFloat(window.getComputedStyle(drParagraphs[1]).marginTop),
      ).toBeGreaterThan(0);
      expect(
        Number.parseFloat(window.getComputedStyle(drParagraphs[2]).marginTop),
      ).toBeGreaterThan(0);

      // Toggle verse numbers ON and verify leading prose paragraph retains its indent.
      await user.click(
        screen.getByRole("button", { name: "Aa Display Options" }),
      );
      await user.click(
        screen.getByRole("checkbox", { name: /Verse & paragraph numbers/i }),
      );
      await user.keyboard("{Escape}");
      expect(drParagraphs[0].querySelector("sup.read-verse-num")).not.toBeNull();
      expect(window.getComputedStyle(drParagraphs[0]).textIndent).toBe(
        firstIndent,
      );

      // Mixed poetry/prose chapter (Job 42): post-poetry paragraph starting on focused Job 42:7 is indented while poetry lines keep hanging indent.
      window.location.hash = "#douay-rheims:Job.42.7";
      window.dispatchEvent(new HashChangeEvent("hashchange"));
      await screen.findByText(/And after the Lord had spoken these words/i);

      const jobProsePara = container.querySelector(
        ".read-dr-prose .read-prose__para",
      );
      expect(jobProsePara).not.toBeNull();
      expect(window.getComputedStyle(jobProsePara!).textIndent).toBe(
        firstIndent,
      );
      expect(
        Number.parseFloat(window.getComputedStyle(jobProsePara!).marginTop),
      ).toBe(0);
      const focusedJobVerse = container.querySelector(
        '[data-node-id="douay-rheims:Job.42.7"]',
      );
      expect(focusedJobVerse).toHaveClass("read-verse--focused");
      expect(
        focusedJobVerse?.querySelector("sup.read-verse-num")?.textContent,
      ).toBe("7");

      const poetryLines = container.querySelectorAll(".read-poetry__line");
      expect(poetryLines.length).toBeGreaterThan(0);
      for (const line of poetryLines) {
        expect(
          Number.parseFloat(window.getComputedStyle(line).textIndent),
        ).toBeLessThan(0);
      }

      // Non-Scripture Read Mode (Catechism of Trent) remains unindented with 0.9em paragraph spacing.
      window.location.hash = "#catechism-of-trent:1.2.1";
      window.dispatchEvent(new HashChangeEvent("hashchange"));
      await screen.findByText(/I believe with certainty in God/i);

      const trentParagraphs = container.querySelectorAll(
        ".read-trent-prose .read-prose__para",
      );
      expect(trentParagraphs.length).toBeGreaterThanOrEqual(2);
      for (const para of trentParagraphs) {
        expect(
          Number.parseFloat(window.getComputedStyle(para).textIndent || "0"),
        ).toBe(0);
      }
      expect(
        Number.parseFloat(window.getComputedStyle(trentParagraphs[0]).marginTop),
      ).toBe(0);
      expect(
        Number.parseFloat(window.getComputedStyle(trentParagraphs[1]).marginTop),
      ).toBeGreaterThan(0);
    } finally {
      styleEl.remove();
    }
  });
});
