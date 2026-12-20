import { Fragment, useId } from "react";
import {
  DEFAULT_READER_SETTINGS,
  MISSAL_LANGUAGE_OPTIONS,
  type MissalLanguage,
  type ReaderSettings,
} from "../../lib/readerSettings";
import type {
  GenericPublicDomainChunkData,
  GenericPublicDomainNode,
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

export interface RomanMissalRendererProps extends NodeRendererContextProps {
  chunk: GenericPublicDomainChunkData;
  setFocusedElement: (el: HTMLElement | null) => void;
}

const MONTH_NAMES = [
  "January",
  "February",
  "March",
  "April",
  "May",
  "June",
  "July",
  "August",
  "September",
  "October",
  "November",
  "December",
] as const;

const SEASON_LABELS: Record<string, string> = {
  advent: "Advent",
  christmas: "Christmas",
  lent: "Lent",
  easter: "Eastertide",
  after_pentecost: "Time after Pentecost",
  sancti: "Proper of the Saints",
  commune: "Common of the Saints",
  votive: "Votive Masses",
  dead: "Masses for the Dead",
};

const VERSICLE_PATTERN = /(^|[\s(])(V\.|R\.|℣\.?|℟\.?)(?=\s|$)/g;

export function formatMissalFeastDate(raw?: string): string | null {
  if (!raw) {
    return null;
  }
  const match = /^(\d{2})-(\d{2})$/.exec(raw.trim());
  if (!match) {
    return raw;
  }
  const monthIdx = Number.parseInt(match[1], 10) - 1;
  const day = Number.parseInt(match[2], 10);
  const monthName = MONTH_NAMES[monthIdx];
  if (!monthName || day < 1 || day > 31) {
    return raw;
  }
  return `${monthName} ${day}`;
}

export function formatMissalSeason(raw?: string): string | null {
  if (!raw) {
    return null;
  }
  const key = raw.trim().toLowerCase();
  if (SEASON_LABELS[key]) {
    return SEASON_LABELS[key];
  }
  return raw
    .replace(/_/g, " ")
    .replace(/\b\w/g, (ch) => ch.toUpperCase());
}

export function getLiturgicalColorSlug(raw?: string): string {
  const key = raw?.trim().toLowerCase() ?? "";
  if (
    key === "white" ||
    key === "red" ||
    key === "violet" ||
    key === "black" ||
    key === "green" ||
    key === "rose"
  ) {
    return key;
  }
  return "neutral";
}

function hasLatinText(node: GenericPublicDomainNode): boolean {
  return Boolean(node.latin_text && node.latin_text.trim().length > 0);
}

function LiturgicalText({ text }: { text: string }) {
  const parts: Array<{ kind: "text" | "marker"; value: string }> = [];
  let lastIndex = 0;
  VERSICLE_PATTERN.lastIndex = 0;

  let match: RegExpExecArray | null = VERSICLE_PATTERN.exec(text);
  while (match !== null) {
    const prefix = match[1] ?? "";
    const marker = match[2] ?? "";
    const markerStart = match.index + prefix.length;
    if (markerStart > lastIndex) {
      parts.push({ kind: "text", value: text.slice(lastIndex, markerStart) });
    }
    parts.push({ kind: "marker", value: marker });
    lastIndex = markerStart + marker.length;
    match = VERSICLE_PATTERN.exec(text);
  }

  if (lastIndex < text.length) {
    parts.push({ kind: "text", value: text.slice(lastIndex) });
  }

  return (
    <>
      {parts.map((part, idx) =>
        part.kind === "marker" ? (
          <span key={idx} className="missal-versicle">
            {part.value}
          </span>
        ) : (
          <RichText key={idx} text={part.value} />
        ),
      )}
    </>
  );
}

function LiturgicalBodyText({
  text,
  poetry,
  lang,
}: {
  text: string;
  poetry: boolean;
  lang: "la" | "en";
}) {
  if (poetry) {
    const lines = text.split("\n").filter((line, idx, arr) => {
      if (line.trim().length > 0) {
        return true;
      }
      return idx > 0 && idx < arr.length - 1;
    });
    return (
      <div className="missal-poetry__stanza" lang={lang}>
        {lines.map((line, idx) =>
          line.trim().length === 0 ? (
            <div
              key={idx}
              className="missal-poetry__gap"
              aria-hidden="true"
            />
          ) : (
            <span key={idx} className="missal-poetry__line">
              <LiturgicalText text={line} />
            </span>
          ),
        )}
      </div>
    );
  }

  const paragraphs = text
    .split(/\n{2,}/)
    .map((p) => p.trim())
    .filter((p) => p.length > 0);

  return (
    <div className="missal-prose" lang={lang}>
      {paragraphs.map((paragraph, idx) => (
        <p key={idx} className="missal-prose__para">
          <LiturgicalText text={paragraph} />
        </p>
      ))}
    </div>
  );
}

function MissalLanguageToggle({
  value,
  onChange,
}: {
  value: MissalLanguage;
  onChange?: (next: MissalLanguage) => void;
}) {
  const groupLabelId = useId();
  return (
    <div className="missal-banner__controls">
      <span className="missal-banner__toggle-label" id={groupLabelId}>
        Text
      </span>
      <div
        className="missal-lang-toggle"
        role="group"
        aria-labelledby={groupLabelId}
      >
        {MISSAL_LANGUAGE_OPTIONS.map((option) => {
          const active = value === option.value;
          return (
            <button
              key={option.value}
              type="button"
              className={`missal-lang-toggle__btn ${
                active ? "missal-lang-toggle__btn--active" : ""
              }`}
              aria-pressed={active}
              aria-label={`Missal language ${option.shortLabel}`}
              title={option.label}
              onClick={(event) => {
                event.stopPropagation();
                onChange?.(option.value);
              }}
            >
              {option.shortLabel}
            </button>
          );
        })}
      </div>
    </div>
  );
}

function MissalMassBanner({
  chunk,
  missalLanguage,
  onSelectLanguage,
}: {
  chunk: GenericPublicDomainChunkData;
  missalLanguage: MissalLanguage;
  onSelectLanguage?: (next: MissalLanguage) => void;
}) {
  const feastDateLabel = formatMissalFeastDate(chunk.feast_date);
  const seasonLabel = formatMissalSeason(chunk.season);
  const colorSlug = getLiturgicalColorSlug(chunk.liturgical_color);
  const hasMetadata = Boolean(
    chunk.liturgical_color ||
      chunk.liturgical_rank ||
      feastDateLabel ||
      seasonLabel ||
      chunk.roman_station,
  );

  return (
    <div
      className="missal-banner"
      role="region"
      aria-label="Mass Metadata and Language"
    >
      <div className="missal-banner__info">
        {chunk.latin_incipit && (
          <p className="missal-banner__incipit" lang="la">
            {chunk.latin_incipit}
          </p>
        )}
        {hasMetadata && (
          <div className="missal-banner__pills">
            {chunk.liturgical_color && (
              <span
                className={`missal-pill missal-pill--color missal-pill--color-${colorSlug}`}
              >
                <span
                  className={`missal-color-dot missal-color-dot--${colorSlug}`}
                  aria-hidden="true"
                />
                {chunk.liturgical_color}
              </span>
            )}
            {chunk.liturgical_rank && (
              <span className="missal-pill missal-pill--rank">
                {chunk.liturgical_rank}
              </span>
            )}
            {feastDateLabel && (
              <span className="missal-pill missal-pill--date">
                {feastDateLabel}
              </span>
            )}
            {seasonLabel && (
              <span className="missal-pill missal-pill--season">
                {seasonLabel}
              </span>
            )}
            {chunk.roman_station && (
              <span className="missal-pill missal-pill--station">
                Station: {chunk.roman_station}
              </span>
            )}
          </div>
        )}
      </div>

      <MissalLanguageToggle
        value={missalLanguage}
        onChange={onSelectLanguage}
      />
    </div>
  );
}

function MissalRubrics({ rubrics }: { rubrics?: readonly string[] }) {
  if (!rubrics || rubrics.length === 0) {
    return null;
  }
  return (
    <div className="missal-rubrics" role="note" aria-label="Rubrics">
      {rubrics.map((rubric, idx) => (
        <p key={idx} className="missal-rubrics__item">
          <RichText text={rubric} />
        </p>
      ))}
    </div>
  );
}

function getNodeHeading(node: GenericPublicDomainNode): string {
  return node.title ?? node.label;
}

function getNodeIncipit(
  node: GenericPublicDomainNode,
  chunkIncipit?: string,
): string | null {
  if (!node.latin_incipit) {
    return null;
  }
  if (
    chunkIncipit &&
    node.latin_incipit.trim().toLowerCase() ===
      chunkIncipit.trim().toLowerCase()
  ) {
    return null;
  }
  return node.latin_incipit;
}

function MissalColumns({
  node,
  missalLanguage,
  showColumnLabels,
}: {
  node: GenericPublicDomainNode;
  missalLanguage: MissalLanguage;
  showColumnLabels: boolean;
}) {
  const latinAvailable = hasLatinText(node);
  const poetry = node.poetry === true;

  const showLatin =
    latinAvailable &&
    (missalLanguage === "bilingual" || missalLanguage === "latin");
  const showEnglish =
    missalLanguage === "english" ||
    missalLanguage === "bilingual" ||
    (missalLanguage === "latin" && !latinAvailable);
  const isParallel = showLatin && showEnglish;
  const isLatinFallbackToEnglish = missalLanguage === "latin" && !latinAvailable;

  return (
    <div
      className={`missal-node__columns ${
        isParallel ? "missal-node__columns--parallel" : "missal-node__columns--single"
      }`}
    >
      {showLatin && node.latin_text && (
        <div className="missal-col missal-col--latin" data-lang="la">
          {showColumnLabels && isParallel && (
            <span className="missal-col__label" aria-hidden="true">
              Latin
            </span>
          )}
          <LiturgicalBodyText
            text={node.latin_text}
            poetry={poetry}
            lang="la"
          />
        </div>
      )}

      {showEnglish && (
        <div className="missal-col missal-col--english" data-lang="en">
          {showColumnLabels && isParallel && (
            <span className="missal-col__label" aria-hidden="true">
              English
            </span>
          )}
          {isLatinFallbackToEnglish && (
            <span className="missal-fallback-tag">English only</span>
          )}
          <LiturgicalBodyText text={node.text} poetry={poetry} lang="en" />
        </div>
      )}
    </div>
  );
}

function RomanMissalReadView({
  chunk,
  focusNodeId,
  readerSettings,
  setFocusedElement,
  onSelectLanguage,
}: {
  chunk: GenericPublicDomainChunkData;
  focusNodeId: string;
  readerSettings: ReaderSettings;
  setFocusedElement: (el: HTMLElement | null) => void;
  onSelectLanguage: (next: MissalLanguage) => void;
}) {
  const firstNodeId = chunk.nodes[0]?.id;
  const missalLanguage = readerSettings.missalLanguage;
  const noteEntries: ReadEndnoteEntry[] = chunk.nodes
    .filter(
      (node) =>
        (node.footnotes && node.footnotes.length > 0) ||
        (node.notes && node.notes.length > 0),
    )
    .map((node) => ({
      nodeId: node.id,
      refLabel: node.title ?? node.label,
      items: [...(node.footnotes ?? []), ...(node.notes ?? [])],
    }));

  const hasAnyParallelNode =
    missalLanguage === "bilingual" && chunk.nodes.some(hasLatinText);
  let lastSequencePrefix: string | null = null;

  return (
    <div
      className="read-flow read-flow--roman-missal"
      data-missal-language={missalLanguage}
    >
      <MissalMassBanner
        chunk={chunk}
        missalLanguage={missalLanguage}
        onSelectLanguage={onSelectLanguage}
      />

      {hasAnyParallelNode && (
        <div className="missal-spread-headers" aria-hidden="true">
          <span className="missal-spread-headers__col">Latin</span>
          <span className="missal-spread-headers__col">English</span>
        </div>
      )}

      <div className="missal-read-nodes">
        {chunk.nodes.map((node, idx) => {
          const isTargeted = node.id === focusNodeId;
          const isGentleHighlight = isTargeted && node.id !== firstNodeId;
          const latinAvailable = hasLatinText(node);
          const isParallel = missalLanguage === "bilingual" && latinAvailable;
          const isPoetry = node.poetry === true;
          const isStanzaStart = node.stanza_start === true;
          const partHeading = getNodeHeading(node);
          const incipit = getNodeIncipit(node, chunk.latin_incipit);

          const sequenceMatch = isPoetry
            ? /^(Sequence:\s*[^(]+?)(?:\s*\(Stanza\s+\d+\))?$/i.exec(partHeading)
            : null;
          const sequenceBase = sequenceMatch ? sequenceMatch[1].trim() : null;
          const showSequenceGroupHeading =
            Boolean(sequenceBase) && sequenceBase !== lastSequencePrefix;
          if (sequenceBase) {
            lastSequencePrefix = sequenceBase;
          } else {
            lastSequencePrefix = null;
          }

          const hideStanzaRepeatTitle = Boolean(sequenceBase) && !showSequenceGroupHeading;
          const prevNode = idx > 0 ? chunk.nodes[idx - 1] : undefined;
          const isContinuingSequence =
            Boolean(sequenceBase) &&
            prevNode?.poetry === true &&
            hideStanzaRepeatTitle;

          return (
            <Fragment key={node.id}>
              {showSequenceGroupHeading && sequenceBase && (
                <h2 className="read-section-heading missal-sequence-heading">
                  {sequenceBase}
                </h2>
              )}

              <section
                ref={isTargeted ? setFocusedElement : undefined}
                data-node-id={node.id}
                aria-current={isTargeted ? "location" : undefined}
                className={`missal-node missal-node--read ${
                  isParallel ? "missal-node--parallel" : "missal-node--single"
                } ${isPoetry ? "missal-node--poetry" : ""} ${
                  isStanzaStart ? "missal-node--stanza-start" : ""
                } ${isContinuingSequence ? "missal-node--poetry-cont" : ""} ${
                  isGentleHighlight ? "read-verse--focused" : ""
                }`}
              >
                {!hideStanzaRepeatTitle && !showSequenceGroupHeading && (
                  <header className="missal-node__header">
                    <div className="missal-node__title-row">
                      <h2 className="read-section-heading missal-node__heading">
                        {readerSettings.showNumbers && (
                          <>
                            <sup className="read-verse-num">{idx + 1}</sup>{" "}
                          </>
                        )}
                        {partHeading}
                      </h2>
                      {incipit && (
                        <span className="missal-node__incipit" lang="la">
                          {incipit}
                        </span>
                      )}
                    </div>
                  </header>
                )}

                {showSequenceGroupHeading && incipit && (
                  <div className="missal-node__header">
                    <span className="missal-node__incipit" lang="la">
                      {incipit}
                    </span>
                  </div>
                )}

                <MissalRubrics rubrics={node.rubrics} />

                <MissalColumns
                  node={node}
                  missalLanguage={missalLanguage}
                  showColumnLabels={true}
                />
              </section>
            </Fragment>
          );
        })}
      </div>

      <ReadEndnotesSection
        footnotesHeading="Rubrical & Edition Notes"
        footnotes={noteEntries}
        showFootnotes={readerSettings.showFootnotes}
      />
    </div>
  );
}

export function RomanMissalRenderer({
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
}: RomanMissalRendererProps) {
  const missalLanguage = readerSettings.missalLanguage;

  const handleSelectLanguage = (nextLanguage: MissalLanguage) => {
    if (!onChangeReaderSettings) {
      return;
    }
    onChangeReaderSettings({
      ...readerSettings,
      missalLanguage: nextLanguage,
    });
  };

  if (mode === "read") {
    return (
      <RomanMissalReadView
        chunk={chunk}
        focusNodeId={focusNodeId}
        readerSettings={readerSettings}
        setFocusedElement={setFocusedElement}
        onSelectLanguage={handleSelectLanguage}
      />
    );
  }

  return (
    <div
      className="renderer-roman-missal renderer-roman-missal--study"
      data-missal-language={missalLanguage}
    >
      <MissalMassBanner
        chunk={chunk}
        missalLanguage={missalLanguage}
        onSelectLanguage={handleSelectLanguage}
      />

      <div className="missal-study-nodes">
        {chunk.nodes.map((node) => {
          const focused = node.id === focusNodeId;
          const latinAvailable = hasLatinText(node);
          const isParallel = missalLanguage === "bilingual" && latinAvailable;
          const isPoetry = node.poetry === true;
          const isStanzaStart = node.stanza_start === true;
          const partHeading = getNodeHeading(node);
          const incipit = getNodeIncipit(node, chunk.latin_incipit);

          return (
            <div
              key={node.id}
              ref={focused ? setFocusedElement : undefined}
              data-node-id={node.id}
              className={`study-node missal-node missal-node--study ${
                isParallel ? "missal-node--parallel" : "missal-node--single"
              } ${isPoetry ? "missal-node--poetry" : ""} ${
                isStanzaStart ? "missal-node--stanza-start" : ""
              } ${focused ? "study-node--focused" : ""}`}
              aria-current={focused ? "location" : undefined}
            >
              <div className="study-node__header">
                <div className="study-node__identity">
                  <button
                    type="button"
                    className="study-node__focus-btn missal-node__focus-btn"
                    onClick={(event) => {
                      event.stopPropagation();
                      onFocusNode(node.id);
                    }}
                  >
                    {partHeading}
                  </button>
                  {incipit && (
                    <span className="missal-node__incipit" lang="la">
                      {incipit}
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

              <MissalRubrics rubrics={node.rubrics} />

              <MissalColumns
                node={node}
                missalLanguage={missalLanguage}
                showColumnLabels={true}
              />

              <ExpandableNotes
                title="Rubrical / Edition Note"
                items={node.notes}
                defaultOpen={focused}
                variant="missal"
              />

              <CitationChipList
                citations={node.citations}
                cardIndex={cardIndex}
                onOpenAfterCard={onOpenAfterCard}
              />
            </div>
          );
        })}
      </div>
    </div>
  );
}
