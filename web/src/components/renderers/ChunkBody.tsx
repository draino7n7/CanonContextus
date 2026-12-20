import { DEFAULT_READER_SETTINGS } from "../../lib/readerSettings";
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
import { RomanMissalRenderer } from "./RomanMissalRenderer";
import {
  CitationChipList,
  NodeLinkBadge,
  ReadEndnotesSection,
  type NodeRendererContextProps,
  type ReadEndnoteEntry,
} from "./RendererShared";

export interface ChunkBodyProps extends NodeRendererContextProps {
  chunk: ReaderChunkData;
  setFocusedElement: (el: HTMLElement | null) => void;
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

function isRomanMissalChunk(
  chunk: ReaderChunkData,
): chunk is GenericPublicDomainChunkData {
  return chunk.work === "roman-missal" && chunk.text_status === "public_domain";
}

function GenericPublicDomainRenderer({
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
}: ChunkBodyProps & { chunk: GenericPublicDomainChunkData }) {
  if (mode === "read") {
    const firstNodeId = chunk.nodes[0]?.id;
    const noteEntries: ReadEndnoteEntry[] = chunk.nodes
      .filter(
        (node) =>
          (node.footnotes && node.footnotes.length > 0) ||
          (node.notes && node.notes.length > 0),
      )
      .map((node) => ({
        nodeId: node.id,
        refLabel: node.label,
        items: [...(node.footnotes ?? []), ...(node.notes ?? [])],
      }));

    return (
      <div className="read-flow">
        {chunk.nodes.map((node) => {
          const isTargeted = node.id === focusNodeId;
          const isGentleHighlight = isTargeted && node.id !== firstNodeId;
          return (
            <div
              key={node.id}
              ref={isTargeted ? setFocusedElement : undefined}
              data-node-id={node.id}
              className={`read-generic-node ${
                isGentleHighlight ? "read-verse--focused" : ""
              }`}
              aria-current={isTargeted ? "location" : undefined}
            >
              {node.section_title && (
                <h2 className="read-section-heading">{node.section_title}</h2>
              )}
              {node.title && (
                <h3 className="read-bc-intro__title">{node.title}</h3>
              )}
              <p className="read-prose__para">
                {readerSettings.showNumbers && (
                  <>
                    <sup className="read-verse-num">{node.label}</sup>{" "}
                  </>
                )}
                <RichText text={node.text} />
              </p>
            </div>
          );
        })}
        <ReadEndnotesSection
          footnotesHeading="Notes"
          footnotes={noteEntries}
          showFootnotes={readerSettings.showFootnotes}
        />
      </div>
    );
  }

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
  mode = "study",
  readerSettings = DEFAULT_READER_SETTINGS,
  onChangeReaderSettings,
  setFocusedElement,
  onFocusNode,
  onOpenAfterCard,
  onInspectLinks,
  onSwitchToStudyMode,
}: ChunkBodyProps) {
  if (isChapterChunk(chunk)) {
    return (
      <DouayRheimsRenderer
        chunk={chunk}
        cardIndex={cardIndex}
        focusNodeId={focusNodeId}
        activeLinksNodeId={activeLinksNodeId}
        mode={mode}
        readerSettings={readerSettings}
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
        mode={mode}
        readerSettings={readerSettings}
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
        mode={mode}
        readerSettings={readerSettings}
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
        mode={mode}
        readerSettings={readerSettings}
        setFocusedElement={setFocusedElement}
        onFocusNode={onFocusNode}
        onOpenAfterCard={onOpenAfterCard}
        onInspectLinks={onInspectLinks}
        onSwitchToStudyMode={onSwitchToStudyMode}
      />
    );
  }
  if (isRomanMissalChunk(chunk)) {
    return (
      <RomanMissalRenderer
        chunk={chunk}
        cardIndex={cardIndex}
        focusNodeId={focusNodeId}
        activeLinksNodeId={activeLinksNodeId}
        mode={mode}
        readerSettings={readerSettings}
        onChangeReaderSettings={onChangeReaderSettings}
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
      mode={mode}
      readerSettings={readerSettings}
      setFocusedElement={setFocusedElement}
      onFocusNode={onFocusNode}
      onOpenAfterCard={onOpenAfterCard}
      onInspectLinks={onInspectLinks}
    />
  );
}
