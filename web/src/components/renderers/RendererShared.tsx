import { useId, useState } from "react";
import type { ReaderMode } from "../../lib/readerMode";
import type { ReaderSettings } from "../../lib/readerSettings";
import type { ScriptureCitation } from "../../types/corpus";
import { RichText } from "../RichText";

export interface NodeRendererContextProps {
  cardIndex: number;
  focusNodeId: string;
  activeLinksNodeId: string | null;
  mode?: ReaderMode;
  readerSettings?: ReaderSettings;
  onChangeReaderSettings?: (next: ReaderSettings) => void;
  onFocusNode: (nodeId: string) => void;
  onOpenAfterCard: (cardIndex: number, nodeId: string) => void;
  onInspectLinks: (nodeId: string, label: string) => void;
  onSwitchToStudyMode?: () => void;
}

export interface CitationChipListProps {
  citations?: readonly ScriptureCitation[];
  cardIndex: number;
  onOpenAfterCard: (cardIndex: number, nodeId: string) => void;
  heading?: string;
}

export function CitationChipList({
  citations,
  cardIndex,
  onOpenAfterCard,
  heading,
}: CitationChipListProps) {
  if (!citations || citations.length === 0) {
    return null;
  }

  return (
    <div className="study-node__citations" aria-label={heading ?? "Citations"}>
      {heading && <span className="citations-heading">{heading}</span>}
      {citations.map((cit, idx) => {
        const isInternalCcc = cit.target_work === "catechism-ccc";
        const isInternalMissal =
          cit.target_work === "roman-missal" ||
          cit.target.startsWith("roman-missal:");
        const chipLabel =
          cit.dual_label ?? cit.label ?? cit.display ?? cit.raw ?? cit.target;
        const tooltipParts = [
          cit.qualifier ? `${cit.qualifier}.` : null,
          cit.scheme === "modern" ? "Modern ref" : null,
          cit.note ?? null,
        ].filter(Boolean);

        return (
          <button
            key={`${cit.target}-${idx}`}
            type="button"
            className={`citation-chip ${
              isInternalCcc ? "citation-chip--ccc" : ""
            } ${isInternalMissal ? "citation-chip--missal" : ""}`}
            title={
              tooltipParts.length > 0
                ? `${chipLabel} (${tooltipParts.join(" | ")})`
                : `Open ${chipLabel} in next card`
            }
            onClick={(event) => {
              event.stopPropagation();
              onOpenAfterCard(cardIndex, cit.target);
            }}
          >
            {cit.qualifier ? `${cit.qualifier}. ` : ""}
            {chipLabel}
          </button>
        );
      })}
    </div>
  );
}

export interface NodeLinkBadgeProps {
  nodeId: string;
  nodeLabel: string;
  outgoingCount: number;
  backlinkCount: number;
  isSelected: boolean;
  onInspectLinks: (nodeId: string, label: string) => void;
}

export function NodeLinkBadge({
  nodeId,
  nodeLabel,
  outgoingCount,
  backlinkCount,
  isSelected,
  onInspectLinks,
}: NodeLinkBadgeProps) {
  const total = outgoingCount + backlinkCount;
  if (total === 0) {
    return (
      <span className="node-links-empty" title="No indexed citations or backlinks">
        0 links
      </span>
    );
  }

  return (
    <button
      type="button"
      className={`node-links-badge ${
        isSelected ? "node-links-badge--active" : ""
      }`}
      aria-expanded={isSelected}
      aria-label={`Connections for ${nodeLabel}: ${outgoingCount} outgoing, ${backlinkCount} backlinks`}
      onClick={(event) => {
        event.stopPropagation();
        onInspectLinks(nodeId, nodeLabel);
      }}
    >
      <span className="node-links-badge__part">{outgoingCount} out</span>
      <span className="node-links-badge__sep" aria-hidden="true">
        |
      </span>
      <span className="node-links-badge__part">{backlinkCount} back</span>
    </button>
  );
}

export interface ExpandableNotesProps {
  title: string;
  items?: readonly string[];
  defaultOpen: boolean;
  variant: "challoner" | "kinkead" | "trent" | "missal";
}

export function ExpandableNotes({
  title,
  items,
  defaultOpen,
  variant,
}: ExpandableNotesProps) {
  const [userOpen, setUserOpen] = useState<boolean | null>(null);
  const panelId = useId();

  if (!items || items.length === 0) {
    return null;
  }

  const isOpen = userOpen !== null ? userOpen : defaultOpen;

  return (
    <div className={`node-notes node-notes--${variant}`}>
      <button
        type="button"
        className="node-notes__toggle"
        aria-expanded={isOpen}
        aria-controls={panelId}
        onClick={(event) => {
          event.stopPropagation();
          setUserOpen(!isOpen);
        }}
      >
        <span className="node-notes__caret" aria-hidden="true">
          {isOpen ? "v" : ">"}
        </span>
        <span>
          {title} ({items.length})
        </span>
      </button>

      {isOpen && (
        <div id={panelId} className="node-notes__panel">
          {items.map((noteText, idx) => (
            <p key={idx} className="node-notes__item">
              <RichText text={noteText} />
            </p>
          ))}
        </div>
      )}
    </div>
  );
}

export interface ReadEndnoteEntry {
  nodeId: string;
  refLabel: string;
  items: readonly string[];
}

export interface ReadEndnotesSectionProps {
  versificationNote?: string | null;
  footnotesHeading?: string;
  footnotes?: readonly ReadEndnoteEntry[];
  showFootnotes: boolean;
}

export function ReadEndnotesSection({
  versificationNote,
  footnotesHeading,
  footnotes,
  showFootnotes,
}: ReadEndnotesSectionProps) {
  const hasVersification = Boolean(versificationNote);
  const hasAuthorFootnotes =
    showFootnotes && Boolean(footnotes && footnotes.length > 0);

  if (!hasVersification && !hasAuthorFootnotes) {
    return null;
  }

  return (
    <aside className="read-endnotes" aria-label="Chapter Notes">
      {versificationNote && (
        <div
          className="read-versification-note"
          role="note"
          aria-label="Versification Note"
        >
          <h2 className="read-endnotes__heading">Versification Note</h2>
          <p className="read-versification-note__text">{versificationNote}</p>
        </div>
      )}

      {hasAuthorFootnotes && footnotes && (
        <div className="read-endnotes__section">
          <h2 className="read-endnotes__heading">
            {footnotesHeading ?? "Notes"}
          </h2>
          <ol className="read-endnotes__list">
            {footnotes.map((entry) => (
              <li key={entry.nodeId} className="read-endnotes__item">
                <span className="read-endnotes__ref">{entry.refLabel}</span>
                <div className="read-endnotes__body">
                  {entry.items.map((note, idx) => (
                    <p key={idx} className="read-endnotes__para">
                      <RichText text={note} />
                    </p>
                  ))}
                </div>
              </li>
            ))}
          </ol>
        </div>
      )}
    </aside>
  );
}
