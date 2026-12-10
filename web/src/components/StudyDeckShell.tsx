import type { StaticDataClient } from "../data/client";
import { StudyCardShell } from "./StudyCardShell";

export interface StudyDeckShellProps {
  chain: readonly string[];
  activeIndex: number;
  client: StaticDataClient;
  onActivate: (index: number) => void;
  onCloseCard: (index: number) => void;
  onReplaceNode: (index: number, nodeId: string) => void;
  onOpenAfterCard: (index: number, nodeId: string) => void;
  onClearChain: () => void;
}

export function StudyDeckShell({
  chain,
  activeIndex,
  client,
  onActivate,
  onCloseCard,
  onReplaceNode,
  onOpenAfterCard,
  onClearChain,
}: StudyDeckShellProps) {
  return (
    <section className="study-deck-region" aria-label="Study Chain Reader">
      <div className="study-deck-toolbar">
        <div className="chain-breadcrumbs" aria-label="Open Study Cards">
          {chain.map((nodeId, idx) => (
            <button
              key={nodeId}
              type="button"
              className={`chain-crumb ${
                idx === activeIndex ? "chain-crumb--active" : ""
              }`}
              onClick={() => onActivate(idx)}
            >
              {idx + 1}. {nodeId}
            </button>
          ))}
        </div>
        <button
          type="button"
          className="btn btn--quiet btn--sm"
          onClick={onClearChain}
        >
          Close All
        </button>
      </div>

      <div className="study-deck-track">
        {chain.map((nodeId, idx) => (
          <StudyCardShell
            key={`${idx}-${nodeId}`}
            canonicalId={nodeId}
            cardIndex={idx}
            isActive={idx === activeIndex}
            client={client}
            onActivate={onActivate}
            onClose={onCloseCard}
            onReplaceNode={onReplaceNode}
            onOpenAfterCard={onOpenAfterCard}
          />
        ))}
      </div>
    </section>
  );
}
