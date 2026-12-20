import { formatMissalFeastDate } from "../components/renderers/RomanMissalRenderer";
import type { StaticDataClient } from "../data/client";
import type {
  NodeWorkTocData,
  TocSectionEntry,
  VersificationBookEntry,
  VersificationBundleData,
  VersificationScheme,
  VersificationSegment,
} from "../types/corpus";
import type {
  CatechismJumpContext,
  JumpCandidate,
  JumpSchemeMode,
  MissalJumpContext,
} from "../types/search";
import { splitCanonicalNodeId } from "./hashRouter";
import {
  buildFeastDateSearchTokens,
  normalizeMissalSearchText,
} from "./missalToc";
import { getWorkDisplayMeta } from "./workMeta";

const ROMAN_PREFIX_MAP: Record<string, string> = {
  i: "1",
  ii: "2",
  iii: "3",
  iv: "4",
  "1st": "1",
  "2nd": "2",
  "3rd": "3",
  "4th": "4",
  first: "1",
  second: "2",
  third: "3",
  fourth: "4",
};

const ROMAN_STRICT_RE =
  /^(?:C{0,3}(?:XC|XL|L?X{0,3})(?:IX|IV|V?I{0,3}))$/i;
const ROMAN_VALUES: Record<string, number> = {
  I: 1,
  V: 5,
  X: 10,
  L: 50,
  C: 100,
};

const ESTHER_ADDITIONS = new Set(["A", "B", "C", "D", "E", "F"]);
const MAX_CCC_PARAGRAPH = 2865;
const MAX_BALTIMORE_QUESTION = 1400;
const MAX_BALTIMORE_PRAYER = 11;

