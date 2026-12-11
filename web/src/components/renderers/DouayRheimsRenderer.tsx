import { Fragment } from "react";
import { DEFAULT_READER_SETTINGS } from "../../lib/readerSettings";
import { synthesizeVersificationNote } from "../../lib/versificationNote";
import type {
  ChapterChunkData,
  DouayRheimsVerseNode,
} from "../../types/corpus";
import { RichText } from "../RichText";
import {
  CitationChipList,
  ExpandableNotes,
  NodeLinkBadge,
  ReadEndnotesSection,
  type NodeRendererContextProps,
  type ReadEndnoteEntry,
} from "./RendererShared";

export interface DouayRheimsRendererProps extends NodeRendererContextProps {
  chunk: ChapterChunkData;
  setFocusedElement: (el: HTMLElement | null) => void;
}

type DouayRheimsReadBlock =
  | { kind: "prose"; paragraphs: DouayRheimsVerseNode[][] }
  | { kind: "poetry"; stanzas: DouayRheimsVerseNode[][] };

export function groupDouayRheimsReadBlocks(
  nodes: readonly DouayRheimsVerseNode[],
): DouayRheimsReadBlock[] {
  const hasExplicitParagraphMarkers = nodes.some(
    (node) => !node.poetry && node.paragraph_start === true,
  );
  const blocks: DouayRheimsReadBlock[] = [];

  for (const node of nodes) {
    if (node.poetry === true) {
      const lastBlock = blocks[blocks.length - 1];
      if (!lastBlock || lastBlock.kind !== "poetry") {
        blocks.push({ kind: "poetry", stanzas: [[node]] });
      } else if (node.stanza_start === true) {
        lastBlock.stanzas.push([node]);
      } else {
        lastBlock.stanzas[lastBlock.stanzas.length - 1].push(node);
      }
      continue;
    }

    const lastBlock = blocks[blocks.length - 1];
    if (!lastBlock || lastBlock.kind !== "prose") {
      blocks.push({ kind: "prose", paragraphs: [[node]] });
      continue;
    }

    const currentParagraph =
      lastBlock.paragraphs[lastBlock.paragraphs.length - 1];
    if (hasExplicitParagraphMarkers) {
      if (node.paragraph_start === true) {
        lastBlock.paragraphs.push([node]);
      } else {
        currentParagraph.push(node);
      }
      continue;
    }

    // Graceful fallback when loading an un-rebuilt fixture without paragraph_start flags.
    const prevText =
      currentParagraph[currentParagraph.length - 1]?.text.trim() ?? "";
    const endsSentence = /[.!?]["”'\u201D]?$/.test(prevText);
    if (
      (currentParagraph.length >= 5 && endsSentence) ||
      currentParagraph.length >= 8
    ) {
      lastBlock.paragraphs.push([node]);
    } else {
      currentParagraph.push(node);
    }
  }

  return blocks;
}

function DouayRheimsReadView({
  chunk,
  focusNodeId,
  readerSettings = DEFAULT_READER_SETTINGS,
  setFocusedElement,
}: Pick<
  DouayRheimsRendererProps,
  "chunk" | "focusNodeId" | "readerSettings" | "setFocusedElement"
>) {
  const blocks = groupDouayRheimsReadBlocks(chunk.nodes);
  const firstNodeId = chunk.nodes[0]?.id;
  const versificationNote = synthesizeVersificationNote(chunk);
  const footnoteEntries: ReadEndnoteEntry[] = chunk.nodes
    .filter((node) => node.footnotes && node.footnotes.length > 0)
    .map((node) => ({
      nodeId: node.id,
      refLabel: `v. ${node.verse}`,
      items: node.footnotes ?? [],
    }));

  return (
    <div className="read-flow read-flow--douay-rheims">
      {blocks.map((block, blockIdx) => {
        if (block.kind === "poetry") {
          return (
            <div
              key={`poetry-${blockIdx}`}
              className="read-poetry"
              aria-label="Poetic Passage"
            >
              {block.stanzas.map((stanza, stanzaIdx) => (
                <div
                  key={stanza[0]?.id ?? `stanza-${stanzaIdx}`}
                  className="read-poetry__stanza"
                >
                  {stanza.map((node) => {
                    const isTargeted = node.id === focusNodeId;
                    const isGentleHighlight =
                      isTargeted &&
                      (node.id !== firstNodeId || node.verse_number > 1);
                    const isSuperscription = Boolean(
                      node.modern_ref?.is_superscription,
                    );

                    return (
                      <p
                        key={node.id}
                        ref={isTargeted ? setFocusedElement : undefined}
                        data-node-id={node.id}
                        className={`${
                          isSuperscription
                            ? "read-poetry__superscription"
                            : "read-poetry__line"
                        } ${isGentleHighlight ? "read-verse--focused" : ""}`}
                        aria-current={isTargeted ? "location" : undefined}
                      >
                        {readerSettings.showNumbers && (
                          <>
                            <sup className="read-verse-num">{node.verse}</sup>{" "}
                          </>
                        )}
                        <RichText text={node.text} />
                      </p>
                    );
                  })}
                </div>
              ))}
            </div>
          );
        }

        return (
          <div key={`prose-${blockIdx}`} className="read-dr-prose">
            {block.paragraphs.map((paragraph, paraIdx) => (
              <p
                key={paragraph[0]?.id ?? `para-${paraIdx}`}
                className="read-prose__para"
              >
                {paragraph.map((node, verseIdx) => {
                  const isTargeted = node.id === focusNodeId;
                  const isGentleHighlight =
                    isTargeted &&
                    (node.id !== firstNodeId || node.verse_number > 1);

                  return (
                    <Fragment key={node.id}>
                      {verseIdx > 0 && " "}
                      <span
                        ref={isTargeted ? setFocusedElement : undefined}
                        data-node-id={node.id}
                        className={`read-verse ${
                          isGentleHighlight ? "read-verse--focused" : ""
                        }`}
                        aria-current={isTargeted ? "location" : undefined}
                      >
                        {readerSettings.showNumbers && (
                          <>
                            <sup className="read-verse-num">{node.verse}</sup>{" "}
                          </>
                        )}
                        <RichText text={node.text} />
                      </span>
                    </Fragment>
                  );
                })}
              </p>
            ))}
          </div>
        );
      })}

      <ReadEndnotesSection
        versificationNote={versificationNote}
        footnotesHeading="Challoner Footnotes"
        footnotes={footnoteEntries}
        showFootnotes={readerSettings.showFootnotes}
      />
    </div>
  );
}

export function DouayRheimsRenderer({
  chunk,
  cardIndex,
  focusNodeId,
  activeLinksNodeId,
  mode = "study",
  readerSettings = DEFAULT_READER_SETTINGS,
  setFocusedElement,
  onFocusNode,
  onOpenAfterCard,
  onInspectLinks,
}: DouayRheimsRendererProps) {
  if (mode === "read") {
    return (
      <DouayRheimsReadView
        chunk={chunk}
        focusNodeId={focusNodeId}
        readerSettings={readerSettings}
        setFocusedElement={setFocusedElement}
      />
    );
  }
  const { versification, book } = chunk;
  const chapterBacklinks = chunk.chapter_backlink_count ?? 0;
  const showVersificationDiff =
    versification.title_differs || versification.chapter_differs;
  const modernChapterList = versification.modern_chapters
    .map((ch) => (ch === "P" ? "Prologue" : String(ch)))
    .join(", ");

  const hasChapterTags =
    showVersificationDiff || book.deuterocanonical || chunk.chapter === "P";
  const showBanner = hasChapterTags || chapterBacklinks > 0;

  return (
    <div className="renderer-douay-rheims">
      {showBanner && (
        <div className="dr-chapter-banner">
          <div className="dr-chapter-banner__tags">
            {showVersificationDiff && (
              <span className="versification-pill">
                Modern equivalent: {versification.modern_title}{" "}
                {modernChapterList}
              </span>
            )}
            {book.deuterocanonical && (
              <span className="work-tag">Deuterocanonical</span>
            )}
            {chunk.chapter === "P" && (
              <span className="work-tag">Prologue</span>
            )}
            {!hasChapterTags && chapterBacklinks > 0 && (
              <span className="work-tag work-tag--subtle">
                Chapter Connections
              </span>
            )}
          </div>
          {chapterBacklinks > 0 && (
            <button
              type="button"
              className={`chapter-backlink-trigger ${
                activeLinksNodeId === chunk.node_id
                  ? "chapter-backlink-trigger--active"
                  : ""
              }`}
              aria-expanded={activeLinksNodeId === chunk.node_id}
              onClick={(event) => {
                event.stopPropagation();
                onInspectLinks(chunk.node_id, chunk.dual_label ?? chunk.title);
              }}
            >
              Chapter Cited By ({chapterBacklinks})
            </button>
          )}
        </div>
      )}

      <div className="dr-verse-list">
        {chunk.nodes.map((node) => {
          const focused = node.id === focusNodeId;
          const isSuperscription = Boolean(node.modern_ref?.is_superscription);
          const dualDisplay =
            node.dual_label ??
            (node.modern_ref ? `Modern ${node.modern_ref.label}` : undefined);

          return (
            <div
              key={node.id}
              ref={focused ? setFocusedElement : undefined}
              data-node-id={node.id}
              className={`study-node dr-verse ${
                focused ? "study-node--focused" : ""
              } ${isSuperscription ? "dr-verse--superscription" : ""}`}
              aria-current={focused ? "location" : undefined}
            >
              <div className="study-node__header">
                <div className="study-node__identity">
                  <button
                    type="button"
                    className="study-node__focus-btn"
                    onClick={(event) => {
                      event.stopPropagation();
                      onFocusNode(node.id);
                    }}
                  >
                    {node.label}
                  </button>
                  {dualDisplay && (
                    <span
                      className="study-node__dual"
                      title={node.modern_ref?.note}
                    >
                      {dualDisplay}
                    </span>
                  )}
                  {isSuperscription && (
                    <span className="work-tag work-tag--subtle">
                      Title / Superscription
                    </span>
                  )}
                </div>

                <NodeLinkBadge
                  nodeId={node.id}
                  nodeLabel={node.dual_label ?? node.label}
                  outgoingCount={node.outgoing_count}
                  backlinkCount={node.backlink_count}
                  isSelected={activeLinksNodeId === node.id}
                  onInspectLinks={onInspectLinks}
                />
              </div>

              <p className="study-node__prose dr-verse__text">
                <RichText text={node.text} />
              </p>

              <ExpandableNotes
                title="Challoner Footnote"
                items={node.footnotes}
                defaultOpen={focused}
                variant="challoner"
              />

              <CitationChipList
                citations={node.citations}
                cardIndex={cardIndex}
                onOpenAfterCard={onOpenAfterCard}
                heading={
                  node.footnotes && node.footnotes.length > 0
                    ? "Footnote Citations:"
                    : undefined
                }
              />
            </div>
          );
        })}
      </div>
    </div>
  );
}
