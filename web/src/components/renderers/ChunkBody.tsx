import type {
  BaltimoreCatechismChunkData,
  CatechismCccChunkData,
  CatechismOfTrentChunkData,
  ChapterChunkData,
  GenericPublicDomainChunkData,
  ReaderChunkData,
} from "../../types/corpus";
import { RichText } from "../RichText";
import { BaltimoreCatechismRenderer } from "./BaltimoreCatechismRenderer";
import { CatechismCccRenderer } from "./CatechismCccRenderer";
import { CatechismOfTrentRenderer } from "./CatechismOfTrentRenderer";
import { DouayRheimsRenderer } from "./DouayRheimsRenderer";
import {
  CitationChipList,
  NodeLinkBadge,
  type NodeRendererContextProps,
} from "./RendererShared";

export interface ChunkBodyProps extends NodeRendererContextProps {
  chunk: ReaderChunkData;
  setFocusedElement: (el: HTMLDivElement | null) => void;
}

function isChapterChunk(chunk: ReaderChunkData): chunk is ChapterChunkData {
  return (
    chunk.work === "douay-rheims" &&
    "versification" in chunk &&
    "book" in chunk
  );
}

function isBaltimoreChunk(
  chunk: ReaderChunkData,
): chunk is BaltimoreCatechismChunkData {
  return chunk.work === "baltimore-catechism" && "lesson" in chunk;
}

function isTrentChunk(
  chunk: ReaderChunkData,
): chunk is CatechismOfTrentChunkData {
  return (
    chunk.work === "catechism-of-trent" &&
    "part" in chunk &&
    "chapter" in chunk
  );
}

function isExternalChunk(
  chunk: ReaderChunkData,
): chunk is CatechismCccChunkData {
  return chunk.text_status === "external_copyrighted";
}

function GenericPublicDomainRenderer({
  chunk,
  cardIndex,
  focusNodeId,
  activeLinksNodeId,
  setFocusedElement,
  onFocusNode,
  onOpenAfterCard,
  onInspectLinks,
}: ChunkBodyProps & { chunk: GenericPublicDomainChunkData }) {
  return (
    <>
      {chunk.nodes.map((node) => {
        const focused = node.id === focusNodeId;
        return (
          <div
            key={node.id}
            ref={focused ? setFocusedElement : undefined}
            data-node-id={node.id}
            className={`study-node ${focused ? "study-node--focused" : ""}`}
            aria-current={focused ? "location" : undefined}
          >
            <div className="study-node__header">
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
              <NodeLinkBadge
                nodeId={node.id}
                nodeLabel={node.label}
                outgoingCount={node.outgoing_count}
                backlinkCount={node.backlink_count}
                isSelected={activeLinksNodeId === node.id}
                onInspectLinks={onInspectLinks}
              />
            </div>
            {node.section_title && (
              <p className="study-node__breadcrumb">{node.section_title}</p>
            )}
            {node.title && <p className="study-node__question">{node.title}</p>}
            <p className="study-node__prose">
              <RichText text={node.text} />
            </p>
            <CitationChipList
              citations={node.citations}
              cardIndex={cardIndex}
              onOpenAfterCard={onOpenAfterCard}
            />
          </div>
        );
      })}
    </>
  );
}

export function ChunkBody({
  chunk,
  cardIndex,
  focusNodeId,
  activeLinksNodeId,
  setFocusedElement,
  onFocusNode,
  onOpenAfterCard,
  onInspectLinks,
}: ChunkBodyProps) {
  if (isChapterChunk(chunk)) {
    return (
      <DouayRheimsRenderer
        chunk={chunk}
        cardIndex={cardIndex}
        focusNodeId={focusNodeId}
        activeLinksNodeId={activeLinksNodeId}
        setFocusedElement={setFocusedElement}
        onFocusNode={onFocusNode}
        onOpenAfterCard={onOpenAfterCard}
        onInspectLinks={onInspectLinks}
      />
    );
  }
  if (isBaltimoreChunk(chunk)) {
    return (
      <BaltimoreCatechismRenderer
        chunk={chunk}
        cardIndex={cardIndex}
        focusNodeId={focusNodeId}
        activeLinksNodeId={activeLinksNodeId}
        setFocusedElement={setFocusedElement}
        onFocusNode={onFocusNode}
        onOpenAfterCard={onOpenAfterCard}
        onInspectLinks={onInspectLinks}
      />
    );
  }
  if (isTrentChunk(chunk)) {
    return (
      <CatechismOfTrentRenderer
        chunk={chunk}
        cardIndex={cardIndex}
        focusNodeId={focusNodeId}
        activeLinksNodeId={activeLinksNodeId}
        setFocusedElement={setFocusedElement}
        onFocusNode={onFocusNode}
        onOpenAfterCard={onOpenAfterCard}
        onInspectLinks={onInspectLinks}
      />
    );
  }
  if (isExternalChunk(chunk)) {
    return (
      <CatechismCccRenderer
        chunk={chunk}
        cardIndex={cardIndex}
        focusNodeId={focusNodeId}
        activeLinksNodeId={activeLinksNodeId}
        setFocusedElement={setFocusedElement}
        onFocusNode={onFocusNode}
        onOpenAfterCard={onOpenAfterCard}
        onInspectLinks={onInspectLinks}
      />
    );
  }
  return (
    <GenericPublicDomainRenderer
      chunk={chunk}
      cardIndex={cardIndex}
      focusNodeId={focusNodeId}
      activeLinksNodeId={activeLinksNodeId}
      setFocusedElement={setFocusedElement}
      onFocusNode={onFocusNode}
      onOpenAfterCard={onOpenAfterCard}
      onInspectLinks={onInspectLinks}
    />
  );
}
