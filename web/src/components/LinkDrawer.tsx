import { useEffect, useMemo, useState } from "react";
import type { StaticDataClient } from "../data/client";
import {
  getWorkDisplayMeta,
  getWorkPriority,
  isMagisterialWork,
} from "../lib/workMeta";
import type {
  BacklinkEdgeRecord,
  ChunkLinksData,
  OutgoingEdgeRecord,
  TextStatus,
} from "../types/corpus";
import { RichText } from "./RichText";

export interface LinkDrawerProps {
  work: string;
  chunkId: string;
  targetNodeId: string;
  targetLabel: string;
  cardIndex: number;
  client: StaticDataClient;
  onOpenAfterCard: (cardIndex: number, peerNodeId: string) => void;
  onClose: () => void;
}

interface NormalizedPeerLink {
  direction: "backlink" | "outgoing";
  peerId: string;
  peerWork: string;
  peerWorkTitle: string;
  peerTextStatus: TextStatus;
  peerLabel: string;
  peerDualLabel?: string;
  peerBreadcrumb: string;
  relationship: string;
  origin: string;
  citationLabel?: string;
  qualifier?: string;
  note?: string;
  linkSet?: string;
  exact?: boolean;
  externalUrl?: string;
  snippet?: string;
}

function normalizeOutgoing(edge: OutgoingEdgeRecord): NormalizedPeerLink {
  return {
    direction: "outgoing",
    peerId: edge.target,
    peerWork: edge.target_work,
    peerWorkTitle: edge.target_work_title,
    peerTextStatus: edge.target_text_status,
    peerLabel: edge.target_label,
    peerDualLabel: edge.target_dual_label,
    peerBreadcrumb: edge.target_breadcrumb,
    relationship: edge.relationship,
    origin: edge.origin,
    citationLabel: edge.citation_label,
    qualifier: edge.qualifier,
    note: edge.note,
    linkSet: edge.link_set,
    exact: edge.exact,
    externalUrl: edge.external_url,
    snippet:
      edge.target_text_status === "public_domain" ? edge.snippet : undefined,
  };
}

function normalizeBacklink(edge: BacklinkEdgeRecord): NormalizedPeerLink {
  return {
    direction: "backlink",
    peerId: edge.source,
    peerWork: edge.source_work,
    peerWorkTitle: edge.source_work_title,
    peerTextStatus: edge.source_text_status,
    peerLabel: edge.source_label,
    peerDualLabel: edge.source_dual_label,
    peerBreadcrumb: edge.source_breadcrumb,
    relationship: edge.relationship,
    origin: edge.origin,
    citationLabel: edge.citation_label,
    qualifier: edge.qualifier,
    note: edge.note,
    linkSet: edge.link_set,
    exact: edge.exact,
    externalUrl: edge.external_url,
    snippet:
      edge.source_text_status === "public_domain" ? edge.snippet : undefined,
  };
}

function sortLinksByPriority(
  items: readonly NormalizedPeerLink[],
): NormalizedPeerLink[] {
  return items
    .map((item, originalIndex) => ({ item, originalIndex }))
    .sort((a, b) => {
      const pDiff =
        getWorkPriority(a.item.peerWork) - getWorkPriority(b.item.peerWork);
      if (pDiff !== 0) {
        return pDiff;
      }
      const aInline = a.item.origin === "inline_citation" ? 0 : 1;
      const bInline = b.item.origin === "inline_citation" ? 0 : 1;
      if (aInline !== bInline) {
        return aInline - bInline;
      }
      return a.originalIndex - b.originalIndex;
    })
    .map((entry) => entry.item);
}

interface DrawerLoadState {
  status: "loading" | "ready" | "error";
  data: ChunkLinksData | null;
  errorMessage: string | null;
}

