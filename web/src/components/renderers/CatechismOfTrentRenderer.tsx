import { Fragment } from "react";
import { DEFAULT_READER_SETTINGS } from "../../lib/readerSettings";
import type { CatechismOfTrentChunkData } from "../../types/corpus";
import { RichText } from "../RichText";
import {
  CitationChipList,
  ExpandableNotes,
  NodeLinkBadge,
  ReadEndnotesSection,
  type NodeRendererContextProps,
  type ReadEndnoteEntry,
} from "./RendererShared";

export interface CatechismOfTrentRendererProps
  extends NodeRendererContextProps {
  chunk: CatechismOfTrentChunkData;
  setFocusedElement: (el: HTMLElement | null) => void;
}

function CatechismOfTrentReadView({
  chunk,
  focusNodeId,
  readerSettings = DEFAULT_READER_SETTINGS,
  setFocusedElement,
}: Pick<
  CatechismOfTrentRendererProps,
  "chunk" | "focusNodeId" | "readerSettings" | "setFocusedElement"
>) {
  let lastSectionTitle: string | undefined;
  const firstNodeId = chunk.nodes[0]?.id;
  const footnoteEntries: ReadEndnoteEntry[] = chunk.nodes
    .filter((node) => node.footnotes && node.footnotes.length > 0)
    .map((node) => ({
      nodeId: node.id,
      refLabel: `Para. ${node.paragraph}`,
      items: node.footnotes ?? [],
    }));

  return (
    <div className="read-flow read-flow--trent">
      <div className="read-trent-head">
        <p className="read-trent-head__part">{chunk.part_title}</p>
        <h2 className="read-trent-head__chapter">
          {chunk.part === 0
            ? chunk.chapter_title
            : `Chapter ${chunk.chapter}: ${chunk.chapter_title}`}
        </h2>
        {chunk.chapter_quote && (
          <blockquote className="read-trent-quote">
            <RichText text={chunk.chapter_quote} />
          </blockquote>
        )}
      </div>

      <div className="read-trent-prose">
        {chunk.nodes.map((node) => {
          const isTargeted = node.id === focusNodeId;
          const isGentleHighlight = isTargeted && node.id !== firstNodeId;
          const showSectionHeading =
            Boolean(node.section_title) &&
            node.section_title !== lastSectionTitle;
          if (node.section_title) {
            lastSectionTitle = node.section_title;
          }

          return (
            <Fragment key={node.id}>
              {showSectionHeading && (
                <h3 className="read-section-heading">{node.section_title}</h3>
              )}
              <p
                ref={isTargeted ? setFocusedElement : undefined}
                data-node-id={node.id}
                className={`read-prose__para read-trent__para ${
                  isGentleHighlight ? "read-verse--focused" : ""
                }`}
                aria-current={isTargeted ? "location" : undefined}
              >
                {readerSettings.showNumbers && (
                  <>
                    <sup className="read-verse-num">{node.paragraph}</sup>{" "}
                  </>
                )}
                <RichText text={node.text} />
              </p>
            </Fragment>
          );
        })}
      </div>

      <ReadEndnotesSection
        footnotesHeading="McHugh & Callan Footnotes (1923)"
        footnotes={footnoteEntries}
        showFootnotes={readerSettings.showFootnotes}
      />
    </div>
  );
}

export function CatechismOfTrentRenderer({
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
}: CatechismOfTrentRendererProps) {
  if (mode === "read") {
    return (
      <CatechismOfTrentReadView
        chunk={chunk}
        focusNodeId={focusNodeId}
        readerSettings={readerSettings}
        setFocusedElement={setFocusedElement}
      />
    );
  }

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
