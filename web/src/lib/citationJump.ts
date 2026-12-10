import type { StaticDataClient } from "../data/client";
import type {
  VersificationBookEntry,
  VersificationBundleData,
  VersificationScheme,
  VersificationSegment,
} from "../types/corpus";
import type {
  CatechismJumpContext,
  JumpCandidate,
  JumpSchemeMode,
} from "../types/search";
import { splitCanonicalNodeId } from "./hashRouter";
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

export function resolveCitationJump(
  query: string,
  versification: VersificationBundleData | null,
  options: {
    schemeMode?: JumpSchemeMode;
    catechismContext?: CatechismJumpContext;
  } = {},
): JumpCandidate[] {
  const catechismHits = resolveCatechismJump(query, options.catechismContext);
  const scriptureHits = versification
    ? resolveScriptureJump(query, versification, options.schemeMode ?? "auto")
    : [];

  const seen = new Set<string>();
  const combined: JumpCandidate[] = [];
  for (const hit of [...catechismHits, ...scriptureHits]) {
    if (seen.has(hit.id)) {
      continue;
    }
    seen.add(hit.id);
    combined.push(hit);
  }
  return combined;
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

  const [versification, baltimoreRoutes, baltimoreToc, trentRoutes, cccRoutes] =
    await Promise.all([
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
    ]);

  const context: CatechismJumpContext = {
    baltimoreRoutes,
    baltimoreToc:
      baltimoreToc && "sections" in baltimoreToc ? baltimoreToc : null,
    trentRoutes,
    cccRoutes,
  };

  return resolveCitationJump(trimmed, versification, {
    schemeMode,
    catechismContext: context,
  });
}
