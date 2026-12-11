import type {
  CatechismCccChunkData,
  ScriptureCitation,
} from "../../types/corpus";
import {
  CitationChipList,
  NodeLinkBadge,
  type NodeRendererContextProps,
} from "./RendererShared";

export interface CatechismCccRendererProps extends NodeRendererContextProps {
  chunk: CatechismCccChunkData;
  setFocusedElement: (el: HTMLElement | null) => void;
}

function splitCccCitations(citations?: readonly ScriptureCitation[]): {
  scripture: ScriptureCitation[];
  internal: ScriptureCitation[];
} {
  const scripture: ScriptureCitation[] = [];
  const internal: ScriptureCitation[] = [];
  if (!citations) {
    return { scripture, internal };
  }
  for (const cit of citations) {
    if (cit.target_work === "catechism-ccc") {
      internal.push(cit);
    } else {
      scripture.push(cit);
    }
  }
  return { scripture, internal };
}

function CatechismCccReadView({
  chunk,
  focusNodeId,
  setFocusedElement,
  onSwitchToStudyMode,
}: Pick<
  CatechismCccRendererProps,
  "chunk" | "focusNodeId" | "setFocusedElement" | "onSwitchToStudyMode"
>) {
  const hierarchySteps = [
    chunk.part_title,
    chunk.section_title,
    chunk.chapter_title,
    chunk.article_title,
    chunk.subsection_title,
  ].filter((item): item is string => Boolean(item && item.trim()));
  const firstNodeId = chunk.nodes[0]?.id;

  return (
    <div className="read-flow read-flow--ccc">
      <div className="read-ccc-notice" role="note">
        <p className="read-ccc-notice__text">
          <strong>External Vatican.va Edition (REQ-ARCH-03):</strong> The text
          of the 1992 Catechism of the Catholic Church is copyrighted and hosted
          officially on Vatican.va (zero copyrighted prose is stored here). Read
          each section on Vatican.va or switch to Study Mode to inspect Scripture
          and Catechism cross-references.
        </p>
        <div className="read-ccc-notice__actions">
          {chunk.external_url && chunk.external_url.startsWith("https://") && (
            <a
              className="btn btn--primary btn--sm"
              href={chunk.external_url}
              target="_blank"
              rel="noopener noreferrer"
            >
              Read Section on Vatican.va
            </a>
          )}
          {onSwitchToStudyMode && (
            <button
              type="button"
              className="btn btn--sm"
              onClick={onSwitchToStudyMode}
            >
              Switch to Study Mode
            </button>
          )}
        </div>
      </div>

      {hierarchySteps.length > 0 && (
        <div className="read-ccc-outline">
          <h2 className="read-section-heading">Structural Outline</h2>
          <ol
            className="ccc-hierarchy-list"
            aria-label="Catechism Structural Hierarchy"
          >
            {hierarchySteps.map((step, idx) => (
              <li key={`${step}-${idx}`} className="ccc-hierarchy-list__item">
                {step}
              </li>
            ))}
          </ol>
        </div>
      )}

      <ul className="read-ccc-paragraphs" aria-label="Catechism Paragraphs">
        {chunk.nodes.map((node) => {
          const isTargeted = node.id === focusNodeId;
          const isGentleHighlight = isTargeted && node.id !== firstNodeId;
          const hasValidExternalUrl = node.external_url.startsWith("https://");

          return (
            <li
              key={node.id}
              ref={isTargeted ? setFocusedElement : undefined}
              data-node-id={node.id}
              className={`read-ccc-item ${
                isGentleHighlight ? "read-verse--focused" : ""
              }`}
              aria-current={isTargeted ? "location" : undefined}
            >
              <div className="read-ccc-item__meta">
                <span className="read-ccc-item__label">{node.label}</span>
                <span className="read-ccc-item__crumb">{node.breadcrumb}</span>
              </div>
              {hasValidExternalUrl && (
                <a
                  className="btn btn--quiet btn--sm read-ccc-item__link"
                  href={node.external_url}
                  target="_blank"
                  rel="noopener noreferrer"
                  title={`Read ${node.label} on Vatican.va`}
                >
                  Read on Vatican.va
                </a>
              )}
            </li>
          );
        })}
      </ul>
    </div>
  );
}

