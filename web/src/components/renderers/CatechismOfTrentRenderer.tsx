import { Fragment } from "react";
import type { CatechismOfTrentChunkData } from "../../types/corpus";
import { RichText } from "../RichText";
import {
  CitationChipList,
  ExpandableNotes,
  NodeLinkBadge,
  type NodeRendererContextProps,
} from "./RendererShared";

export interface CatechismOfTrentRendererProps
  extends NodeRendererContextProps {
  chunk: CatechismOfTrentChunkData;
  setFocusedElement: (el: HTMLDivElement | null) => void;
}

export function CatechismOfTrentRenderer({
  chunk,
  cardIndex,
  focusNodeId,
  activeLinksNodeId,
  setFocusedElement,
  onFocusNode,
  onOpenAfterCard,
  onInspectLinks,
}: CatechismOfTrentRendererProps) {
  let lastSectionTitle: string | undefined;

  return (
    <div className="renderer-catechism-of-trent">
      <div className="trent-chapter-head">
        <p className="trent-chapter-head__part">{chunk.part_title}</p>
        <h3 className="trent-chapter-head__title">
          {chunk.part === 0
            ? chunk.chapter_title
            : `Chapter ${chunk.chapter}: ${chunk.chapter_title}`}
        </h3>
        {chunk.chapter_quote && (
          <blockquote className="trent-chapter-quote">
            <RichText text={chunk.chapter_quote} />
          </blockquote>
        )}
      </div>

      {chunk.nodes.map((node) => {
        const focused = node.id === focusNodeId;
        const showSectionDivider =
          Boolean(node.section_title) &&
          node.section_title !== lastSectionTitle;
        if (node.section_title) {
          lastSectionTitle = node.section_title;
        }

        return (
          <Fragment key={node.id}>
            {showSectionDivider && (
              <h4 className="section-divider-heading">{node.section_title}</h4>
            )}

            <div
              ref={focused ? setFocusedElement : undefined}
              data-node-id={node.id}
              className={`study-node trent-node ${
                focused ? "study-node--focused" : ""
              }`}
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
                  <span className="work-tag work-tag--subtle">
                    Paragraph {node.paragraph}
                  </span>
                </div>

                <NodeLinkBadge
                  nodeId={node.id}
                  nodeLabel={node.label}
                  outgoingCount={node.outgoing_count}
                  backlinkCount={node.backlink_count}
                  isSelected={activeLinksNodeId === node.id}
                  onInspectLinks={onInspectLinks}
                />
              </div>

              <p className="study-node__prose trent-node__prose">
                <RichText text={node.text} />
              </p>

              <ExpandableNotes
                title="McHugh & Callan Footnote (1923)"
                items={node.footnotes}
                defaultOpen={focused}
                variant="trent"
              />

              <CitationChipList
                citations={node.citations}
                cardIndex={cardIndex}
                onOpenAfterCard={onOpenAfterCard}
              />
            </div>
          </Fragment>
        );
      })}
    </div>
  );
}