export function LinkDrawer({
  work,
  chunkId,
  targetNodeId,
  targetLabel,
  cardIndex,
  client,
  onOpenAfterCard,
  onClose,
}: LinkDrawerProps) {
  const [loadState, setLoadState] = useState<DrawerLoadState>({
    status: "loading",
    data: null,
    errorMessage: null,
  });
  const [retryToken, setRetryToken] = useState<number>(0);
  const [selectedWorkFilter, setSelectedWorkFilter] = useState<string>("all");
  const [directionFilter, setDirectionFilter] = useState<
    "all" | "backlinks" | "outgoing"
  >("all");

  useEffect(() => {
    setSelectedWorkFilter("all");
    setDirectionFilter("all");
  }, [targetNodeId]);

  useEffect(() => {
    let cancelled = false;
    setLoadState({
      status: "loading",
      data: null,
      errorMessage: null,
    });

    client
      .getChunkLinks(work, chunkId)
      .then((loaded) => {
        if (cancelled) {
          return;
        }
        setLoadState({
          status: "ready",
          data: loaded,
          errorMessage: null,
        });
      })
      .catch((err: unknown) => {
        if (cancelled) {
          return;
        }
        const message =
          err instanceof Error
            ? err.message
            : `Unable to load cross-references for ${work}/${chunkId}.`;
        setLoadState({
          status: "error",
          data: null,
          errorMessage: message,
        });
      });

    return () => {
      cancelled = true;
    };
  }, [work, chunkId, retryToken, client]);

  const { allBacklinks, allOutgoing, workGroups } = useMemo(() => {
    const rawBacklinks = loadState.data?.backlinks[targetNodeId] ?? [];
    const rawOutgoing = loadState.data?.outgoing[targetNodeId] ?? [];

    const sortedBacklinks = sortLinksByPriority(
      rawBacklinks.map(normalizeBacklink),
    );
    const sortedOutgoing = sortLinksByPriority(
      rawOutgoing.map(normalizeOutgoing),
    );

    const counts = new Map<
      string,
      { work: string; workTitle: string; shortLabel: string; count: number }
    >();
    for (const item of [...sortedBacklinks, ...sortedOutgoing]) {
      const existing = counts.get(item.peerWork);
      if (existing) {
        existing.count += 1;
      } else {
        const meta = getWorkDisplayMeta(item.peerWork, item.peerWorkTitle);
        counts.set(item.peerWork, {
          work: item.peerWork,
          workTitle: item.peerWorkTitle,
          shortLabel: meta.shortLabel,
          count: 1,
        });
      }
    }

    const groups = Array.from(counts.values()).sort(
      (a, b) => getWorkPriority(a.work) - getWorkPriority(b.work),
    );

    return {
      allBacklinks: sortedBacklinks,
      allOutgoing: sortedOutgoing,
      workGroups: groups,
    };
  }, [loadState.data, targetNodeId]);

  const filteredBacklinks = useMemo(() => {
    if (selectedWorkFilter === "all") {
      return allBacklinks;
    }
    if (selectedWorkFilter === "magisterial") {
      return allBacklinks.filter((item) => isMagisterialWork(item.peerWork));
    }
    return allBacklinks.filter((item) => item.peerWork === selectedWorkFilter);
  }, [allBacklinks, selectedWorkFilter]);

  const filteredOutgoing = useMemo(() => {
    if (selectedWorkFilter === "all") {
      return allOutgoing;
    }
    if (selectedWorkFilter === "magisterial") {
      return allOutgoing.filter((item) => isMagisterialWork(item.peerWork));
    }
    return allOutgoing.filter((item) => item.peerWork === selectedWorkFilter);
  }, [allOutgoing, selectedWorkFilter]);

  const magisterialTotal = useMemo(() => {
    return [...allBacklinks, ...allOutgoing].filter((item) =>
      isMagisterialWork(item.peerWork),
    ).length;
  }, [allBacklinks, allOutgoing]);

  const totalConnections = allBacklinks.length + allOutgoing.length;

  const renderPeerList = (
    items: readonly NormalizedPeerLink[],
    emptyLabel: string,
  ) => {
    if (items.length === 0) {
      return <p className="link-drawer__empty">{emptyLabel}</p>;
    }

    return (
      <ul className="link-peer-list">
        {items.map((peer, idx) => {
          const isExternal = peer.peerTextStatus === "external_copyrighted";
          const isMagisterial = isMagisterialWork(peer.peerWork);
          const meta = getWorkDisplayMeta(peer.peerWork, peer.peerWorkTitle);
          const displayLabel = peer.peerDualLabel ?? peer.peerLabel;
          const isTsk = peer.origin === "standalone_link_set";

          return (
            <li
              key={`${peer.direction}-${peer.peerId}-${idx}`}
              className={`link-peer-card link-peer-card--${peer.peerWork} ${
                isMagisterial ? "link-peer-card--magisterial" : ""
              }`}
            >
              <div className="link-peer-card__row">
                <button
                  type="button"
                  className="link-peer-card__trigger"
                  onClick={(event) => {
                    event.stopPropagation();
                    onOpenAfterCard(cardIndex, peer.peerId);
                  }}
                >
                  <span className="link-peer-card__top">
                    <span className="link-peer-card__title">
                      {displayLabel}
                    </span>
                    <span
                      className={`link-peer-badge ${
                        isMagisterial
                          ? "link-peer-badge--magisterial"
                          : "link-peer-badge--scripture"
                      }`}
                    >
                      {meta.badgeLabel}
                    </span>
                  </span>

                  <span className="link-peer-card__breadcrumb">
                    {peer.peerBreadcrumb}
                  </span>

                  {!isExternal && peer.snippet && (
                    <span className="link-peer-card__snippet">
                      <RichText text={peer.snippet} />
                    </span>
                  )}

                  <span className="link-peer-card__meta">
                    {isExternal
                      ? "External Citation Index (zero prose stored)"
                      : isTsk
                        ? "Scripture Cross-Reference (TSK)"
                        : "Inline Citation"}
                    {peer.citationLabel
                      ? ` | Cited as: ${peer.citationLabel}`
                      : ""}
                    {peer.note ? ` | ${peer.note}` : ""}
                  </span>
                </button>

                {isExternal &&
                  peer.externalUrl &&
                  peer.externalUrl.startsWith("https://") && (
                    <a
                      className="link-peer-card__ext"
                      href={peer.externalUrl}
                      target="_blank"
                      rel="noopener noreferrer"
                      title={`Open ${peer.peerLabel} on Vatican.va`}
                      aria-label={`Open ${peer.peerLabel} on Vatican.va`}
                      onClick={(event) => event.stopPropagation()}
                    >
                      Vatican.va
                    </a>
                  )}
              </div>
            </li>
          );
        })}
      </ul>
    );
  };

  return (
    <section
      className="link-drawer"
      aria-label={`Connections for ${targetLabel}`}
      onClick={(event) => event.stopPropagation()}
    >
      <header className="link-drawer__header">
        <div>
          <span className="link-drawer__eyebrow">Connections Explorer</span>
          <h3 className="link-drawer__title">{targetLabel}</h3>
        </div>
        <button
          type="button"
          className="btn btn--sm"
          aria-label={`Close connections for ${targetLabel}`}
          onClick={onClose}
        >
          Close
        </button>
      </header>

      {loadState.status === "loading" && (
        <p className="link-drawer__state" role="status">
          Loading citations and backlinks for {targetLabel}...
        </p>
      )}

      {loadState.status === "error" && (
        <div className="study-card__error" role="alert">
          <span>{loadState.errorMessage}</span>
          <div>
            <button
              type="button"
              className="btn btn--sm"
              onClick={() => setRetryToken((prev) => prev + 1)}
            >
              Retry
            </button>
          </div>
        </div>
      )}

      {loadState.status === "ready" && (
        <div className="link-drawer__body">
          <div className="link-drawer__filters">
            <div
              className="link-filter-pills"
              role="group"
              aria-label="Filter connections by work"
            >
              <button
                type="button"
                className={`filter-pill ${
                  selectedWorkFilter === "all" ? "filter-pill--active" : ""
                }`}
                onClick={() => setSelectedWorkFilter("all")}
              >
                All Works ({totalConnections})
              </button>
              {magisterialTotal > 0 && workGroups.length > 1 && (
                <button
                  type="button"
                  className={`filter-pill filter-pill--magisterial ${
                    selectedWorkFilter === "magisterial"
                      ? "filter-pill--active"
                      : ""
                  }`}
                  onClick={() => setSelectedWorkFilter("magisterial")}
                >
                  Catechisms &amp; Magisterium ({magisterialTotal})
                </button>
              )}
              {workGroups.map((group) => (
                <button
                  key={group.work}
                  type="button"
                  className={`filter-pill ${
                    isMagisterialWork(group.work)
                      ? "filter-pill--magisterial"
                      : ""
                  } ${
                    selectedWorkFilter === group.work
                      ? "filter-pill--active"
                      : ""
                  }`}
                  onClick={() => setSelectedWorkFilter(group.work)}
                >
                  {group.shortLabel} ({group.count})
                </button>
              ))}
            </div>

            <div
              className="link-direction-tabs"
              role="group"
              aria-label="Filter connection direction"
            >
              <button
                type="button"
                className={`direction-tab ${
                  directionFilter === "all" ? "direction-tab--active" : ""
                }`}
                onClick={() => setDirectionFilter("all")}
              >
                Both ({filteredBacklinks.length + filteredOutgoing.length})
              </button>
              <button
                type="button"
                className={`direction-tab ${
                  directionFilter === "backlinks" ? "direction-tab--active" : ""
                }`}
                onClick={() => setDirectionFilter("backlinks")}
              >
                Cited By ({filteredBacklinks.length})
              </button>
              <button
                type="button"
                className={`direction-tab ${
                  directionFilter === "outgoing" ? "direction-tab--active" : ""
                }`}
                onClick={() => setDirectionFilter("outgoing")}
              >
                Outgoing ({filteredOutgoing.length})
              </button>
            </div>
          </div>

          {(directionFilter === "all" || directionFilter === "backlinks") && (
            <div className="link-section">
              <h4 className="link-section__heading">
                Cited By (Backlinks) ({filteredBacklinks.length})
              </h4>
              {renderPeerList(
                filteredBacklinks,
                "No reverse backlinks match the active filter.",
              )}
            </div>
          )}

          {(directionFilter === "all" || directionFilter === "outgoing") && (
            <div className="link-section">
              <h4 className="link-section__heading">
                Outgoing Citations ({filteredOutgoing.length})
              </h4>
              {renderPeerList(
                filteredOutgoing,
                "No outgoing citations match the active filter.",
              )}
            </div>
          )}
        </div>
      )}
    </section>
  );
}
