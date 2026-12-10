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
  setFocusedElement: (el: HTMLDivElement | null) => void;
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

export function CatechismCccRenderer({
  chunk,
  cardIndex,
  focusNodeId,
  activeLinksNodeId,
  setFocusedElement,
  onFocusNode,
  onOpenAfterCard,
  onInspectLinks,
}: CatechismCccRendererProps) {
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
