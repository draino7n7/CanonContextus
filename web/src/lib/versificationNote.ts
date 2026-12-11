import type { ChapterChunkData, DouayRheimsVerseNode } from "../types/corpus";

interface VerseMappingRun {
  kind: "identical" | "mapped" | "range_span" | "superscription";
  vStart: number;
  vEnd: number;
  mChapter: number | string;
  mStart: number;
  mEnd: number;
  note?: string;
}

function formatVerseNumberSpan(start: number, end: number): string {
  return start === end ? `v. ${start}` : `vv. ${start}-${end}`;
}

function formatRangeNumbers(start: number, end: number): string {
  return start === end ? String(start) : `${start}-${end}`;
}

function formatChapterLabel(chapter: number | string): string {
  return chapter === "P" ? "Prologue" : String(chapter);
}

function formatChapterList(
  bookTitle: string,
  chapters: ReadonlyArray<number | string>,
): string {
  const formatted = chapters.map((ch) => formatChapterLabel(ch));
  if (formatted.length === 0) {
    return bookTitle;
  }
  if (formatted.length === 1) {
    return `${bookTitle} ${formatted[0]}`;
  }
  if (formatted.length === 2) {
    return `${bookTitle} ${formatted[0]} and ${formatted[1]}`;
  }
  return `${bookTitle} ${formatted.slice(0, -1).join(", ")}, and ${formatted[formatted.length - 1]}`;
}

function joinClauses(clauses: readonly string[]): string {
  if (clauses.length === 0) {
    return "";
  }
  if (clauses.length === 1) {
    return clauses[0];
  }
  if (clauses.length === 2) {
    return `${clauses[0]}, and ${clauses[1]}`;
  }
  return `${clauses.slice(0, -1).join("; ")}; and ${clauses[clauses.length - 1]}`;
}

function buildMappingRuns(
  chunk: ChapterChunkData,
  nodes: readonly DouayRheimsVerseNode[],
): VerseMappingRun[] {
  const defaultChapter: number | string =
    chunk.chapter === "P"
      ? "P"
      : Number.isNaN(Number(chunk.chapter))
        ? chunk.chapter
        : Number(chunk.chapter);

  const runs: VerseMappingRun[] = [];

  for (const node of nodes) {
    const v = node.verse_number;
    const mRef = node.modern_ref;

    let entry: VerseMappingRun;
    if (!mRef) {
      entry = {
        kind: "identical",
        vStart: v,
        vEnd: v,
        mChapter: defaultChapter,
        mStart: v,
        mEnd: v,
      };
    } else if (mRef.is_superscription) {
      entry = {
        kind: "superscription",
        vStart: v,
        vEnd: v,
        mChapter: mRef.chapter,
        mStart: mRef.verse,
        mEnd: mRef.verse,
        note: mRef.note,
      };
    } else {
      const mEnd = mRef.verse_end ?? mRef.verse;
      if (mEnd > mRef.verse) {
        entry = {
          kind: "range_span",
          vStart: v,
          vEnd: v,
          mChapter: mRef.chapter,
          mStart: mRef.verse,
          mEnd,
          note: mRef.note,
        };
      } else {
        const sameCoord = mRef.chapter === defaultChapter && mRef.verse === v;
        entry = {
          kind: sameCoord ? "identical" : "mapped",
          vStart: v,
          vEnd: v,
          mChapter: mRef.chapter,
          mStart: mRef.verse,
          mEnd: mRef.verse,
          note: mRef.note,
        };
      }
    }

    const prev = runs[runs.length - 1];
    if (
      prev &&
      (prev.kind === "identical" || prev.kind === "mapped") &&
      entry.kind === prev.kind &&
      entry.vStart === prev.vEnd + 1 &&
      entry.mChapter === prev.mChapter &&
      entry.mStart === prev.mEnd + 1
    ) {
      prev.vEnd = entry.vEnd;
      prev.mEnd = entry.mEnd;
    } else {
      runs.push(entry);
    }
  }

  return runs;
}

/**
 * Synthesize a clear, human-readable end-of-chapter Versification Note
 * whenever the 1899 Douay-Rheims (Vulgate) book title, chapter number, or
 * verse numbering differs from modern Catholic/Hebrew Bibles.
 */