export function CatechismCccRenderer({
  chunk,
  cardIndex,
  focusNodeId,
  activeLinksNodeId,
  mode = "study",
  setFocusedElement,
  onFocusNode,
  onOpenAfterCard,
  onInspectLinks,
  onSwitchToStudyMode,
}: CatechismCccRendererProps) {
  if (mode === "read") {
    return (
      <CatechismCccReadView
        chunk={chunk}
        focusNodeId={focusNodeId}
        setFocusedElement={setFocusedElement}
        onSwitchToStudyMode={onSwitchToStudyMode}
      />
    );
  }

  const hierarchySteps = [
    chunk.part_title,
    chunk.section_title,
    chunk.chapter_title,
    chunk.article_title,
    chunk.subsection_title,
  ].filter((item): item is string => Boolean(item && item.trim()));

  return (
    <div className="renderer-catechism-ccc">
      <div className="external-notice">
        <strong>External Citation Index (REQ-ARCH-03):</strong> This work is
        external copyrighted material. Canon Contextus stores only factual
        structural metadata, paragraph numbers, citation links, and official
        Vatican.va deep links (zero prose bundled).
      </div>

      <div className="ccc-hierarchy-card">
        <div className="ccc-hierarchy-card__top">
          {chunk.paragraph_range && (
            <span className="ccc-range-badge">
              Paragraphs {chunk.paragraph_range[0]} to{" "}
              {chunk.paragraph_range[1]}
            </span>
          )}
          {chunk.external_url && chunk.external_url.startsWith("https://") && (
            <a
              className="btn btn--quiet btn--sm"
              href={chunk.external_url}
              target="_blank"
              rel="noopener noreferrer"
            >
              Open Section on Vatican.va
            </a>
          )}
        </div>
        {hierarchySteps.length > 0 && (
          <ol
            className="ccc-hierarchy-list"
            aria-label="Catechism Structural Hierarchy"
          >
            {hierarchySteps.map((step, idx) => (
              <li key={`${step}-${idx}`} className="ccc-hierarchy-list__item">
                {step}
              </li>
            ))}
          </ol>
        )}
      </div>

      <div className="ccc-node-list">
        {chunk.nodes.map((node) => {
          const focused = node.id === focusNodeId;
          const { scripture, internal } = splitCccCitations(node.citations);
          const hasValidExternalUrl = node.external_url.startsWith("https://");

          return (
            <div
              key={node.id}
              ref={focused ? setFocusedElement : undefined}
              data-node-id={node.id}
              className={`study-node ccc-node ${
                focused ? "study-node--focused" : ""
              }`}
              aria-current={focused ? "location" : undefined}
            >
              <div className="study-node__header">
                <div className="study-node__identity">
                  <button
                    type="button"
                    className="ccc-paragraph-badge"
                    onClick={(event) => {
                      event.stopPropagation();
                      onFocusNode(node.id);
                    }}
                  >
                    {node.label}
                  </button>
                  <span className="work-tag work-tag--subtle">
                    Index Metadata Only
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

              <p className="study-node__breadcrumb ccc-node__breadcrumb">
                {node.breadcrumb}
              </p>

              <CitationChipList
                citations={scripture}
                cardIndex={cardIndex}
                onOpenAfterCard={onOpenAfterCard}
                heading="Scripture Citations:"
              />

              <CitationChipList
                citations={internal}
                cardIndex={cardIndex}
                onOpenAfterCard={onOpenAfterCard}
                heading="CCC Cross-References:"
              />

              {hasValidExternalUrl && (
                <div className="study-node__external-link">
                  <a
                    className="btn btn--primary btn--sm"
                    href={node.external_url}
                    target="_blank"
                    rel="noopener noreferrer"
                  >
                    Read {node.label} on Vatican.va
                  </a>
                </div>
              )}
            </div>
          );
        })}
      </div>
    </div>
  );
}
