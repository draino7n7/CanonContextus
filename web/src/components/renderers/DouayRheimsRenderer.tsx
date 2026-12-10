import type { ChapterChunkData } from "../../types/corpus";
import { RichText } from "../RichText";
import {
  CitationChipList,
  ExpandableNotes,
  NodeLinkBadge,
  type NodeRendererContextProps,
} from "./RendererShared";

export interface DouayRheimsRendererProps extends NodeRendererContextProps {
  chunk: ChapterChunkData;
  setFocusedElement: (el: HTMLDivElement | null) => void;
}

export function DouayRheimsRenderer({
  chunk,
  cardIndex,
  focusNodeId,
  activeLinksNodeId,
  setFocusedElement,
  onFocusNode,
  onOpenAfterCard,
  onInspectLinks,
}: DouayRheimsRendererProps) {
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