export function synthesizeVersificationNote(
  chunk: ChapterChunkData,
): string | null {
  const { versification, book, chapter, nodes } = chunk;
  const { title_differs, chapter_differs, has_verse_differences } =
    versification;

  if (!title_differs && !chapter_differs && !has_verse_differences) {
    return null;
  }

  const isPsalms = book.osis === "Ps";
  const vulgateBookName = isPsalms ? "Psalm" : versification.vulgate_title;
  const modernBookName = isPsalms ? "Psalm" : versification.modern_title;
  const chDisplay = formatChapterLabel(chapter);
  const vulgateChapterName = `${vulgateBookName} ${chDisplay}`;

  if (chapter === "P") {
    if (title_differs) {
      return `In modern Bibles, 1899 Douay-Rheims ${vulgateChapterName} corresponds to the ${versification.modern_title} Prologue.`;
    }
    return `In modern Bibles, ${vulgateChapterName} uses Prologue verse divisions that differ from modern editions.`;
  }

  if (nodes.length === 0) {
    const modernTarget = formatChapterList(
      modernBookName,
      versification.modern_chapters,
    );
    return `In modern Bibles, 1899 Douay-Rheims ${vulgateChapterName} corresponds to ${modernTarget}.`;
  }

  const runs = buildMappingRuns(chunk, nodes);

  // Determine the distinct modern chapters actually referenced across nodes,
  // falling back to versification.modern_chapters.
  const observedChapters: Array<number | string> = [];
  for (const run of runs) {
    if (!observedChapters.includes(run.mChapter)) {
      observedChapters.push(run.mChapter);
    }
  }
  const modernChapterList =
    observedChapters.length > 0
      ? observedChapters
      : versification.modern_chapters;
  const modernTarget = formatChapterList(modernBookName, modernChapterList);

  // Case 1: Only the book title differs (every verse shares identical chapter & verse number).
  if (
    runs.length === 1 &&
    runs[0].kind === "identical" &&
    title_differs &&
    !chapter_differs
  ) {
    const span = formatVerseNumberSpan(runs[0].vStart, runs[0].vEnd);
    return `In modern Bibles, 1899 Douay-Rheims ${vulgateChapterName} corresponds to ${modernTarget} (chapter and verse numbers match, ${span}).`;
  }

  // Case 2: Whole chapter maps cleanly in one contiguous block (for example, Psalm 22 -> Psalm 23, Malachias 4 -> Malachi 3:19-24).
  if (runs.length === 1 && runs[0].kind === "mapped") {
    const only = runs[0];
    const vSpan = formatVerseNumberSpan(only.vStart, only.vEnd);
    const verb = only.vStart === only.vEnd ? "corresponds" : "correspond";
    const mSpan = `${modernBookName} ${formatChapterLabel(only.mChapter)}:${formatRangeNumbers(only.mStart, only.mEnd)}`;
    return `In modern Bibles, 1899 Douay-Rheims ${vulgateChapterName} corresponds to ${modernTarget} (${vSpan} ${verb} to Modern ${mSpan}).`;
  }

  // Case 3: Mixed runs (superscriptions, split/merged verses, partial-chapter shifts, or multi-chapter Psalms).
  const clauses: string[] = [];
  for (let i = 0; i < runs.length; i += 1) {
    const run = runs[i];
    const prev = i > 0 ? runs[i - 1] : null;
    const vSpan = formatVerseNumberSpan(run.vStart, run.vEnd);
    const mChLabel = formatChapterLabel(run.mChapter);
    const mRefText = `Modern ${modernBookName} ${mChLabel}:${formatRangeNumbers(run.mStart, run.mEnd)}`;

    if (run.kind === "superscription") {
      clauses.push(
        `${vSpan} is the ${modernBookName} ${mChLabel} superscription (unnumbered title in modern Bibles)`,
      );
    } else if (run.kind === "identical") {
      const matchVerb = run.vStart === run.vEnd ? "matches" : "match";
      if (!title_differs && !chapter_differs) {
        clauses.push(`${vSpan} ${matchVerb} modern numbering`);
      } else {
        clauses.push(`${vSpan} ${matchVerb} ${mRefText}`);
      }
    } else if (run.kind === "range_span") {
      const hasSuperscriptionNote = Boolean(
        run.note && run.note.toLowerCase().includes("superscription"),
      );
      if (hasSuperscriptionNote) {
        clauses.push(
          `${vSpan} spans ${mRefText} (where Modern ${mChLabel}:${run.mStart} is the superscription)`,
        );
      } else {
        clauses.push(`${vSpan} spans ${mRefText}`);
      }
    } else {
      const sharesPrevModernVerse =
        prev &&
        (prev.kind === "identical" || prev.kind === "mapped") &&
        prev.mChapter === run.mChapter &&
        prev.mEnd === run.mStart;
      const verb = run.vStart === run.vEnd ? "corresponds" : "correspond";
      if (sharesPrevModernVerse && prev) {
        clauses.push(
          `${vSpan} ${verb} to ${mRefText} (v. ${prev.vEnd} and v. ${run.vStart} both correspond to Modern ${modernBookName} ${mChLabel}:${run.mStart})`,
        );
      } else {
        clauses.push(`${vSpan} ${verb} to ${mRefText}`);
      }
    }
  }

  const prefix =
    title_differs || chapter_differs
      ? `In modern Bibles, 1899 Douay-Rheims ${vulgateChapterName} corresponds to ${modernTarget}: `
      : `In modern Bibles, ${vulgateChapterName} differs in verse numbering: `;

  return `${prefix}${joinClauses(clauses)}.`;
}