const CCC_QUERY_RE =
  /^(?:catechism(?:\s+of\s+the\s+catholic\s+church)?|ccc)\s*(?:§|#|\.|No\.?|para\.?)?\s*(\d{1,4})$/i;
const TRENT_QUERY_RE =
  /^(?:catechism\s+of\s+(?:the\s+council\s+of\s+)?trent|roman\s+catechism|trent|ct)\s+(\d+)[.:](\d+)(?:[.:](\d+))?$/i;
const BALTIMORE_LESSON_Q_RE =
  /^(?:(?:baltimore(?:\s+catechism)?|bc)\s+)?L(\d+)(?:\s*[.:]\s*|\s+)Q\.?\s*(\d+)$/i;
const BALTIMORE_LESSON_INTRO_RE =
  /^(?:(?:baltimore(?:\s+catechism)?|bc)\s+)?L(\d+)\s*[.:]\s*intro(?:duction)?$/i;
const BALTIMORE_QUESTION_RE =
  /^(?:(?:baltimore(?:\s+catechism)?|bc)\s+(?:Q\.?|Question|No\.?)?\s*|(?:Q\.?|Question)\s+)(\d{1,4})$/i;
const BALTIMORE_PRAYER_RE =
  /^(?:(?:baltimore(?:\s+catechism)?|bc)\s+)?(?:P\.?\s*|Prayer\s+)(\d{1,2})$/i;
const BARE_INT_RE = /^(\d{1,4})$/;

const CHAP_KW_RE = /^(?:chapter|chap\.?|ch\.?|cap\.?|c\.)(?=\s|$)/i;
const VERSE_KW_RE = /^(?:vers\.?|ver\.?|vv\.?|v\.)(?=\s|\d)/i;
const PROL_PREFIX_RE = /^(?:prologue|prol\.?|p)(?=\s*[:.,]|\s+\d|\s*$)/i;

interface VersificationIndex {
  booksByOsis: Map<string, VersificationBookEntry>;
  booksByOsisLower: Map<string, VersificationBookEntry>;
  booksByUsfmUpper: Map<string, VersificationBookEntry>;
  segmentsByOsis: Map<string, VersificationSegment[]>;
  vulgateOwnedByOsis: Map<string, Set<string>>;
  boundaryBooks: Set<string>;
}

const versificationIndexCache = new WeakMap<
  VersificationBundleData,
  VersificationIndex
>();

function getVersificationIndex(
  versification: VersificationBundleData,
): VersificationIndex {
  const cached = versificationIndexCache.get(versification);
  if (cached) {
    return cached;
  }

  const booksByOsis = new Map<string, VersificationBookEntry>();
  const booksByOsisLower = new Map<string, VersificationBookEntry>();
  const booksByUsfmUpper = new Map<string, VersificationBookEntry>();

  for (const book of versification.books) {
    booksByOsis.set(book.osis, book);
    booksByOsisLower.set(book.osis.toLowerCase(), book);
    booksByUsfmUpper.set(book.usfm.toUpperCase(), book);
  }

  const segmentsByOsis = new Map<string, VersificationSegment[]>();
  const vulgateOwnedByOsis = new Map<string, Set<string>>();

  const registerSegments = (
    osis: string,
    segments: readonly VersificationSegment[],
  ) => {
    const existing = segmentsByOsis.get(osis) ?? [];
    const merged = existing.concat(segments);
    segmentsByOsis.set(osis, merged);

    let owned = vulgateOwnedByOsis.get(osis);
    if (!owned) {
      owned = new Set<string>();
      vulgateOwnedByOsis.set(osis, owned);
    }
    for (const seg of segments) {
      for (let v = seg.v_start; v <= seg.v_end; v += 1) {
        owned.add(`${seg.v_chapter}:${v}`);
      }
    }
  };

  const psalmSegments: VersificationSegment[] = [];
  for (const entry of versification.psalms?.entries ?? []) {
    for (const seg of entry.segments) {
      psalmSegments.push(seg);
    }
  }
  if (psalmSegments.length > 0) {
    registerSegments("Ps", psalmSegments);
  }

  for (const rule of versification.book_rules ?? []) {
    registerSegments(rule.osis, rule.segments);
  }

  const index: VersificationIndex = {
    booksByOsis,
    booksByOsisLower,
    booksByUsfmUpper,
    segmentsByOsis,
    vulgateOwnedByOsis,
    boundaryBooks: new Set(versification.english_modern_boundary_books ?? []),
  };
  versificationIndexCache.set(versification, index);
  return index;
}

export function normalizeBookKey(raw: string): string {
  let text = raw.trim().replace(/\./g, " ").replace(/\s+/g, " ").trim().toLowerCase();
  if (text.startsWith("the ")) {
    text = text.slice(4).trim();
  }
  const spaceIdx = text.indexOf(" ");
  if (spaceIdx > 0) {
    const prefix = text.slice(0, spaceIdx);
    const rest = text.slice(spaceIdx + 1);
    const mapped = ROMAN_PREFIX_MAP[prefix];
    if (mapped) {
      text = `${mapped} ${rest}`;
    }
  }
  const compactMatch = /^([1-4])([a-z]+)$/.exec(text);
  if (compactMatch) {
    text = `${compactMatch[1]} ${compactMatch[2]}`;
  }
  return text;
}

export function parseRomanNumeral(token: string): number | null {
  const clean = token.trim().replace(/\.$/, "");
  if (!clean || !ROMAN_STRICT_RE.test(clean)) {
    return null;
  }
  const upper = clean.toUpperCase();
  let total = 0;
  let prev = 0;
  for (let i = upper.length - 1; i >= 0; i -= 1) {
    const ch = upper[i];
    const val = ROMAN_VALUES[ch];
    if (val === undefined) {
      return null;
    }
    if (val < prev) {
      total -= val;
    } else {
      total += val;
      prev = val;
    }
  }
  return total >= 1 && total <= 399 ? total : null;
}

function formatChapterDisplay(chapter: number | string): string {
  return chapter === "P" ? "Prologue" : String(chapter);
}

function getVulgateTitleForBook(book: VersificationBookEntry): string {
  return book.osis === "Ps" ? "Psalm" : book.vulgate_title;
}

function getModernShortForBook(book: VersificationBookEntry): string {
  return book.osis === "Ps" ? "Ps" : book.modern_abbrev;
}

function isValidVulgateCoordinate(
  book: VersificationBookEntry,
  chapter: number | string,
  verse: number,
): boolean {
  if (verse < 1) {
    return false;
  }
  if (chapter === "P") {
    return book.has_prologue;
  }
  if (typeof chapter !== "number") {
    return false;
  }
  const maxV = book.vulgate_chapter_verses[String(chapter)];
  if (typeof maxV !== "number") {
    return false;
  }
  return verse >= 1 && verse <= maxV;
}

export interface ConvertedVerseResult {
  vulgateChapter: number | string;
  vulgateVerse: number;
  vulgateVerseEnd?: number;
  modernChapter: number | string;
  modernVerse: number;
  modernVerseEnd?: number;
  isSuperscription: boolean;
  exact: boolean;
  note?: string;
}

function mapVulgateToModern(
  book: VersificationBookEntry,
  vChapter: number | string,
  vVerse: number,
  index: VersificationIndex,
): ConvertedVerseResult | null {
  if (!isValidVulgateCoordinate(book, vChapter, vVerse)) {
    return null;
  }
  const segments = index.segmentsByOsis.get(book.osis) ?? [];
  for (const seg of segments) {
    if (
      seg.v_chapter === vChapter &&
      vVerse >= seg.v_start &&
      vVerse <= seg.v_end
    ) {
      if (seg.m_start === 0 && seg.m_end === 0) {
        return {
          vulgateChapter: vChapter,
          vulgateVerse: vVerse,
          modernChapter: seg.m_chapter,
          modernVerse: 0,
          isSuperscription: true,
          exact: false,
          note: seg.note ?? "Psalm superscription",
        };
      }
      const vSpan = seg.v_end - seg.v_start;
      const mSpan = seg.m_end - seg.m_start;
      if (vSpan === mSpan) {
        return {
          vulgateChapter: vChapter,
          vulgateVerse: vVerse,
          modernChapter: seg.m_chapter,
          modernVerse: seg.m_start + (vVerse - seg.v_start),
          isSuperscription: false,
          exact: true,
          note: seg.note,
        };
      }
      if (mSpan === 0) {
        return {
          vulgateChapter: vChapter,
          vulgateVerse: vVerse,
          modernChapter: seg.m_chapter,
          modernVerse: seg.m_start,
          isSuperscription: false,
          exact: false,
          note: seg.note,
        };
      }
      return {
        vulgateChapter: vChapter,
        vulgateVerse: vVerse,
        modernChapter: seg.m_chapter,
        modernVerse: seg.m_start,
        modernVerseEnd: seg.m_end,
        isSuperscription: false,
        exact: false,
        note: seg.note,
      };
    }
  }

  return {
    vulgateChapter: vChapter,
    vulgateVerse: vVerse,
    modernChapter: vChapter,
    modernVerse: vVerse,
    isSuperscription: false,
    exact: true,
  };
}

function mapModernToVulgate(
  book: VersificationBookEntry,
  mChapter: number | string,
  mVerse: number,
  index: VersificationIndex,
): ConvertedVerseResult | null {
  if (mVerse < 1) {
    return null;
  }
  const segments = index.segmentsByOsis.get(book.osis) ?? [];
  for (const seg of segments) {
    if (
      seg.m_chapter === mChapter &&
      seg.m_start > 0 &&
      mVerse >= seg.m_start &&
      mVerse <= seg.m_end
    ) {
      const vSpan = seg.v_end - seg.v_start;
      const mSpan = seg.m_end - seg.m_start;
      if (vSpan === mSpan) {
        return {
          vulgateChapter: seg.v_chapter,
          vulgateVerse: seg.v_start + (mVerse - seg.m_start),
          modernChapter: mChapter,
          modernVerse: mVerse,
          isSuperscription: false,
          exact: true,
          note: seg.note,
        };
      }
      if (vSpan === 0) {
        return {
          vulgateChapter: seg.v_chapter,
          vulgateVerse: seg.v_start,
          modernChapter: mChapter,
          modernVerse: mVerse,
          isSuperscription: false,
          exact: false,
          note: seg.note,
        };
      }
      return {
        vulgateChapter: seg.v_chapter,
        vulgateVerse: seg.v_start,
        vulgateVerseEnd: seg.v_end,
        modernChapter: mChapter,
        modernVerse: mVerse,
        isSuperscription: false,
        exact: false,
        note: seg.note,
      };
    }
  }

  if (book.osis === "Ps") {
    return null;
  }

  const boundaryFallback = (): ConvertedVerseResult | null => {
    if (!index.boundaryBooks.has(book.osis)) {
      return null;
    }
    if (
      book.osis === "Esth" &&
      !(typeof mChapter === "number" && mChapter >= 10 && mChapter <= 16)
    ) {
      return null;
    }
    if (!isValidVulgateCoordinate(book, mChapter, mVerse)) {
      return null;
    }
    const viaVulgate = mapVulgateToModern(book, mChapter, mVerse, index);
    return {
      vulgateChapter: mChapter,
      vulgateVerse: mVerse,
      modernChapter: viaVulgate?.modernChapter ?? mChapter,
      modernVerse: viaVulgate?.modernVerse ?? mVerse,
      isSuperscription: false,
      exact: false,
      note: "English modern chapter boundary resolved via Vulgate coordinates",
    };
  };

  if (mChapter === "P") {
    if (!book.has_prologue) {
      return null;
    }
    return {
      vulgateChapter: "P",
      vulgateVerse: mVerse,
      modernChapter: "P",
      modernVerse: mVerse,
      isSuperscription: false,
      exact: true,
    };
  }

  if (typeof mChapter !== "number") {
    return null;
  }

  if (mChapter > book.modern_chapters) {
    return boundaryFallback();
  }

  const vulgateOwned = index.vulgateOwnedByOsis.get(book.osis);
  if (vulgateOwned && vulgateOwned.has(`${mChapter}:${mVerse}`)) {
    return boundaryFallback();
  }

  if (!isValidVulgateCoordinate(book, mChapter, mVerse)) {
    return null;
  }

  return {
    vulgateChapter: mChapter,
    vulgateVerse: mVerse,
    modernChapter: mChapter,
    modernVerse: mVerse,
    isSuperscription: false,
    exact: true,
  };
}

interface BookMatchInfo {
  book: VersificationBookEntry;
  inVulgateMap: boolean;
  inModernMap: boolean;
  inAliasMap: boolean;
  matchesModernAbbrev: boolean;
  matchesVulgateAbbrev: boolean;
}

function lookupBookForScheme(
  rawBook: string,
  versification: VersificationBundleData,
  index: VersificationIndex,
  scheme: VersificationScheme,
): BookMatchInfo | null {
  const trimmed = rawBook.trim();
  if (!trimmed) {
    return null;
  }

  const key = normalizeBookKey(trimmed);
  const vOsis = versification.lookup.vulgate[key];
  const mOsis = versification.lookup.modern[key];
  const aOsis = versification.lookup.alias[key];

  let directBook = index.booksByOsis.get(trimmed);
  if (!directBook && trimmed.length === 3) {
    directBook = index.booksByUsfmUpper.get(trimmed.toUpperCase());
  }
  if (!directBook) {
    directBook = index.booksByOsisLower.get(key);
  }

  const chosenOsis =
    scheme === "vulgate"
      ? vOsis ?? aOsis ?? mOsis ?? directBook?.osis
      : mOsis ?? aOsis ?? vOsis ?? directBook?.osis;

  if (!chosenOsis) {
    return null;
  }

  const book = index.booksByOsis.get(chosenOsis);
  if (!book) {
    return null;
  }

  const normModernAbbrev = normalizeBookKey(book.modern_abbrev);
  const normVulgateAbbrev = normalizeBookKey(book.vulgate_abbrev);
  const normModernTitle = normalizeBookKey(book.modern_title);
  const normVulgateTitle = normalizeBookKey(book.vulgate_title);

  return {
    book,
    inVulgateMap: Boolean(vOsis),
    inModernMap: Boolean(mOsis),
    inAliasMap: Boolean(aOsis),
    matchesModernAbbrev:
      key === normModernAbbrev ||
      (key === normModernTitle && normModernTitle !== normVulgateTitle),
    matchesVulgateAbbrev:
      key === normVulgateAbbrev ||
      (key === normVulgateTitle && normVulgateTitle !== normModernTitle),
  };
}

interface ParsedCoordinateTail {
  kind: "book" | "chapter" | "verse";
  chapter?: number | string;
  verse?: number;
  isRomanChapter: boolean;
  hasKeyword: boolean;
}

function parseChapterValue(
  raw: string,
  book: VersificationBookEntry,
  allowPrologue: boolean,
): { chapter: number | string; consumed: number; isRoman: boolean } | null {
  if (allowPrologue && book.has_prologue) {
    const mProl = PROL_PREFIX_RE.exec(raw);
    if (mProl) {
      return { chapter: "P", consumed: mProl[0].length, isRoman: false };
    }
  }

  if (book.osis === "Esth") {
    const mEsth = /^([A-Fa-f])(?=\s*[:.,]|\s+\d|\s*$)/.exec(raw);
    if (mEsth) {
      return {
        chapter: mEsth[1].toUpperCase(),
        consumed: 1,
        isRoman: false,
      };
    }
  }

  const mNum = /^(\d+)(?![A-Za-z0-9])/.exec(raw);
  if (mNum) {
    const val = Number.parseInt(mNum[1], 10);
    if (val >= 1) {
      return { chapter: val, consumed: mNum[1].length, isRoman: false };
    }
    return null;
  }

  const mRom = /^([IVXLCDM]+)(\.?)(?![A-Za-z0-9])/i.exec(raw);
  if (mRom) {
    const val = parseRomanNumeral(mRom[1]);
    if (val !== null) {
      return {
        chapter: val,
        consumed: mRom[0].length,
        isRoman: true,
      };
    }
  }

  return null;
}

function parseCoordinateTail(
  rawTail: string,
  book: VersificationBookEntry,
): ParsedCoordinateTail | null {
  let rest = rawTail.trim();
  if (!rest) {
    return {
      kind: "book",
      isRomanChapter: false,
      hasKeyword: false,
    };
  }

  if (rest.startsWith(",")) {
    rest = rest.slice(1).trim();
  }

  let hasKeyword = false;
  const mChapKw = CHAP_KW_RE.exec(rest);
  if (mChapKw) {
    const kwClean = mChapKw[0].replace(/\.$/, "").toLowerCase();
    const afterKw = rest.slice(mChapKw[0].length).trim();
    if (kwClean !== "c") {
      hasKeyword = true;
      rest = afterKw;
    } else {
      const nextCh = parseChapterValue(afterKw, book, true);
      if (nextCh) {
        const afterNext = afterKw.slice(nextCh.consumed).trim();
        const hasMoreSep =
          afterNext.startsWith(":") ||
          afterNext.startsWith(".") ||
          afterNext.startsWith(",") ||
          VERSE_KW_RE.test(afterNext);
        if (100 > book.vulgate_chapters || hasMoreSep) {
          hasKeyword = true;
          rest = afterKw;
        }
      }
    }
  }

  if (rest.startsWith(",")) {
    rest = rest.slice(1).trim();
  }

  if (book.vulgate_chapters === 1 && !hasKeyword) {
    const mVerseKw = VERSE_KW_RE.exec(rest);
    if (mVerseKw) {
      const afterVKw = rest.slice(mVerseKw[0].length).trim();
      const mV =
        /^(\d+)[a-f]?(?:\s*[-\u2013\u2014]\s*\d+[a-f]?|\s*(?:ff?\.?|sqq?\.?))?$/i.exec(
          afterVKw,
        );
      if (mV) {
        return {
          kind: "verse",
          chapter: 1,
          verse: Number.parseInt(mV[1], 10),
          isRomanChapter: false,
          hasKeyword: true,
        };
      }
    }
  }

  const chParsed = parseChapterValue(rest, book, true);
  if (!chParsed) {
    return null;
  }

  let afterCh = rest.slice(chParsed.consumed);
  const hadSpace = /^\s+/.test(afterCh);
  afterCh = afterCh.trim();

  if (!afterCh) {
    if (
      book.vulgate_chapters === 1 &&
      !hasKeyword &&
      typeof chParsed.chapter === "number" &&
      !chParsed.isRoman
    ) {
      return {
        kind: "verse",
        chapter: 1,
        verse: chParsed.chapter,
        isRomanChapter: false,
        hasKeyword: false,
      };
    }
    return {
      kind: "chapter",
      chapter: chParsed.chapter,
      isRomanChapter: chParsed.isRoman,
      hasKeyword,
    };
  }

  const chRangeMatch = /^(?:[-\u2013\u2014]|\bto\b)\s*(\d+|[IVXLCDM]+\.?)$/i.exec(
    afterCh,
  );
  if (chRangeMatch) {
    return {
      kind: "chapter",
      chapter: chParsed.chapter,
      isRomanChapter: chParsed.isRoman,
      hasKeyword,
    };
  }

  let verseSlice: string | null = null;
  if (
    afterCh.startsWith(":") ||
    afterCh.startsWith(".") ||
    afterCh.startsWith(",")
  ) {
    let cand = afterCh.slice(1).trim();
    const mVKw = VERSE_KW_RE.exec(cand);
    if (mVKw) {
      hasKeyword = true;
      cand = cand.slice(mVKw[0].length).trim();
    }
    verseSlice = cand;
  } else {
    const mVKw = VERSE_KW_RE.exec(afterCh);
    if (mVKw) {
      hasKeyword = true;
      verseSlice = afterCh.slice(mVKw[0].length).trim();
    } else if (hadSpace && (chParsed.isRoman || chParsed.chapter === "P")) {
      verseSlice = afterCh;
    }
  }

  if (verseSlice === null) {
    return null;
  }

  const mVerse =
    /^(\d+)(?:[a-f])?(?:\s*(?:[-\u2013\u2014]|\bto\b)\s*(?:(?:\d+|[IVXLCDM]+\.?)\s*[:.]\s*)?\d+[a-f]?)?(?:\s*(?:ff?\.?|sqq?\.?))?$/i.exec(
      verseSlice,
    );
  if (!mVerse) {
    return null;
  }

  return {
    kind: "verse",
    chapter: chParsed.chapter,
    verse: Number.parseInt(mVerse[1], 10),
    isRomanChapter: chParsed.isRoman,
    hasKeyword,
  };
}

function getSplitCandidates(cleanedQuery: string): Array<{
  bookToken: string;
  tail: string;
}> {
  const candidates: Array<{ bookToken: string; tail: string }> = [
    { bookToken: cleanedQuery, tail: "" },
  ];

  for (let i = cleanedQuery.length - 1; i >= 1; i -= 1) {
    const ch = cleanedQuery[i];
    if (ch === " " || ch === ",") {
      const bookToken = cleanedQuery.slice(0, i).trim();
      const tail = cleanedQuery.slice(i + 1).trim();
      if (bookToken && tail) {
        candidates.push({ bookToken, tail });
      }
    } else if (ch === "." && i + 1 < cleanedQuery.length) {
      const next = cleanedQuery[i + 1];
      if (next !== " ") {
        const bookToken = cleanedQuery.slice(0, i + 1).trim();
        const tail = cleanedQuery.slice(i + 1).trim();
        if (bookToken && tail) {
          candidates.push({ bookToken, tail });
        }
      }
    }
  }

  const compactMatch = /^([1-4]?\s*[A-Za-z.]+?)(\d.*)$/.exec(cleanedQuery);
  if (compactMatch) {
    candidates.push({
      bookToken: compactMatch[1].trim(),
      tail: compactMatch[2].trim(),
    });
  }

  return candidates;
}

function buildVerseCandidateFromScheme(
  matchInfo: BookMatchInfo,
  tail: ParsedCoordinateTail,
  scheme: VersificationScheme,
  versification: VersificationBundleData,
  index: VersificationIndex,
): JumpCandidate | null {
  if (tail.chapter === undefined || tail.verse === undefined) {
    return null;
  }
  const { book } = matchInfo;
  if (
    book.osis === "Esth" &&
    typeof tail.chapter === "string" &&
    ESTHER_ADDITIONS.has(tail.chapter) &&
    scheme === "vulgate"
  ) {
    return null;
  }

  const converted =
    scheme === "vulgate"
      ? mapVulgateToModern(book, tail.chapter, tail.verse, index)
      : mapModernToVulgate(book, tail.chapter, tail.verse, index);

  if (!converted) {
    return null;
  }

  const vChDisp = formatChapterDisplay(converted.vulgateChapter);
  const vTitle = getVulgateTitleForBook(book);
  const vCoord = `${vTitle} ${vChDisp}:${converted.vulgateVerse}`;
  const nodeId = `douay-rheims:${book.osis}.${converted.vulgateChapter}.${converted.vulgateVerse}`;

  const mChDisp = formatChapterDisplay(converted.modernChapter);
  const mShort = getModernShortForBook(book);
  const mCoord = converted.isSuperscription
    ? `${mShort} ${mChDisp} Title`
    : converted.modernVerseEnd !== undefined
      ? `${mShort} ${mChDisp}:${converted.modernVerse}-${converted.modernVerseEnd}`
      : `${mShort} ${mChDisp}:${converted.modernVerse}`;

  const coordsDiffer =
    converted.vulgateChapter !== converted.modernChapter ||
    converted.vulgateVerse !== converted.modernVerse ||
    converted.isSuperscription ||
    converted.modernVerseEnd !== undefined;

  let label: string;
  let secondaryLabel: string;

  if (scheme === "modern") {
    const inputChDisp = formatChapterDisplay(tail.chapter);
    const inputModernCoord = `${mShort} ${inputChDisp}:${tail.verse}`;
    const inputDiffersFromVulgate =
      converted.vulgateChapter !== tail.chapter ||
      converted.vulgateVerse !== tail.verse;

    if (book.title_differs) {
      const mInputFull = `${book.modern_title} ${inputChDisp}:${tail.verse}`;
      label = `${vCoord} (Modern ${mInputFull})`;
    } else if (inputDiffersFromVulgate) {
      label = `${vCoord} (Douay-Rheims) [from Modern ${inputModernCoord}]`;
    } else {
      label = vCoord;
    }
    secondaryLabel = `Douay-Rheims | ${book.osis}.${converted.vulgateChapter}.${converted.vulgateVerse}`;
  } else {
    if (book.title_differs) {
      const mFullTitle =
        book.osis === "Ps" ? "Psalm" : book.modern_title;
      const mFullCoord = converted.isSuperscription
        ? `${mFullTitle} ${mChDisp} Title`
        : `${mFullTitle} ${mChDisp}:${converted.modernVerse}`;
      label = `${vCoord} (Vulgate / Modern ${mFullCoord})`;
    } else if (coordsDiffer) {
      label = `${vCoord} (Douay-Rheims Vulgate)`;
    } else {
      label = vCoord;
    }
    secondaryLabel = coordsDiffer
      ? `Modern ${mCoord} | Douay-Rheims ${book.osis}.${converted.vulgateChapter}.${converted.vulgateVerse}`
      : `Douay-Rheims | ${book.osis}.${converted.vulgateChapter}.${converted.vulgateVerse}`;
  }

  let schemeNote = converted.note;
  if (!schemeNote && converted.isSuperscription) {
    schemeNote = "Psalm superscription";
  }

  return {
    id: `${nodeId}::${scheme}`,
    kind: "scripture",
    work: "douay-rheims",
    workTitle: versification.work_title,
    nodeId,
    label,
    secondaryLabel,
    schemeNote,
    matchedScheme: scheme,
    exact: converted.exact,
    isExternal: false,
  };
}

function buildChapterCandidatesFromScheme(
  matchInfo: BookMatchInfo,
  tail: ParsedCoordinateTail,
  scheme: VersificationScheme,
  versification: VersificationBundleData,
  index: VersificationIndex,
): JumpCandidate[] {
  if (tail.chapter === undefined) {
    return [];
  }
  const { book } = matchInfo;
  const ch = tail.chapter;

  if (ch === "P") {
    if (!book.has_prologue) {
      return [];
    }
    const vTitle = getVulgateTitleForBook(book);
    const label = book.title_differs
      ? `${vTitle} Prologue (Modern ${book.modern_title} Prologue)`
      : `${vTitle} Prologue`;
    return [
      {
        id: `douay-rheims:${book.osis}.P::${scheme}`,
        kind: "scripture",
        work: "douay-rheims",
        workTitle: versification.work_title,
        nodeId: `douay-rheims:${book.osis}.P`,
        label,
        secondaryLabel: `Douay-Rheims | ${book.osis}.P`,
        matchedScheme: scheme,
        exact: true,
        isExternal: false,
      },
    ];
  }

  if (scheme === "vulgate") {
    if (
      typeof ch !== "number" ||
      book.vulgate_chapter_verses[String(ch)] === undefined
    ) {
      return [];
    }
    const vTitle = getVulgateTitleForBook(book);
    const segments = index.segmentsByOsis.get(book.osis) ?? [];
    const modChapters = Array.from(
      new Set(
        segments
          .filter((s) => s.v_chapter === ch && s.m_start > 0)
          .map((s) => String(s.m_chapter)),
      ),
    );
    const modChStr = modChapters.length > 0 ? modChapters.join("/") : String(ch);
    const chDiffers = modChStr !== String(ch);
    const mShort = getModernShortForBook(book);

    let label: string;
    if (book.title_differs) {
      label = `${vTitle} ${ch} (Vulgate / Modern ${book.modern_title} ${modChStr})`;
    } else if (chDiffers) {
      label = `${vTitle} ${ch} (Douay-Rheims Vulgate, Modern ${mShort} ${modChStr})`;
    } else {
      label = `${vTitle} ${ch}`;
    }

    return [
      {
        id: `douay-rheims:${book.osis}.${ch}::vulgate`,
        kind: "scripture",
        work: "douay-rheims",
        workTitle: versification.work_title,
        nodeId: `douay-rheims:${book.osis}.${ch}`,
        label,
        secondaryLabel: `Douay-Rheims Chapter | ${book.osis}.${ch}`,
        matchedScheme: "vulgate",
        exact: true,
        isExternal: false,
      },
    ];
  }

  // Modern chapter resolution
  if (book.osis === "Ps") {
    if (typeof ch !== "number" || ch < 1 || ch > 150) {
      return [];
    }
    const matchingEntries = (versification.psalms?.entries ?? []).filter((e) =>
      e.modern_chapters.includes(ch),
    );
    if (matchingEntries.length === 0) {
      return [];
    }
    return matchingEntries.map((entry) => {
      const vCh = entry.vulgate_chapter;
      const differs = vCh !== ch;
      const label = differs
        ? `Psalm ${vCh} (Douay-Rheims) [from Modern Ps ${ch}]`
        : `Psalm ${vCh}`;
      return {
        id: `douay-rheims:Ps.${vCh}::modern`,
        kind: "scripture" as const,
        work: "douay-rheims",
        workTitle: versification.work_title,
        nodeId: `douay-rheims:Ps.${vCh}`,
        label,
        secondaryLabel: `Douay-Rheims Chapter | Ps.${vCh}`,
        matchedScheme: "modern" as const,
        exact: entry.modern_chapters.length === 1,
        isExternal: false,
      };
    });
  }

  if (book.osis === "Esth" && typeof ch === "string" && ESTHER_ADDITIONS.has(ch)) {
    const segments = (index.segmentsByOsis.get("Esth") ?? []).filter(
      (s) => s.m_chapter === ch,
    );
    const vChapters = Array.from(new Set(segments.map((s) => s.v_chapter)));
    return vChapters.map((vCh) => ({
      id: `douay-rheims:Esth.${vCh}::modern`,
      kind: "scripture" as const,
      work: "douay-rheims",
      workTitle: versification.work_title,
      nodeId: `douay-rheims:Esth.${vCh}`,
      label: `Esther ${vCh} (Modern Esther Addition ${ch})`,
      secondaryLabel: `Douay-Rheims Chapter | Esth.${vCh}`,
      matchedScheme: "modern" as const,
      exact: true,
      isExternal: false,
    }));
  }

  if (typeof ch !== "number" || ch < 1) {
    return [];
  }

  if (ch <= book.modern_chapters) {
    const segments = (index.segmentsByOsis.get(book.osis) ?? []).filter(
      (s) => s.m_chapter === ch && s.m_start > 0,
    );
    const vChapters =
      segments.length > 0
        ? Array.from(new Set(segments.map((s) => s.v_chapter)))
        : [ch];

    return vChapters
      .filter((vCh) => vCh === "P" || book.vulgate_chapter_verses[String(vCh)] !== undefined)
      .map((vCh) => {
        const vTitle = getVulgateTitleForBook(book);
        const differs = vCh !== ch;
        let label: string;
        if (book.title_differs) {
          label = `${vTitle} ${vCh} (Modern ${book.modern_title} ${ch})`;
        } else if (differs) {
          label = `${vTitle} ${vCh} (Douay-Rheims) [from Modern ${book.modern_abbrev} ${ch}]`;
        } else {
          label = `${vTitle} ${vCh}`;
        }
        return {
          id: `douay-rheims:${book.osis}.${vCh}::modern`,
          kind: "scripture" as const,
          work: "douay-rheims",
          workTitle: versification.work_title,
          nodeId: `douay-rheims:${book.osis}.${vCh}`,
          label,
          secondaryLabel: `Douay-Rheims Chapter | ${book.osis}.${vCh}`,
          matchedScheme: "modern" as const,
          exact: true,
          isExternal: false,
        };
      });
  }

  if (
    index.boundaryBooks.has(book.osis) &&
    book.vulgate_chapter_verses[String(ch)] !== undefined
  ) {
    const vTitle = getVulgateTitleForBook(book);
    return [
      {
        id: `douay-rheims:${book.osis}.${ch}::modern`,
        kind: "scripture",
        work: "douay-rheims",
        workTitle: versification.work_title,
        nodeId: `douay-rheims:${book.osis}.${ch}`,
        label: book.title_differs
          ? `${vTitle} ${ch} (Modern ${book.modern_title} ${ch})`
          : `${vTitle} ${ch}`,
        secondaryLabel: `Douay-Rheims Chapter | ${book.osis}.${ch}`,
        schemeNote:
          "English modern chapter boundary resolved via Vulgate coordinates",
        matchedScheme: "modern",
        exact: false,
        isExternal: false,
      },
    ];
  }

  return [];
}

function buildBookCandidate(
  matchInfo: BookMatchInfo,
  scheme: VersificationScheme,
  versification: VersificationBundleData,
): JumpCandidate {
  const { book } = matchInfo;
  const vTitle = book.vulgate_title;
  const nodeId = `douay-rheims:${book.osis}.1.1`;
  let label: string;
  if (book.title_differs) {
    label =
      scheme === "vulgate"
        ? `${vTitle} (Vulgate / Modern ${book.modern_title})`
        : `${vTitle} (Modern ${book.modern_title})`;
  } else {
    label = `${vTitle} 1:1`;
  }

  return {
    id: `${nodeId}::book::${scheme}`,
    kind: "scripture",
    work: "douay-rheims",
    workTitle: versification.work_title,
    nodeId,
    label,
    secondaryLabel: `Book Start | ${book.osis}.1.1`,
    schemeNote: `Opens ${vTitle} chapter 1, verse 1`,
    matchedScheme: scheme,
    exact: true,
    isExternal: false,
  };
}

export function resolveScriptureJump(
  query: string,
  versification: VersificationBundleData,
  schemeMode: JumpSchemeMode = "auto",
): JumpCandidate[] {
  const trimmed = query.trim();
  if (!trimmed) {
    return [];
  }

  const index = getVersificationIndex(versification);

  // Direct canonical Douay-Rheims node ID check
  const directMatch = /^douay-rheims:([A-Za-z0-9]+)\.([PpAaBbCcDdEeFf]|\d+)(?:\.(\d+))?$/.exec(
    trimmed,
  );
  if (directMatch) {
    const [, osisTok, chTok, vTok] = directMatch;
    const book =
      index.booksByOsis.get(osisTok) ??
      index.booksByOsisLower.get(osisTok.toLowerCase());
    if (!book) {
      return [];
    }
    const normCh: number | string = /^[Pp]$/.test(chTok)
      ? "P"
      : /^\d+$/.test(chTok)
        ? Number.parseInt(chTok, 10)
        : chTok.toUpperCase();

    if (vTok !== undefined) {
      const vNum = Number.parseInt(vTok, 10);
      const cand = buildVerseCandidateFromScheme(
        {
          book,
          inVulgateMap: true,
          inModernMap: false,
          inAliasMap: true,
          matchesModernAbbrev: false,
          matchesVulgateAbbrev: true,
        },
        {
          kind: "verse",
          chapter: normCh,
          verse: vNum,
          isRomanChapter: false,
          hasKeyword: false,
        },
        "vulgate",
        versification,
        index,
      );
      return cand ? [cand] : [];
    }

    return buildChapterCandidatesFromScheme(
      {
        book,
        inVulgateMap: true,
        inModernMap: false,
        inAliasMap: true,
        matchesModernAbbrev: false,
        matchesVulgateAbbrev: true,
      },
      {
        kind: "chapter",
        chapter: normCh,
        isRomanChapter: false,
        hasKeyword: false,
      },
      "vulgate",
      versification,
      index,
    );
  }

  const cleaned = trimmed.replace(/\s+/g, " ");
  const splitCandidates = getSplitCandidates(cleaned);

  for (const { bookToken, tail } of splitCandidates) {
    const vMatch = lookupBookForScheme(
      bookToken,
      versification,
      index,
      "vulgate",
    );
    const mMatch = lookupBookForScheme(
      bookToken,
      versification,
      index,
      "modern",
    );
    if (!vMatch && !mMatch) {
      continue;
    }

    const parsedVulgateTail = vMatch
      ? parseCoordinateTail(tail, vMatch.book)
      : null;
    const parsedModernTail = mMatch
      ? parseCoordinateTail(tail, mMatch.book)
      : null;

    if (!parsedVulgateTail && !parsedModernTail) {
      continue;
    }

    const results: JumpCandidate[] = [];
    const seenNodeIds = new Set<string>();
    const pushUnique = (cand: JumpCandidate | null) => {
      if (!cand || seenNodeIds.has(cand.nodeId)) {
        return;
      }
      seenNodeIds.add(cand.nodeId);
      results.push(cand);
    };

    const resolveSingleScheme = (scheme: VersificationScheme) => {
      const match = scheme === "vulgate" ? vMatch : mMatch;
      const parsedTail =
        scheme === "vulgate" ? parsedVulgateTail : parsedModernTail;
      if (!match || !parsedTail) {
        return;
      }
      if (parsedTail.kind === "book") {
        pushUnique(buildBookCandidate(match, scheme, versification));
      } else if (parsedTail.kind === "chapter") {
        for (const chCand of buildChapterCandidatesFromScheme(
          match,
          parsedTail,
          scheme,
          versification,
          index,
        )) {
          pushUnique(chCand);
        }
      } else {
        pushUnique(
          buildVerseCandidateFromScheme(
            match,
            parsedTail,
            scheme,
            versification,
            index,
          ),
        );
      }
    };

    if (schemeMode === "vulgate") {
      resolveSingleScheme("vulgate");
      return results;
    }

    if (schemeMode === "modern") {
      resolveSingleScheme("modern");
      return results;
    }

    // Auto / Both mode: prioritize according to explicit scheme cues, while
    // surfacing all distinct Vulgate vs Modern candidates clearly.
    const primaryTail = parsedVulgateTail ?? parsedModernTail;
    const isRomanOrKeyword = Boolean(
      primaryTail && (primaryTail.isRomanChapter || primaryTail.hasKeyword),
    );
    const isVulgateOnlyName = Boolean(
      vMatch &&
        vMatch.inVulgateMap &&
        !vMatch.inModernMap &&
        vMatch.book.title_differs,
    );
    const isModernOnlyName = Boolean(
      mMatch &&
        mMatch.inModernMap &&
        !mMatch.inVulgateMap,
    );

    if (isRomanOrKeyword || isVulgateOnlyName) {
      resolveSingleScheme("vulgate");
      if (!isRomanOrKeyword && !isVulgateOnlyName) {
        resolveSingleScheme("modern");
      }
      return results;
    }

    if (isModernOnlyName) {
      resolveSingleScheme("modern");
      return results;
    }

    const booksDiffer =
      vMatch && mMatch && vMatch.book.osis !== mMatch.book.osis;
    const preferModernFirst =
      !booksDiffer &&
      Boolean(
        mMatch &&
          (mMatch.book.osis === "Ps" || mMatch.matchesModernAbbrev),
      );

    if (preferModernFirst) {
      resolveSingleScheme("modern");
      resolveSingleScheme("vulgate");
    } else {
      resolveSingleScheme("vulgate");
      resolveSingleScheme("modern");
    }

    return results;
  }

  return [];
}

function findBaltimoreLessonForQuestion(
  questionNumber: number,
  context?: CatechismJumpContext,
): number | null {
  if (context?.baltimoreRoutes) {
    const suffix = `.Q${questionNumber}`;
    for (const nodeId of Object.keys(context.baltimoreRoutes.nodes)) {
      if (nodeId.endsWith(suffix)) {
        const match = /^baltimore-catechism:L(\d+)\.Q\d+$/.exec(nodeId);
        if (match) {
          return Number.parseInt(match[1], 10);
        }
      }
    }
  }

  if (context?.baltimoreToc) {
    for (const sec of context.baltimoreToc.sections) {
      if (
        sec.lesson !== undefined &&
        sec.question_range &&
        questionNumber >= sec.question_range[0] &&
        questionNumber <= sec.question_range[1]
      ) {
        return sec.lesson;
      }
    }
  }

  return null;
}

function makeCccCandidate(
  paragraph: number,
  context?: CatechismJumpContext,
): JumpCandidate | null {
  if (paragraph < 1 || paragraph > MAX_CCC_PARAGRAPH) {
    return null;
  }
  const nodeId = `catechism-ccc:${paragraph}`;
  if (
    context?.cccRoutes &&
    !Object.prototype.hasOwnProperty.call(context.cccRoutes.nodes, nodeId)
  ) {
    return null;
  }
  const meta = getWorkDisplayMeta("catechism-ccc");
  return {
    id: `${nodeId}::catechism`,
    kind: "catechism",
    work: "catechism-ccc",
    workTitle: "Catechism of the Catholic Church (1992 Citation Index)",
    nodeId,
    label: `CCC ${paragraph}`,
    secondaryLabel: `${meta.badgeLabel} | External Citation Index (Vatican.va)`,
    matchedScheme: "catechism",
    exact: true,
    isExternal: true,
  };
}

function makeTrentCandidate(
  part: number,
  chapter: number,
  paragraph?: number,
  context?: CatechismJumpContext,
): JumpCandidate | null {
  const para = paragraph ?? 1;
  if (part < 0 || part > 4 || chapter < 1 || para < 1) {
    return null;
  }
  const nodeId = `catechism-of-trent:${part}.${chapter}.${para}`;
  if (
    context?.trentRoutes &&
    !Object.prototype.hasOwnProperty.call(context.trentRoutes.nodes, nodeId)
  ) {
    return null;
  }
  return {
    id: `${nodeId}::catechism`,
    kind: "catechism",
    work: "catechism-of-trent",
    workTitle: "Catechism of the Council of Trent (1923)",
    nodeId,
    label: `Trent ${part}.${chapter}.${para}`,
    secondaryLabel: `Catechism of the Council of Trent (1923) | ${part}.${chapter}.${para}`,
    schemeNote:
      paragraph === undefined
        ? `Opens Part ${part}, Chapter ${chapter}, Paragraph 1`
        : undefined,
    matchedScheme: "catechism",
    exact: paragraph !== undefined,
    isExternal: false,
  };
}

function makeBaltimoreCandidate(
  nodeId: string,
  label: string,
  context?: CatechismJumpContext,
): JumpCandidate | null {
  if (
    context?.baltimoreRoutes &&
    !Object.prototype.hasOwnProperty.call(context.baltimoreRoutes.nodes, nodeId)
  ) {
    return null;
  }
  return {
    id: `${nodeId}::catechism`,
    kind: "catechism",
    work: "baltimore-catechism",
    workTitle: "Baltimore Catechism No. 3 (1885)",
    nodeId,
    label,
    secondaryLabel: `Baltimore Catechism No. 3 (1885) | ${nodeId.split(":")[1] ?? nodeId}`,
    matchedScheme: "catechism",
    exact: true,
    isExternal: false,
  };
}

export function resolveCatechismJump(
  query: string,
  context?: CatechismJumpContext,
): JumpCandidate[] {
  const trimmed = query.trim().replace(/\s+/g, " ");
  if (!trimmed) {
    return [];
  }

  // Canonical catechism IDs
  const canonical = splitCanonicalNodeId(trimmed);
  if (canonical) {
    if (canonical.work === "catechism-ccc") {
      const n = Number.parseInt(canonical.localId, 10);
      if (String(n) === canonical.localId) {
        const cand = makeCccCandidate(n, context);
        return cand ? [cand] : [];
      }
      return [];
    }
    if (canonical.work === "catechism-of-trent") {
      const m = /^(\d+)\.(\d+)\.(\d+)$/.exec(canonical.localId);
      if (!m) {
        return [];
      }
      const cand = makeTrentCandidate(
        Number.parseInt(m[1], 10),
        Number.parseInt(m[2], 10),
        Number.parseInt(m[3], 10),
        context,
      );
      return cand ? [cand] : [];
    }
    if (canonical.work === "baltimore-catechism") {
      const cand = makeBaltimoreCandidate(
        canonical.canonicalId,
        `Baltimore ${canonical.localId}`,
        context,
      );
      return cand ? [cand] : [];
    }
  }

  // CCC <paragraph>
  const mCcc = CCC_QUERY_RE.exec(trimmed);
  if (mCcc) {
    const para = Number.parseInt(mCcc[1], 10);
    const cand = makeCccCandidate(para, context);
    return cand ? [cand] : [];
  }

  // Trent <part>.<chapter>.<paragraph>
  const mTrent = TRENT_QUERY_RE.exec(trimmed);
  if (mTrent) {
    const part = Number.parseInt(mTrent[1], 10);
    const chapter = Number.parseInt(mTrent[2], 10);
    const para = mTrent[3] !== undefined ? Number.parseInt(mTrent[3], 10) : undefined;
    const cand = makeTrentCandidate(part, chapter, para, context);
    return cand ? [cand] : [];
  }

  // Baltimore L<lesson>.Q<question>
  const mBcLessonQ = BALTIMORE_LESSON_Q_RE.exec(trimmed);
  if (mBcLessonQ) {
    const lesson = Number.parseInt(mBcLessonQ[1], 10);
    const qNum = Number.parseInt(mBcLessonQ[2], 10);
    if (lesson < 0 || lesson > 37 || qNum < 1 || qNum > MAX_BALTIMORE_QUESTION) {
      return [];
    }
    const cand = makeBaltimoreCandidate(
      `baltimore-catechism:L${lesson}.Q${qNum}`,
      `Baltimore Catechism Lesson ${lesson}, Q. ${qNum}`,
      context,
    );
    return cand ? [cand] : [];
  }

  // Baltimore L<lesson>.Intro
  const mBcIntro = BALTIMORE_LESSON_INTRO_RE.exec(trimmed);
  if (mBcIntro) {
    const lesson = Number.parseInt(mBcIntro[1], 10);
    if (lesson < 0 || lesson > 37) {
      return [];
    }
    const cand = makeBaltimoreCandidate(
      `baltimore-catechism:L${lesson}.Intro`,
      `Baltimore Catechism Lesson ${lesson} Introduction`,
      context,
    );
    return cand ? [cand] : [];
  }

  // Baltimore P.<n>
  const mBcPrayer = BALTIMORE_PRAYER_RE.exec(trimmed);
  if (mBcPrayer) {
    const pNum = Number.parseInt(mBcPrayer[1], 10);
    if (pNum < 1 || pNum > MAX_BALTIMORE_PRAYER) {
      return [];
    }
    const cand = makeBaltimoreCandidate(
      `baltimore-catechism:P.${pNum}`,
      `Baltimore Catechism Prayer ${pNum}`,
      context,
    );
    return cand ? [cand] : [];
  }

  // Baltimore Q. <n> / BC <n>
  const mBcQuestion = BALTIMORE_QUESTION_RE.exec(trimmed);
  if (mBcQuestion) {
    const qNum = Number.parseInt(mBcQuestion[1], 10);
    if (qNum < 1 || qNum > MAX_BALTIMORE_QUESTION) {
      return [];
    }
    const lesson = findBaltimoreLessonForQuestion(qNum, context);
    if (lesson === null) {
      return [];
    }
    const cand = makeBaltimoreCandidate(
      `baltimore-catechism:L${lesson}.Q${qNum}`,
      `Baltimore Catechism Q. ${qNum} (Lesson ${lesson})`,
      context,
    );
    return cand ? [cand] : [];
  }

  // Bare paragraph number (e.g. "1384") -> CCC <n> (and Baltimore Q. <n> if in range & indexed)
  const mBare = BARE_INT_RE.exec(trimmed);
  if (mBare) {
    const num = Number.parseInt(mBare[1], 10);
    const out: JumpCandidate[] = [];
    const cccCand = makeCccCandidate(num, context);
    if (cccCand) {
      out.push(cccCand);
    }
    if (num >= 1 && num <= MAX_BALTIMORE_QUESTION) {
      const lesson = findBaltimoreLessonForQuestion(num, context);
      if (lesson !== null) {
        const bcCand = makeBaltimoreCandidate(
          `baltimore-catechism:L${lesson}.Q${num}`,
          `Baltimore Catechism Q. ${num} (Lesson ${lesson})`,
          context,
        );
        if (bcCand) {
          out.push(bcCand);
        }
      }
    }
    return out;
  }

  return [];
}

const ROMAN_MISSAL_WORK = "roman-missal";
const ROMAN_MISSAL_DEFAULT_TITLE =
  "The Roman Missal (1913/1920 Westminster Edition)";
const MAX_MISSAL_CANDIDATES = 8;

const MISSAL_PREFIX_RE =
  /^(?:(?:roman\s+)?missal|(?:mass|feast)\s+(?:of|for)(?:\s+the)?)\s+(.+)$/i;
const MISSAL_BARE_RE = /^(?:roman\s+)?missal$/i;
const ORDO_PREFIX_RE =
  /^(?:(?:roman\s+)?missal\s+)?(?:ordo(?:\s+missae)?|ordinary(?:\s+of\s+the\s+mass)?)(?:\s+(.+))?$/i;

const MISSAL_STOP_WORDS = new Set(["of", "the", "in", "for", "and", "a", "an", "to"]);

interface MissalNamedTarget {
  phrases: readonly string[];
  nodeId: string;
  chunkId: string;
  label: string;
  subtitle: string;
  note?: string;
}

const MISSAL_NAMED_ALIASES: readonly MissalNamedTarget[] = [
  {
    phrases: ["dies irae", "dies irae dies illa"],
    nodeId: "roman-missal:votive.requiem.sequence_01",
    chunkId: "votive.requiem",
    label: "Dies irae (Requiem Sequence)",
    subtitle: "Masses for the Dead",
  },
  {
    phrases: ["stabat mater", "stabat mater dolorosa"],
    nodeId: "roman-missal:sancti.09_15_seven_sorrows_bvm.sequence_01",
    chunkId: "sancti.09_15_seven_sorrows_bvm",
    label: "Stabat Mater dolorosa (Sequence)",
    subtitle: "Seven Sorrows of the B. V. Mary (September 15)",
  },
  {
    phrases: ["lauda sion", "lauda sion salvatorem"],
    nodeId: "roman-missal:corpus_christi.sequence_01",
    chunkId: "corpus_christi",
    label: "Lauda, Sion, Salvatorem (Sequence)",
    subtitle: "Feast of Corpus Christi",
  },
  {
    phrases: ["veni sancte spiritus"],
    nodeId: "roman-missal:pentecost.sequence_01",
    chunkId: "pentecost",
    label: "Veni, Sancte Spiritus (Sequence)",
    subtitle: "Whit-Sunday (Pentecost)",
  },
  {
    phrases: ["victimae paschali", "victimae paschali laudes"],
    nodeId: "roman-missal:easter_sunday.sequence_01",
    chunkId: "easter_sunday",
    label: "Victimae paschali laudes (Sequence)",
    subtitle: "Easter Sunday",
  },
];

// Fixed Christmas/Epiphany feasts whose Temporal mass_index entries omit feast_date
const MISSAL_FIXED_TEMPORAL_ALIASES: readonly MissalNamedTarget[] = [
  {
    phrases: ["christmas", "christmas day", "nativity", "dec 25", "december 25", "12 25"],
    nodeId: "roman-missal:christmas_day.intro",
    chunkId: "christmas_day",
    label: "Christmas Day (Nativity of Our Lord, Third Mass)",
    subtitle: "December 25",
  },
  {
    phrases: ["christmas", "christmas midnight", "midnight mass", "dec 25", "december 25", "12 25"],
    nodeId: "roman-missal:christmas_midnight.intro",
    chunkId: "christmas_midnight",
    label: "Christmas Midnight Mass (First Mass)",
    subtitle: "December 25",
  },
  {
    phrases: ["christmas", "christmas dawn", "dec 25", "december 25", "12 25"],
    nodeId: "roman-missal:christmas_dawn.intro",
    chunkId: "christmas_dawn",
    label: "Christmas Dawn Mass (Second Mass)",
    subtitle: "December 25",
  },
  {
    phrases: ["jan 1", "january 1", "01 01", "1 1"],
    nodeId: "roman-missal:circumcision.intro",
    chunkId: "circumcision",
    label: "The Circumcision and Octave-Day of the Nativity",
    subtitle: "January 1",
  },
  {
    phrases: ["jan 6", "january 6", "01 06", "1 6"],
    nodeId: "roman-missal:epiphany.intro",
    chunkId: "epiphany",
    label: "Epiphany of the Lord",
    subtitle: "January 6",
  },
];

const MISSAL_DATE_MONTH_RE =
  /^(?:jan(?:uary)?|feb(?:ruary)?|mar(?:ch)?|apr(?:il)?|may|jun(?:e)?|jul(?:y)?|aug(?:ust)?|sep(?:t(?:ember)?)?|oct(?:ober)?|nov(?:ember)?|dec(?:ember)?)$/i;

function isDateLikeMissalQuery(rawSubQuery: string): boolean {
  const cleaned = normalizeMissalSearchText(rawSubQuery).replace(/\.(\s|$)/g, "$1").trim();
  if (/^\d{1,2}[-/]\d{1,2}$/.test(cleaned)) {
    return true;
  }
  const monthFirst = /^([a-z]+)\s+(\d{1,2})$/.exec(cleaned);
  if (monthFirst && MISSAL_DATE_MONTH_RE.test(monthFirst[1])) {
    return true;
  }
  const dayFirst = /^(\d{1,2})\s+([a-z]+)$/.exec(cleaned);
  if (dayFirst && MISSAL_DATE_MONTH_RE.test(dayFirst[2])) {
    return true;
  }
  return false;
}

const ORDO_SUBSECTION_TARGETS: readonly MissalNamedTarget[] = [
  {
    phrases: ["asperges", "asperges me"],
    nodeId: "roman-missal:ordo.asperges.01_asperges_me",
    chunkId: "ordo.asperges",
    label: "Asperges Me",
    subtitle: "Ordinary of the Mass",
  },
  {
    phrases: ["vidi aquam"],
    nodeId: "roman-missal:ordo.asperges.02_vidi_aquam",
    chunkId: "ordo.asperges",
    label: "Vidi Aquam (Paschaltide)",
    subtitle: "Ordinary of the Mass",
  },
  {
    phrases: [
      "preparatory",
      "prayers at the foot of the altar",
      "foot of the altar",
      "introibo",
      "judica me",
    ],
    nodeId: "roman-missal:ordo.preparatory.01_prayers_at_foot_of_altar",
    chunkId: "ordo.preparatory",
    label: "Prayers at the Foot of the Altar",
    subtitle: "Ordinary of the Mass",
  },
  {
    phrases: ["confiteor", "absolution"],
    nodeId: "roman-missal:ordo.preparatory.02_confiteor_and_absolution",
    chunkId: "ordo.preparatory",
    label: "Confiteor and Absolution",
    subtitle: "Ordinary of the Mass",
  },
  {
    phrases: ["kyrie", "kyrie eleison", "introit"],
    nodeId: "roman-missal:ordo.preparatory.03_introit_and_kyrie",
    chunkId: "ordo.preparatory",
    label: "Introit Rubrics and Kyrie Eleison",
    subtitle: "Ordinary of the Mass",
  },
  {
    phrases: ["gloria", "gloria in excelsis", "gloria in excelsis deo"],
    nodeId: "roman-missal:ordo.preparatory.04_gloria_in_excelsis",
    chunkId: "ordo.preparatory",
    label: "Gloria in Excelsis Deo",
    subtitle: "Ordinary of the Mass",
  },
  {
    phrases: ["additional collects", "collects"],
    nodeId: "roman-missal:ordo.preparatory.05_additional_collects",
    chunkId: "ordo.preparatory",
    label: "Additional Collects (1-13)",
    subtitle: "Ordinary of the Mass",
  },
  {
    phrases: ["munda cor", "munda cor meum"],
    nodeId: "roman-missal:ordo.preparatory.06_epistle_and_gospel_prayers",
    chunkId: "ordo.preparatory",
    label: "Epistle Rubrics, Munda Cor Meum, and Gospel",
    subtitle: "Ordinary of the Mass",
  },
  {
    phrases: ["credo", "creed", "nicene creed"],
    nodeId: "roman-missal:ordo.preparatory.07_nicene_creed",
    chunkId: "ordo.preparatory",
    label: "The Nicene Creed (Credo)",
    subtitle: "Ordinary of the Mass",
  },
  {
    phrases: ["offertory", "suscipe sancte pater", "offering of the host"],
    nodeId: "roman-missal:ordo.offertory.01_offertory_verse_and_host",
    chunkId: "ordo.offertory",
    label: "Offertory and Offering of the Host",
    subtitle: "Ordinary of the Mass",
  },
  {
    phrases: ["lavabo", "washing of hands"],
    nodeId: "roman-missal:ordo.offertory.04_lavabo",
    chunkId: "ordo.offertory",
    label: "At the Lavabo (Washing of Hands)",
    subtitle: "Ordinary of the Mass",
  },
  {
    phrases: ["orate fratres", "suscipe sancta trinitas"],
    nodeId:
      "roman-missal:ordo.offertory.05_suscipe_sancta_trinitas_and_orate_fratres",
    chunkId: "ordo.offertory",
    label: "Suscipe, Sancta Trinitas and Orate, Fratres",
    subtitle: "Ordinary of the Mass",
  },
  {
    phrases: ["additional secrets", "secrets", "secret"],
    nodeId: "roman-missal:ordo.offertory.06_additional_secrets",
    chunkId: "ordo.offertory",
    label: "Secret Prayer Rubric and Additional Secrets (1-13)",
    subtitle: "Ordinary of the Mass",
  },
  {
    phrases: ["preface", "prefaces", "sursum corda"],
    nodeId: "roman-missal:ordo.prefaces.00_dialogue",
    chunkId: "ordo.prefaces",
    label: "The Prefaces (Sursum Corda Dialogue)",
    subtitle: "Ordinary of the Mass",
  },
  {
    phrases: ["requiem preface", "preface for the dead", "preface dead"],
    nodeId: "roman-missal:ordo.prefaces.13_requiem",
    chunkId: "ordo.prefaces",
    label: "Preface in Masses for the Dead",
    subtitle: "Ordinary of the Mass",
  },
  {
    phrases: ["st joseph preface", "joseph preface"],
    nodeId: "roman-missal:ordo.prefaces.12_st_joseph",
    chunkId: "ordo.prefaces",
    label: "Preface of St. Joseph",
    subtitle: "Ordinary of the Mass",
  },
  {
    phrases: ["sanctus", "benedictus"],
    nodeId: "roman-missal:ordo.prefaces.14_sanctus",
    chunkId: "ordo.prefaces",
    label: "Sanctus and Benedictus",
    subtitle: "Ordinary of the Mass",
  },
  {
    phrases: ["canon", "canon of the mass", "te igitur"],
    nodeId: "roman-missal:ordo.canon.01_te_igitur_and_memento_living",
    chunkId: "ordo.canon",
    label: "The Canon of the Mass (Te Igitur)",
    subtitle: "Ordinary of the Mass",
  },
  {
    phrases: ["communicantes"],
    nodeId: "roman-missal:ordo.canon.02_communicantes",
    chunkId: "ordo.canon",
    label: "Communicantes",
    subtitle: "Ordinary of the Mass",
  },
  {
    phrases: ["hanc igitur", "quam oblationem"],
    nodeId: "roman-missal:ordo.canon.03_hanc_igitur_and_quam_oblationem",
    chunkId: "ordo.canon",
    label: "Hanc Igitur and Quam Oblationem",
    subtitle: "Ordinary of the Mass",
  },
  {
    phrases: ["consecration", "qui pridie"],
    nodeId: "roman-missal:ordo.canon.04_consecration",
    chunkId: "ordo.canon",
    label: "Qui Pridie (The Consecration)",
    subtitle: "Ordinary of the Mass",
  },
  {
    phrases: ["elevation", "o pie pellicane", "ave caro christi cara"],
    nodeId: "roman-missal:ordo.canon.05_elevation_devotions",
    chunkId: "ordo.canon",
    label: "Private Devotions at the Elevation",
    subtitle: "Ordinary of the Mass",
  },
  {
    phrases: ["unde et memores", "supra quae", "supplices"],
    nodeId: "roman-missal:ordo.canon.06_unde_et_memores_to_supplices",
    chunkId: "ordo.canon",
    label: "Unde et Memores, Supra Quae, and Supplices",
    subtitle: "Ordinary of the Mass",
  },
  {
    phrases: ["memento dead", "memento of the dead", "nobis quoque"],
    nodeId: "roman-missal:ordo.canon.07_memento_dead_and_nobis_quoque",
    chunkId: "ordo.canon",
    label: "Memento of the Dead and Nobis Quoque",
    subtitle: "Ordinary of the Mass",
  },
  {
    phrases: ["communion", "pater noster", "libera nos", "pax domini"],
    nodeId: "roman-missal:ordo.communion.01_pater_noster_libera_and_pax",
    chunkId: "ordo.communion",
    label: "Pater Noster, Libera Nos, and Communion",
    subtitle: "Ordinary of the Mass",
  },
  {
    phrases: ["agnus dei", "domine non sum dignus"],
    nodeId: "roman-missal:ordo.communion.02_agnus_dei_and_prayers_before_communion",
    chunkId: "ordo.communion",
    label: "Agnus Dei and Prayers Before Communion",
    subtitle: "Ordinary of the Mass",
  },
  {
    phrases: ["ave verum", "anima christi", "ave verum corpus"],
    nodeId: "roman-missal:ordo.communion.04_ave_verum_and_anima_christi",
    chunkId: "ordo.communion",
    label: "Ave Verum Corpus and Anima Christi",
    subtitle: "Ordinary of the Mass",
  },
  {
    phrases: ["concluding", "ablutions", "additional postcommunions"],
    nodeId: "roman-missal:ordo.concluding.01_ablutions_and_additional_postcommunions",
    chunkId: "ordo.concluding",
    label: "Ablutions and Additional Post-Communions",
    subtitle: "Ordinary of the Mass",
  },
  {
    phrases: ["dismissal", "ite missa est", "placeat", "final blessing"],
    nodeId: "roman-missal:ordo.concluding.02_ite_missa_est_placeat_and_blessing",
    chunkId: "ordo.concluding",
    label: "Dismissal (Ite, Missa Est) and Final Blessing",
    subtitle: "Ordinary of the Mass",
  },
  {
    phrases: ["last gospel", "john 1:1-14"],
    nodeId: "roman-missal:ordo.concluding.03_last_gospel",
    chunkId: "ordo.concluding",
    label: "The Last Gospel (John 1:1-14)",
    subtitle: "Ordinary of the Mass",
  },
  {
    phrases: ["thanksgiving", "thanksgiving after mass"],
    nodeId: "roman-missal:ordo.concluding.05_thanksgiving_after_mass",
    chunkId: "ordo.concluding",
    label: "Thanksgiving After Mass (Ps. 150)",
    subtitle: "Ordinary of the Mass",
  },
];

const MISSAL_PROPER_PART_QUALIFIERS: ReadonlyArray<{
  pattern: RegExp;
  label: string;
  suffixes: readonly string[];
}> = [
  { pattern: /^post[\s-]?communion$/i, label: "Post-Communion", suffixes: ["postcommunion", "postcommunion_1"] },
  { pattern: /^introit$/i, label: "Introit", suffixes: ["introit"] },
  { pattern: /^collect$/i, label: "Collect", suffixes: ["collect"] },
  { pattern: /^epistle$/i, label: "Epistle", suffixes: ["epistle", "lesson"] },
  { pattern: /^lesson$/i, label: "Lesson", suffixes: ["lesson", "epistle"] },
  { pattern: /^gradual$/i, label: "Gradual", suffixes: ["gradual"] },
  { pattern: /^tract$/i, label: "Tract", suffixes: ["tract"] },
  { pattern: /^alleluia$/i, label: "Alleluia", suffixes: ["alleluia"] },
  { pattern: /^(?:sequence|seq\.?)$/i, label: "Sequence", suffixes: ["sequence_01", "sequence"] },
  { pattern: /^gospel$/i, label: "Gospel", suffixes: ["gospel", "gospel_1"] },
  { pattern: /^offertory$/i, label: "Offertory", suffixes: ["offertory"] },
  { pattern: /^secret$/i, label: "Secret", suffixes: ["secret", "secret_1"] },
  { pattern: /^preface$/i, label: "Preface", suffixes: ["preface"] },
  { pattern: /^communion$/i, label: "Communion", suffixes: ["communion"] },
  { pattern: /^(?:intro|rubrics)$/i, label: "Rubrics", suffixes: ["intro", "mass_reference"] },
];

const MISSAL_OVERVIEW_CHUNKS: readonly string[] = [
  "intro.general_calendar",
  "ordo.canon",
  "easter_sunday",
  "corpus_christi",
  "votive.requiem",
  "intro.front_matter",
];

function normalizeMissalPhrase(value: string): string {
  return normalizeMissalSearchText(value)
    .replace(/[^a-z0-9]+/g, " ")
    .replace(/\s+/g, " ")
    .trim();
}

function cleanMissalMassTitle(sec: TocSectionEntry): string {
  const raw = sec.mass_title?.trim() || sec.title.trim();
  return raw.replace(/:\s*Rubrics(?:\s+and\s+Station)?$/i, "").trim() || raw;
}

function stripMissalTitlePrefixes(normalizedTitle: string): string {
  return normalizedTitle
    .replace(/^(?:the\s+)?feast\s+of\s+(?:the\s+)?/, "")
    .replace(/^the\s+/, "")
    .trim();
}

function formatMissalLocalPartLabel(localId: string, chunkId: string): string {
  const prefix = `${chunkId}.`;
  if (!localId.startsWith(prefix)) {
    return localId;
  }
  const part = localId.slice(prefix.length).replace(/^\d+_/, "");
  return part
    .split("_")
    .filter(Boolean)
    .map((word) => word.charAt(0).toUpperCase() + word.slice(1))
    .join(" ");
}

function makeMissalCandidate(
  nodeId: string,
  label: string,
  secondaryParts: readonly string[],
  workTitle: string,
  exact: boolean,
  schemeNote?: string,
): JumpCandidate {
  const localId = nodeId.startsWith(`${ROMAN_MISSAL_WORK}:`)
    ? nodeId.slice(ROMAN_MISSAL_WORK.length + 1)
    : nodeId;
  const cleanedParts = secondaryParts.filter((part) => part.trim().length > 0);
  if (!cleanedParts.includes(localId)) {
    cleanedParts.push(localId);
  }
  return {
    id: `${nodeId}::liturgy`,
    kind: "liturgy",
    work: ROMAN_MISSAL_WORK,
    workTitle,
    nodeId,
    label,
    secondaryLabel: cleanedParts.join(" | "),
    schemeNote,
    matchedScheme: "liturgy",
    exact,
    isExternal: false,
  };
}

function resolveNamedMissalTarget(
  target: MissalNamedTarget,
  context?: MissalJumpContext,
): JumpCandidate | null {
  const toc = context?.missalToc;
  const routes = context?.missalRoutes;
  const workTitle = toc?.work_title ?? ROMAN_MISSAL_DEFAULT_TITLE;
  const hasNode = (id: string) =>
    Boolean(routes && Object.prototype.hasOwnProperty.call(routes.nodes, id));

  let resolvedNodeId: string | null = null;
  let label = target.label;
  if (routes) {
    if (hasNode(target.nodeId)) {
      resolvedNodeId = target.nodeId;
    } else if (toc) {
      const sec = toc.sections.find((s) => s.chunk_id === target.chunkId);
      if (sec) {
        resolvedNodeId = sec.first_node_id;
        label = cleanMissalMassTitle(sec);
      }
    }
  } else if (toc) {
    const sec = toc.sections.find((s) => s.chunk_id === target.chunkId);
    if (sec) {
      resolvedNodeId = target.nodeId;
    }
  } else {
    resolvedNodeId = target.nodeId;
  }

  if (!resolvedNodeId) {
    return null;
  }

  return makeMissalCandidate(
    resolvedNodeId,
    label,
    ["Roman Missal", target.subtitle],
    workTitle,
    true,
    target.note,
  );
}

function matchNamedMissalTargets(
  normPhrase: string,
  targets: readonly MissalNamedTarget[],
  allowPrefix: boolean,
): MissalNamedTarget[] {
  const exact: MissalNamedTarget[] = [];
  const prefix: MissalNamedTarget[] = [];
  for (const target of targets) {
    let matchedExact = false;
    let matchedPrefix = false;
    for (const phrase of target.phrases) {
      if (phrase === normPhrase) {
        matchedExact = true;
        break;
      }
      if (allowPrefix && normPhrase.length >= 3 && phrase.startsWith(normPhrase)) {
        matchedPrefix = true;
      }
    }
    if (matchedExact) {
      exact.push(target);
    } else if (matchedPrefix) {
      prefix.push(target);
    }
  }
  return exact.length > 0 ? exact : prefix;
}

function buildMissalSectionCandidate(
  sec: TocSectionEntry,
  workTitle: string,
  exact: boolean,
  partMatch?: { label: string; suffixes: readonly string[] },
  context?: MissalJumpContext,
): JumpCandidate {
  const routes = context?.missalRoutes;
  let nodeId = sec.first_node_id;
  let appliedPartLabel: string | undefined;

  if (partMatch && routes) {
    for (const suffix of partMatch.suffixes) {
      const candidateId = `${ROMAN_MISSAL_WORK}:${sec.chunk_id}.${suffix}`;
      if (Object.prototype.hasOwnProperty.call(routes.nodes, candidateId)) {
        nodeId = candidateId;
        appliedPartLabel = partMatch.label;
        break;
      }
    }
  }

  const baseLabel = cleanMissalMassTitle(sec);
  const label = appliedPartLabel ? `${baseLabel}: ${appliedPartLabel}` : baseLabel;
  const secondaryParts: string[] = ["Roman Missal"];
  const formattedDate = formatMissalFeastDate(sec.feast_date);
  if (formattedDate) {
    secondaryParts.push(formattedDate);
  }
  if (sec.latin_incipit) {
    secondaryParts.push(sec.latin_incipit);
  }

  return makeMissalCandidate(
    nodeId,
    label,
    secondaryParts,
    workTitle,
    exact,
  );
}

function scoreMissalSection(
  sec: TocSectionEntry,
  rawSubQuery: string,
  normPhrase: string,
  divisionFilter?: string,
): number {
  const rawDateQuery = normalizeMissalSearchText(rawSubQuery);
  const compactDateQuery = rawDateQuery
    .replace(/\.(\s|$)/g, "$1")
    .trim();

  const dateTokens = buildFeastDateSearchTokens(sec.feast_date);
  if (
    rawDateQuery &&
    (dateTokens.includes(rawDateQuery) || dateTokens.includes(compactDateQuery))
  ) {
    return 950;
  }

  // Strictly match feast dates when the user typed a date expression (avoids
  // "11-02" matching "02-11" or "Nov 2" matching "canticum novum" + "24th").
  if (isDateLikeMissalQuery(rawSubQuery)) {
    return 0;
  }

  if (!normPhrase) {
    return 0;
  }

  const rawTitle = cleanMissalMassTitle(sec);
  const normTitle = normalizeMissalPhrase(rawTitle);
  const normCoreTitle = stripMissalTitlePrefixes(normTitle);
  const normMassTitle = sec.mass_title
    ? normalizeMissalPhrase(sec.mass_title)
    : "";
  const normChunkId = normalizeMissalPhrase(sec.chunk_id);
  const normIncipit = sec.latin_incipit
    ? normalizeMissalPhrase(sec.latin_incipit)
    : "";
  // Exclude the shared division prefix ("The Ordinary and Canon of the Mass >")
  // so Ordo Canon does not match unrelated Ordinary sections.
  const leafBreadcrumb =
    divisionFilter === "ordo" || sec.breadcrumb.includes(">")
      ? sec.breadcrumb.slice(sec.breadcrumb.lastIndexOf(">") + 1).trim()
      : sec.breadcrumb;
  const normLeafBreadcrumb = normalizeMissalPhrase(leafBreadcrumb);

  if (
    normChunkId === normPhrase ||
    normTitle === normPhrase ||
    normCoreTitle === normPhrase ||
    (normMassTitle && normMassTitle === normPhrase)
  ) {
    return 1000;
  }

  if (normIncipit && normIncipit === normPhrase) {
    return 900;
  }

  if (
    normCoreTitle.startsWith(normPhrase) ||
    normTitle.startsWith(normPhrase) ||
    (normMassTitle && normMassTitle.startsWith(normPhrase))
  ) {
    return 880;
  }

  if (normIncipit && normIncipit.startsWith(normPhrase)) {
    return 860;
  }

  if (
    normTitle.includes(normPhrase) ||
    normCoreTitle.includes(normPhrase) ||
    (normMassTitle && normMassTitle.includes(normPhrase))
  ) {
    return 800;
  }

  if (normIncipit && normIncipit.includes(normPhrase)) {
    return 760;
  }

  const rawTokens = normPhrase.split(" ").filter(Boolean);
  const tokens =
    rawTokens.length > 1
      ? rawTokens.filter((t) => !MISSAL_STOP_WORDS.has(t))
      : rawTokens;
  if (tokens.length > 0) {
    const combinedNorm = normalizeMissalPhrase(
      [
        sec.title,
        sec.mass_title ?? "",
        sec.latin_incipit ?? "",
        leafBreadcrumb,
        sec.chunk_id,
        sec.season ?? "",
        sec.liturgical_rank ?? "",
        sec.liturgical_color ?? "",
        ...dateTokens,
      ].join(" "),
    );
    const combinedWords = combinedNorm.split(" ").filter(Boolean);
    const allMatchPrefix = tokens.every((tok) =>
      combinedWords.some((word) => word.startsWith(tok)),
    );
    if (allMatchPrefix) {
      return 650;
    }
  }

  if (
    normChunkId.includes(normPhrase) ||
    normLeafBreadcrumb.includes(normPhrase) ||
    normalizeMissalPhrase(sec.season ?? "").includes(normPhrase) ||
    normalizeMissalPhrase(sec.liturgical_rank ?? "").includes(normPhrase) ||
    normalizeMissalPhrase(sec.liturgical_color ?? "").includes(normPhrase)
  ) {
    return 500;
  }

  return 0;
}

function searchMissalSections(
  rawSubQuery: string,
  toc: NodeWorkTocData,
  context?: MissalJumpContext,
  partMatch?: { label: string; suffixes: readonly string[] },
  divisionFilter?: string,
): JumpCandidate[] {
  const normPhrase = normalizeMissalPhrase(rawSubQuery);
  const ranked: Array<{
    sec: TocSectionEntry;
    score: number;
    isStub: boolean;
    titleLen: number;
    order: number;
  }> = [];

  for (const [order, sec] of toc.sections.entries()) {
    if (divisionFilter && sec.division !== divisionFilter) {
      continue;
    }
    const score = scoreMissalSection(sec, rawSubQuery, normPhrase, divisionFilter);
    if (score <= 0) {
      continue;
    }
    const isStub =
      sec.node_count <= 1 || sec.first_node_id.endsWith(".mass_reference");
    ranked.push({
      sec,
      score,
      isStub,
      titleLen: cleanMissalMassTitle(sec).length,
      order,
    });
  }

  ranked.sort((a, b) => {
    if (b.score !== a.score) {
      return b.score - a.score;
    }
    if (a.isStub !== b.isStub) {
      return a.isStub ? 1 : -1;
    }
    if (a.titleLen !== b.titleLen) {
      return a.titleLen - b.titleLen;
    }
    return a.order - b.order;
  });

  return ranked
    .slice(0, MAX_MISSAL_CANDIDATES)
    .map((entry) =>
      buildMissalSectionCandidate(
        entry.sec,
        toc.work_title,
        entry.score >= 880,
        partMatch,
        context,
      ),
    );
}

function splitTrailingProperPart(rawSubQuery: string): {
  baseQuery: string;
  partMatch: { label: string; suffixes: readonly string[] };
} | null {
  const trimmed = rawSubQuery.trim();
  const postCommMatch = /^(.+?)\s+(post[\s-]?communion)$/i.exec(trimmed);
  if (postCommMatch) {
    return {
      baseQuery: postCommMatch[1].trim(),
      partMatch: MISSAL_PROPER_PART_QUALIFIERS[0],
    };
  }
  const spaceIdx = trimmed.lastIndexOf(" ");
  if (spaceIdx <= 0) {
    return null;
  }
  const baseQuery = trimmed.slice(0, spaceIdx).trim();
  const tail = trimmed.slice(spaceIdx + 1).trim();
  if (!baseQuery || !tail) {
    return null;
  }
  for (const qualifier of MISSAL_PROPER_PART_QUALIFIERS) {
    if (qualifier.pattern.test(tail)) {
      return { baseQuery, partMatch: qualifier };
    }
  }
  return null;
}

function pushUniqueMissalCandidates(
  out: JumpCandidate[],
  seen: Set<string>,
  candidates: readonly JumpCandidate[],
): void {
  for (const cand of candidates) {
    if (seen.has(cand.nodeId)) {
      continue;
    }
    seen.add(cand.nodeId);
    out.push(cand);
    if (out.length >= MAX_MISSAL_CANDIDATES) {
      return;
    }
  }
}

export function resolveMissalJump(
  query: string,
  context?: MissalJumpContext,
): JumpCandidate[] {
  const trimmed = query.trim().replace(/\s+/g, " ");
  if (!trimmed) {
    return [];
  }

  const toc = context?.missalToc;
  const routes = context?.missalRoutes;
  const workTitle = toc?.work_title ?? ROMAN_MISSAL_DEFAULT_TITLE;

  // 1. Direct canonical roman-missal:<local_id>
  const canonical = splitCanonicalNodeId(trimmed);
  if (canonical && canonical.work === ROMAN_MISSAL_WORK) {
    const { canonicalId, localId } = canonical;
    if (routes) {
      if (!Object.prototype.hasOwnProperty.call(routes.nodes, canonicalId)) {
        return [];
      }
      const chunkId = routes.nodes[canonicalId];
      const sec = toc?.sections.find((s) => s.chunk_id === chunkId);
      const partLabel = formatMissalLocalPartLabel(localId, chunkId);
      const label = sec
        ? `${cleanMissalMassTitle(sec)}${partLabel && partLabel !== localId ? `: ${partLabel}` : ""}`
        : `Roman Missal: ${localId}`;
      const secondaryParts: string[] = ["Roman Missal"];
      const formattedDate = formatMissalFeastDate(sec?.feast_date);
      if (formattedDate) {
        secondaryParts.push(formattedDate);
      }
      if (sec?.latin_incipit) {
        secondaryParts.push(sec.latin_incipit);
      }
      return [makeMissalCandidate(canonicalId, label, secondaryParts, workTitle, true)];
    }

    if (toc) {
      const exactSec = toc.sections.find((s) => s.first_node_id === canonicalId);
      if (exactSec) {
        return [buildMissalSectionCandidate(exactSec, workTitle, true, undefined, context)];
      }
      const parentSec = toc.sections.find((s) =>
        localId.startsWith(`${s.chunk_id}.`),
      );
      if (parentSec) {
        const partLabel = formatMissalLocalPartLabel(localId, parentSec.chunk_id);
        return [
          makeMissalCandidate(
            canonicalId,
            `${cleanMissalMassTitle(parentSec)}: ${partLabel}`,
            ["Roman Missal", formatMissalFeastDate(parentSec.feast_date) ?? ""],
            workTitle,
            true,
          ),
        ];
      }
    }
    return [];
  }

  // 2. Ordinary of the Mass queries ("Ordo Canon", "Ordo Missae", "Ordinary Kyrie", "Ordo")
  const ordoMatch = ORDO_PREFIX_RE.exec(trimmed);
  if (ordoMatch) {
    const rest = (ordoMatch[1] ?? "").trim();
    const out: JumpCandidate[] = [];
    const seen = new Set<string>();

    if (!rest) {
      if (toc) {
        const ordoSections = toc.sections
          .filter((sec) => sec.division === "ordo")
          .slice(0, MAX_MISSAL_CANDIDATES);
        for (const sec of ordoSections) {
          pushUniqueMissalCandidates(out, seen, [
            buildMissalSectionCandidate(sec, workTitle, true, undefined, context),
          ]);
        }
      }
      if (out.length === 0) {
        const canonFallback = resolveNamedMissalTarget(
          ORDO_SUBSECTION_TARGETS.find((t) => t.chunkId === "ordo.canon")!,
          context,
        );
        if (canonFallback) {
          out.push(canonFallback);
        }
      }
      return out;
    }

    const normRest = normalizeMissalPhrase(rest);
    const namedMatches = matchNamedMissalTargets(normRest, ORDO_SUBSECTION_TARGETS, true);
    for (const target of namedMatches) {
      const cand = resolveNamedMissalTarget(target, context);
      if (cand) {
        pushUniqueMissalCandidates(out, seen, [cand]);
      }
    }
    if (toc) {
      pushUniqueMissalCandidates(
        out,
        seen,
        searchMissalSections(rest, toc, context, undefined, "ordo"),
      );
    }
    return out;
  }

  // 3. Unprefixed famous liturgical sequences / Canon of the Mass
  const normFull = normalizeMissalPhrase(trimmed);
  const directSequenceMatch = MISSAL_NAMED_ALIASES.filter((target) =>
    target.phrases.includes(normFull),
  );
  if (directSequenceMatch.length > 0) {
    const out: JumpCandidate[] = [];
    const seen = new Set<string>();
    for (const target of directSequenceMatch) {
      const cand = resolveNamedMissalTarget(target, context);
      if (cand) {
        pushUniqueMissalCandidates(out, seen, [cand]);
      }
    }
    return out;
  }
  if (normFull === "ordinary of the mass" || normFull === "canon of the mass") {
    const target = ORDO_SUBSECTION_TARGETS.find((t) => t.chunkId === "ordo.canon");
    const cand = target ? resolveNamedMissalTarget(target, context) : null;
    return cand ? [cand] : [];
  }

  // 4. Bare "Missal" / "Roman Missal"
  if (MISSAL_BARE_RE.test(trimmed)) {
    if (!toc) {
      return [];
    }
    const out: JumpCandidate[] = [];
    const seen = new Set<string>();
    for (const chunkId of MISSAL_OVERVIEW_CHUNKS) {
      const sec = toc.sections.find((s) => s.chunk_id === chunkId);
      if (sec) {
        pushUniqueMissalCandidates(out, seen, [
          buildMissalSectionCandidate(sec, workTitle, false, undefined, context),
        ]);
      }
    }
    if (out.length === 0) {
      for (const sec of toc.sections.slice(0, MAX_MISSAL_CANDIDATES)) {
        pushUniqueMissalCandidates(out, seen, [
          buildMissalSectionCandidate(sec, workTitle, false, undefined, context),
        ]);
      }
    }
    return out;
  }

  // 5. Prefixed Missal queries ("Missal Easter Sunday", "Missal Aug 15", "Mass of the Assumption", "Feast of Corpus Christi")
  const prefixMatch = MISSAL_PREFIX_RE.exec(trimmed);
  if (!prefixMatch) {
    return [];
  }
  const subQuery = prefixMatch[1].trim();
  if (!subQuery) {
    return [];
  }

  const out: JumpCandidate[] = [];
  const seen = new Set<string>();
  const normSub = normalizeMissalPhrase(subQuery);

  // Check named sequences & Ordo subsections first (e.g., "Missal Dies irae", "Missal Last Gospel")
  const seqMatches = matchNamedMissalTargets(normSub, MISSAL_NAMED_ALIASES, true);
  for (const target of seqMatches) {
    const cand = resolveNamedMissalTarget(target, context);
    if (cand) {
      pushUniqueMissalCandidates(out, seen, [cand]);
    }
  }
  const fixedTemporalMatches = matchNamedMissalTargets(
    normSub,
    MISSAL_FIXED_TEMPORAL_ALIASES,
    false,
  );
  for (const target of fixedTemporalMatches) {
    const cand = resolveNamedMissalTarget(target, context);
    if (cand) {
      pushUniqueMissalCandidates(out, seen, [cand]);
    }
  }
  const ordoNamed = matchNamedMissalTargets(normSub, ORDO_SUBSECTION_TARGETS, false);
  for (const target of ordoNamed) {
    const cand = resolveNamedMissalTarget(target, context);
    if (cand) {
      pushUniqueMissalCandidates(out, seen, [cand]);
    }
  }

  if (toc) {
    const partSplit = splitTrailingProperPart(subQuery);
    if (partSplit) {
      const withPart = searchMissalSections(
        partSplit.baseQuery,
        toc,
        context,
        partSplit.partMatch,
      );
      if (withPart.length > 0) {
        pushUniqueMissalCandidates(out, seen, withPart);
      }
    }
    pushUniqueMissalCandidates(
      out,
      seen,
      searchMissalSections(subQuery, toc, context),
    );
  }

  return out;
}

export function resolveCitationJump(
  query: string,
  versification: VersificationBundleData | null,
  options: {
    schemeMode?: JumpSchemeMode;
    catechismContext?: CatechismJumpContext;
    missalContext?: MissalJumpContext;
  } = {},
): JumpCandidate[] {
  const catechismHits = resolveCatechismJump(query, options.catechismContext);
  const missalHits = resolveMissalJump(query, options.missalContext);
  const scriptureHits = versification
    ? resolveScriptureJump(query, versification, options.schemeMode ?? "auto")
    : [];

  const seen = new Set<string>();
  const combined: JumpCandidate[] = [];
  for (const hit of [...catechismHits, ...missalHits, ...scriptureHits]) {
    if (seen.has(hit.id)) {
      continue;
    }
    seen.add(hit.id);
    combined.push(hit);
  }
  return combined;
}

function needsMissalContext(query: string): boolean {
  const trimmed = query.trim().replace(/\s+/g, " ");
  if (!trimmed) {
    return false;
  }
  if (trimmed.toLowerCase().startsWith(`${ROMAN_MISSAL_WORK}:`)) {
    return true;
  }
  if (
    MISSAL_BARE_RE.test(trimmed) ||
    MISSAL_PREFIX_RE.test(trimmed) ||
    ORDO_PREFIX_RE.test(trimmed)
  ) {
    return true;
  }
  const norm = normalizeMissalPhrase(trimmed);
  if (norm === "ordinary of the mass" || norm === "canon of the mass") {
    return true;
  }
  return MISSAL_NAMED_ALIASES.some((target) => target.phrases.includes(norm));
}

function needsBaltimoreContext(query: string): boolean {
  const trimmed = query.trim();
  return (
    BALTIMORE_QUESTION_RE.test(trimmed) ||
    BALTIMORE_LESSON_Q_RE.test(trimmed) ||
    BALTIMORE_LESSON_INTRO_RE.test(trimmed) ||
    BALTIMORE_PRAYER_RE.test(trimmed) ||
    BARE_INT_RE.test(trimmed) ||
    trimmed.toLowerCase().startsWith("baltimore-catechism:")
  );
}

function needsTrentContext(query: string): boolean {
  const trimmed = query.trim();
  return (
    TRENT_QUERY_RE.test(trimmed) ||
    trimmed.toLowerCase().startsWith("catechism-of-trent:")
  );
}

function needsCccContext(query: string): boolean {
  const trimmed = query.trim();
  return (
    CCC_QUERY_RE.test(trimmed) ||
    BARE_INT_RE.test(trimmed) ||
    trimmed.toLowerCase().startsWith("catechism-ccc:")
  );
}

async function safeFetchOptional<T>(promise: Promise<T>): Promise<T | null> {
  try {
    return await promise;
  } catch {
    return null;
  }
}

export async function resolveCitationJumpWithClient(
  query: string,
  client: StaticDataClient,
  schemeMode: JumpSchemeMode = "auto",
): Promise<JumpCandidate[]> {
  const trimmed = query.trim();
  if (!trimmed) {
    return [];
  }

  const wantMissal = needsMissalContext(trimmed);
  const [
    versification,
    baltimoreRoutes,
    baltimoreToc,
    trentRoutes,
    cccRoutes,
    missalToc,
    missalRoutes,
  ] = await Promise.all([
    safeFetchOptional(client.getVersification()),
    needsBaltimoreContext(trimmed)
      ? safeFetchOptional(client.getWorkMapRoutes("baltimore-catechism"))
      : Promise.resolve(null),
    needsBaltimoreContext(trimmed)
      ? safeFetchOptional(client.getWorkToc("baltimore-catechism"))
      : Promise.resolve(null),
    needsTrentContext(trimmed)
      ? safeFetchOptional(client.getWorkMapRoutes("catechism-of-trent"))
      : Promise.resolve(null),
    needsCccContext(trimmed)
      ? safeFetchOptional(client.getWorkMapRoutes("catechism-ccc"))
      : Promise.resolve(null),
    wantMissal
      ? safeFetchOptional(client.getWorkToc(ROMAN_MISSAL_WORK))
      : Promise.resolve(null),
    wantMissal
      ? safeFetchOptional(client.getWorkMapRoutes(ROMAN_MISSAL_WORK))
      : Promise.resolve(null),
  ]);

  const context: CatechismJumpContext = {
    baltimoreRoutes,
    baltimoreToc:
      baltimoreToc && "sections" in baltimoreToc ? baltimoreToc : null,
    trentRoutes,
    cccRoutes,
  };

  const missalContext: MissalJumpContext = {
    missalToc: missalToc && "sections" in missalToc ? missalToc : null,
    missalRoutes,
  };

  return resolveCitationJump(trimmed, versification, {
    schemeMode,
    catechismContext: context,
    missalContext,
  });
}
