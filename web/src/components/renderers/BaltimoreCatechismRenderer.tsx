import { Fragment } from "react";
import { DEFAULT_READER_SETTINGS } from "../../lib/readerSettings";
import type {
  BaltimoreCatechismChunkData,
  BaltimoreCatechismNode,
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

export interface BaltimoreCatechismRendererProps
  extends NodeRendererContextProps {
  chunk: BaltimoreCatechismChunkData;
  setFocusedElement: (el: HTMLElement | null) => void;
}

function formatBaltimoreEndnoteRef(node: BaltimoreCatechismNode): string {
  if (node.type === "qa" && node.question_number !== undefined) {
    return `Q. ${node.question_number}`;
  }
  if (node.type === "prayer" && node.prayer_number !== undefined) {
    return `Prayer ${node.prayer_number}`;
  }
  return node.title ?? node.label;
}

function BaltimoreCatechismReadView({
  chunk,
  focusNodeId,
  readerSettings = DEFAULT_READER_SETTINGS,
  setFocusedElement,
}: Pick<
  BaltimoreCatechismRendererProps,
  "chunk" | "focusNodeId" | "readerSettings" | "setFocusedElement"
>) {
  let lastSectionTitle: string | undefined;
  const firstNodeId = chunk.nodes[0]?.id;
  const noteEntries: ReadEndnoteEntry[] = chunk.nodes
    .filter((node) => node.notes && node.notes.length > 0)
    .map((node) => ({
      nodeId: node.id,
      refLabel: formatBaltimoreEndnoteRef(node),
      items: node.notes ?? [],
    }));

  return (
    <div className="read-flow read-flow--baltimore">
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
              <h2 className="read-section-heading">{node.section_title}</h2>
            )}

            {node.type === "prayer" && (
              <div
                ref={isTargeted ? setFocusedElement : undefined}
                data-node-id={node.id}
                className={`read-bc-prayer ${
                  isGentleHighlight ? "read-verse--focused" : ""
                }`}
                aria-current={isTargeted ? "location" : undefined}
              >
                {node.title && (
                  <h3 className="read-bc-prayer__title">
                    {readerSettings.showNumbers &&
                      node.prayer_number !== undefined && (
                        <sup className="read-verse-num">
                          {node.prayer_number}
                        </sup>
                      )}
                    {readerSettings.showNumbers &&
                      node.prayer_number !== undefined &&
                      " "}
                    {node.title}
                  </h3>
                )}
                <p className="read-prose__para read-bc-prayer__text">
                  <RichText text={node.text} />
                </p>
              </div>
            )}

            {node.type === "lesson_intro" && (
              <div
                ref={isTargeted ? setFocusedElement : undefined}
                data-node-id={node.id}
                className={`read-bc-intro ${
                  isGentleHighlight ? "read-verse--focused" : ""
                }`}
                aria-current={isTargeted ? "location" : undefined}
              >
                {node.title && (
                  <h3 className="read-bc-intro__title">{node.title}</h3>
                )}
                <p className="read-prose__para read-bc-intro__text">
                  <RichText text={node.text} />
                </p>
              </div>
            )}

            {node.type === "qa" && (
              <div
                ref={isTargeted ? setFocusedElement : undefined}
                data-node-id={node.id}
                className={`read-bc-qa ${
                  isGentleHighlight ? "read-verse--focused" : ""
                }`}
                aria-current={isTargeted ? "location" : undefined}
              >
                {node.question && (
                  <p className="read-bc-qa__question">
                    <span className="read-bc-qa__marker">
                      {readerSettings.showNumbers &&
                      node.question_number !== undefined
                        ? `Q. ${node.question_number}`
                        : "Q."}
                    </span>{" "}
                    <RichText text={node.question} />
                  </p>
                )}
                <div className="read-bc-qa__answer">
                  <span className="read-bc-qa__marker read-bc-qa__marker--answer">
                    A.
                  </span>
                  <p className="read-prose__para read-bc-qa__answer-text">
                    <RichText text={node.text} />
                  </p>
                </div>
              </div>
            )}
          </Fragment>
        );
      })}

      <ReadEndnotesSection
        footnotesHeading="1891 Kinkead Explanations"
        footnotes={noteEntries}
        showFootnotes={readerSettings.showFootnotes}
      />
    </div>
  );
}

export function BaltimoreCatechismRenderer({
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
}: BaltimoreCatechismRendererProps) {
  if (mode === "read") {
    return (
      <BaltimoreCatechismReadView
        chunk={chunk}
        focusNodeId={focusNodeId}
        readerSettings={readerSettings}
        setFocusedElement={setFocusedElement}
      />
    );
  }

  let lastSectionTitle: string | undefined;

  return (
    <div className="renderer-baltimore-catechism">
      {chunk.question_range && (
        <div className="bc-chunk-meta">
          <span className="work-tag">
            Questions {chunk.question_range[0]} to {chunk.question_range[1]}
          </span>
          <span className="work-tag work-tag--subtle">
            1885 Council Text &amp; 1891 Kinkead Notes
          </span>
        </div>
      )}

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
              <h3 className="section-divider-heading">{node.section_title}</h3>
            )}

            <div
              ref={focused ? setFocusedElement : undefined}
              data-node-id={node.id}
              className={`study-node bc-node bc-node--${node.type} ${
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
                    {node.type === "qa" && node.question_number !== undefined
                      ? `Q. ${node.question_number}`
                      : node.type === "prayer" &&
                          node.prayer_number !== undefined
                        ? `Prayer ${node.prayer_number}`
                        : node.type === "lesson_intro"
                          ? `L${node.lesson} Intro`
                          : node.label}
                  </button>

                  {node.type === "lesson_intro" && (
                    <span className="work-tag">Lesson Introduction</span>
                  )}

                  {node.type === "qa" &&
                    node.council_question !== undefined && (
                      <span
                        className="council-pill"
                        title={`Third Plenary Council of Baltimore Question ${node.council_question}`}
                      >
                        Council Q. {node.council_question}
                      </span>
                    )}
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

              {node.type === "prayer" && (
                <div className="bc-prayer">
                  {node.title && (
                    <h4 className="bc-node__title">{node.title}</h4>
                  )}
                  <p className="study-node__prose bc-prayer__text">
                    <RichText text={node.text} />
                  </p>
                </div>
              )}

              {node.type === "lesson_intro" && (
                <div className="bc-intro">
                  {node.title && (
                    <h4 className="bc-node__title">{node.title}</h4>
                  )}
                  <p className="study-node__prose">
                    <RichText text={node.text} />
                  </p>
                </div>
              )}

              {node.type === "qa" && (
                <div className="bc-qa">
                  {node.question && (
                    <p className="bc-qa__question">
                      <span className="bc-qa__marker">Q.</span>{" "}
                      <span>
                        <RichText text={node.question} />
                      </span>
                    </p>
                  )}
                  <div className="bc-qa__answer">
                    <span className="bc-qa__marker bc-qa__marker--answer">
                      A.
                    </span>
                    <p className="study-node__prose bc-qa__answer-body">
                      <RichText text={node.text} />
                    </p>
                  </div>
                </div>
              )}

              <ExpandableNotes
                title="1891 Kinkead Explanation"
                items={node.notes}
                defaultOpen={focused}
                variant="kinkead"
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
