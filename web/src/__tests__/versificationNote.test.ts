import { describe, expect, it } from "vitest";
import { synthesizeVersificationNote } from "../lib/versificationNote";
import type { ChapterChunkData } from "../types/corpus";

function makeChapterChunk(
  overrides: Partial<ChapterChunkData>,
): ChapterChunkData {
  return {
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
    node_count: 1,
    nodes: [
      {
        id: "douay-rheims:Gen.1.1",
        verse: "1",
        verse_number: 1,
        label: "Genesis 1:1",
        text: "In the beginning God created heaven, and earth.",
        paragraph_start: true,
        outgoing_count: 0,
        backlink_count: 0,
      },
    ],
    ...overrides,
  };
}

describe("synthesizeVersificationNote", () => {
  it("returns null when book title, chapter, and verse numbers match modern Bibles", () => {
    const gen1 = makeChapterChunk({});
    expect(synthesizeVersificationNote(gen1)).toBeNull();
  });

  it("summarizes Psalm chapter shift cleanly (Psalm 22 -> Psalm 23)", () => {
    const ps22 = makeChapterChunk({
      chunk_id: "Ps.22",
      node_id: "douay-rheims:Ps.22",
      title: "Psalm 22",
      dual_label: "Psalm 22 (Modern Ps 23)",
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
      chapter: "22",
      versification: {
        scheme: "vulgate",
        title_differs: false,
        chapter_differs: true,
        vulgate_title: "Psalms",
        modern_title: "Psalms",
        modern_abbrev: "Ps",
        modern_chapters: [23],
        dual_label: "Psalm 22 (Modern Ps 23)",
        has_verse_differences: true,
      },
      nodes: [1, 2, 3, 4, 5, 6].map((v) => ({
        id: `douay-rheims:Ps.22.${v}`,
        verse: String(v),
        verse_number: v,
        label: `Psalm 22:${v}`,
        dual_label: `Psalm 22:${v} (Modern Ps 23:${v})`,
        modern_ref: { chapter: 23, verse: v, label: `Ps 23:${v}` },
        text: `Verse ${v}`,
        poetry: true,
        outgoing_count: 0,
        backlink_count: 0,
      })),
    });

    const note = synthesizeVersificationNote(ps22);
    expect(note).toContain("Psalm 22");
    expect(note).toContain("Psalm 23");
    expect(note).toContain("vv. 1-6 correspond to Modern Psalm 23:1-6");
  });

  it("handles Psalm superscriptions and split Psalms (Ps 3 and Ps 9)", () => {
    const ps9 = makeChapterChunk({
      chunk_id: "Ps.9",
      node_id: "douay-rheims:Ps.9",
      title: "Psalm 9",
      dual_label: "Psalm 9 (Modern Ps 9/10)",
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
      chapter: "9",
      versification: {
        scheme: "vulgate",
        title_differs: false,
        chapter_differs: true,
        vulgate_title: "Psalms",
        modern_title: "Psalms",
        modern_abbrev: "Ps",
        modern_chapters: [9, 10],
        dual_label: "Psalm 9 (Modern Ps 9/10)",
        has_verse_differences: true,
      },
      nodes: [
        {
          id: "douay-rheims:Ps.9.1",
          verse: "1",
          verse_number: 1,
          label: "Psalm 9:1",
          modern_ref: {
            chapter: 9,
            verse: 0,
            label: "Ps 9 Title",
            is_superscription: true,
          },
          text: "Unto the end, for the hidden things of the Son.",
          poetry: true,
          stanza_start: true,
          outgoing_count: 0,
          backlink_count: 0,
        },
        {
          id: "douay-rheims:Ps.9.2",
          verse: "2",
          verse_number: 2,
          label: "Psalm 9:2",
          modern_ref: { chapter: 9, verse: 1, label: "Ps 9:1" },
          text: "I will give praise to thee.",
          poetry: true,
          outgoing_count: 0,
          backlink_count: 0,
        },
        {
          id: "douay-rheims:Ps.9.22",
          verse: "22",
          verse_number: 22,
          label: "Psalm 9:22",
          modern_ref: { chapter: 10, verse: 1, label: "Ps 10:1" },
          text: "Why, O Lord, hast thou retired afar off?",
          poetry: true,
          outgoing_count: 0,
          backlink_count: 0,
        },
      ],
    });

    const note = synthesizeVersificationNote(ps9);
    expect(note).toContain("Psalm 9 and 10");
    expect(note).toContain("v. 1 is the Psalm 9 superscription");
    expect(note).toContain("Modern Psalm 9:1");
    expect(note).toContain("Modern Psalm 10:1");
  });

  it("summarizes Canticle of Canticles superscription span and offset", () => {
    const song1 = makeChapterChunk({
      chunk_id: "Song.1",
      node_id: "douay-rheims:Song.1",
      title: "Canticle of Canticles 1",
      dual_label: "Canticle of Canticles 1 (Modern Song of Songs 1)",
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
      nodes: [
        {
          id: "douay-rheims:Song.1.1",
          verse: "1",
          verse_number: 1,
          label: "Canticle of Canticles 1:1",
          modern_ref: {
            chapter: 1,
            verse: 1,
            verse_end: 2,
            label: "Sg 1:1-2",
            note: "Modern Song 1:1 is the superscription",
          },
          text: "Let him kiss me...",
          poetry: true,
          stanza_start: true,
          outgoing_count: 0,
          backlink_count: 0,
        },
        {
          id: "douay-rheims:Song.1.2",
          verse: "2",
          verse_number: 2,
          label: "Canticle of Canticles 1:2",
          modern_ref: { chapter: 1, verse: 3, label: "Sg 1:3" },
          text: "Smelling sweet...",
          poetry: true,
          outgoing_count: 0,
          backlink_count: 0,
        },
        {
          id: "douay-rheims:Song.1.3",
          verse: "3",
          verse_number: 3,
          label: "Canticle of Canticles 1:3",
          modern_ref: { chapter: 1, verse: 4, label: "Sg 1:4" },
          text: "Draw me...",
          poetry: true,
          outgoing_count: 0,
          backlink_count: 0,
        },
      ],
    });

    const note = synthesizeVersificationNote(song1);
    expect(note).toContain("Canticle of Canticles 1 corresponds to Song of Songs 1");
    expect(note).toContain("Modern Song of Songs 1:1-2");
    expect(note).toContain("vv. 2-3 correspond to Modern Song of Songs 1:3-4");
  });

  it("summarizes title-only book differences (1 Kings 16 -> 1 Samuel 16) and Prologues", () => {
    const sam16 = makeChapterChunk({
      chunk_id: "1Sam.16",
      node_id: "douay-rheims:1Sam.16",
      title: "1 Kings 16",
      book: {
        order: 9,
        testament: "OT",
        testament_order: 9,
        code: "OT-09_1-Samuel",
        osis: "1Sam",
        usfm: "1SA",
        vulgate_title: "1 Kings",
        modern_title: "1 Samuel",
        deuterocanonical: false,
        has_prologue: false,
      },
      chapter: "16",
      versification: {
        scheme: "vulgate",
        title_differs: true,
        chapter_differs: false,
        vulgate_title: "1 Kings",
        modern_title: "1 Samuel",
        modern_abbrev: "1 Sm",
        modern_chapters: [16],
        dual_label: "1 Kings 16 (Modern 1 Samuel 16)",
        has_verse_differences: true,
      },
      nodes: [1, 2, 3].map((v) => ({
        id: `douay-rheims:1Sam.16.${v}`,
        verse: String(v),
        verse_number: v,
        label: `1 Kings 16:${v}`,
        modern_ref: { chapter: 16, verse: v, label: `1 Sm 16:${v}` },
        text: `Verse ${v}`,
        outgoing_count: 0,
        backlink_count: 0,
      })),
    });

    expect(synthesizeVersificationNote(sam16)).toContain(
      "1 Kings 16 corresponds to 1 Samuel 16 (chapter and verse numbers match, vv. 1-3)",
    );

    const sirPrologue = makeChapterChunk({
      chunk_id: "Sir.P",
      node_id: "douay-rheims:Sir.P",
      title: "Ecclesiasticus Prologue",
      chapter: "P",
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
    });
    expect(synthesizeVersificationNote(sirPrologue)).toContain(
      "Ecclesiasticus Prologue corresponds to the Sirach Prologue",
    );
  });

  it("summarizes partial-chapter verse shifts (John 6:51-52 split -> 6:52-72 to Modern 6:51-71)", () => {
    const john6 = makeChapterChunk({
      chunk_id: "John.6",
      node_id: "douay-rheims:John.6",
      title: "John 6",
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
      nodes: [
        {
          id: "douay-rheims:John.6.50",
          verse: "50",
          verse_number: 50,
          label: "John 6:50",
          text: "This is the bread...",
          outgoing_count: 0,
          backlink_count: 0,
        },
        {
          id: "douay-rheims:John.6.51",
          verse: "51",
          verse_number: 51,
          label: "John 6:51",
          text: "I am the living bread...",
          outgoing_count: 0,
          backlink_count: 0,
        },
        {
          id: "douay-rheims:John.6.52",
          verse: "52",
          verse_number: 52,
          label: "John 6:52",
          modern_ref: { chapter: 6, verse: 51, label: "Jn 6:51" },
          text: "If any man eat of this bread...",
          outgoing_count: 0,
          backlink_count: 0,
        },
        {
          id: "douay-rheims:John.6.53",
          verse: "53",
          verse_number: 53,
          label: "John 6:53",
          modern_ref: { chapter: 6, verse: 52, label: "Jn 6:52" },
          text: "The Jews therefore strove...",
          outgoing_count: 0,
          backlink_count: 0,
        },
        {
          id: "douay-rheims:John.6.54",
          verse: "54",
          verse_number: 54,
          label: "John 6:54",
          modern_ref: { chapter: 6, verse: 53, label: "Jn 6:53" },
          text: "Then Jesus said to them...",
          paragraph_start: true,
          outgoing_count: 0,
          backlink_count: 0,
        },
      ],
    });

    const note = synthesizeVersificationNote(john6);
    expect(note).toContain("vv. 50-51 match modern numbering");
    expect(note).toContain("vv. 52-54 correspond to Modern John 6:51-53");
    expect(note).toContain("v. 51 and v. 52 both correspond to Modern John 6:51");
  });
});
