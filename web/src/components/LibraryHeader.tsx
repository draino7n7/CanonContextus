import { useEffect, useState } from "react";
import type { StaticDataClient } from "../data/client";
import type { PagefindClient } from "../lib/pagefindClient";
import type { ReaderMode } from "../lib/readerMode";
import type { ThemeMode } from "../lib/theme";
import { JumpSearchBar } from "./JumpSearchBar";

export interface LibraryHeaderProps {
  chainLength: number;
  shareUrl: string;
  theme: ThemeMode;
  readerMode: ReaderMode;
  tocOpen: boolean;
  client: StaticDataClient;
  searchClient?: PagefindClient;
  onSelectJumpNode: (nodeId: string, mode: "open" | "append") => void;
  onChangeReaderMode: (mode: ReaderMode) => void;
  onToggleToc: () => void;
  onToggleTheme: () => void;
  onClearChain: () => void;
}

async function copyTextToClipboard(text: string): Promise<boolean> {
  if (
    typeof navigator !== "undefined" &&
    navigator.clipboard &&
    typeof navigator.clipboard.writeText === "function"
  ) {
    try {
      await navigator.clipboard.writeText(text);
      return true;
    } catch {
      return false;
    }
  }
  return false;
}

export function LibraryHeader({
  chainLength,
  shareUrl,
  theme,
  readerMode,
  tocOpen,
  client,
  searchClient,
  onSelectJumpNode,
  onChangeReaderMode,
  onToggleToc,
  onToggleTheme,
  onClearChain,
}: LibraryHeaderProps) {
  const [copyStatus, setCopyStatus] = useState<"idle" | "copied" | "fallback">(
    "idle",
  );

  useEffect(() => {
    if (copyStatus === "idle") {
      return;
    }
    const timer = window.setTimeout(() => {
      setCopyStatus("idle");
    }, 2200);
    return () => window.clearTimeout(timer);
  }, [copyStatus]);

  const handleCopyStudyLink = async () => {
    const ok = await copyTextToClipboard(shareUrl);
    setCopyStatus(ok ? "copied" : "fallback");
  };

  const nextThemeLabel = theme === "light" ? "Dark Theme" : "Parchment Theme";
  const isStudyMode = readerMode === "study";

  return (
    <header className="library-header">
      <div className="library-header__inner">
        <button
          type="button"
          className="brand-button"
          onClick={onClearChain}
          aria-label="Canon Contextus Home"
        >
          <span className="brand-mark" aria-hidden="true">
            C
          </span>
          <span className="brand-text">
            <span className="brand-title">Canon Contextus</span>
            <span className="brand-subtitle">
              Catholic Digital Library &amp; Cross-Reference Reader
            </span>
          </span>
        </button>

        <JumpSearchBar
          client={client}
          searchClient={searchClient}
          hasActiveChain={isStudyMode && chainLength > 0}
          onSelectNode={onSelectJumpNode}
        />

        <nav className="header-actions" aria-label="Library Controls">
          <div className="mode-switcher" role="group" aria-label="Reader Mode">
            <button
              type="button"
              className={`mode-switcher__btn ${
                readerMode === "read" ? "mode-switcher__btn--active" : ""
              }`}
              aria-pressed={readerMode === "read"}
              onClick={() => onChangeReaderMode("read")}
            >
              Read
            </button>
            <button
              type="button"
              className={`mode-switcher__btn ${
                readerMode === "study" ? "mode-switcher__btn--active" : ""
              }`}
              aria-pressed={readerMode === "study"}
              onClick={() => onChangeReaderMode("study")}
            >
              Study
            </button>
          </div>

          {isStudyMode && chainLength > 0 && (
            <>
              <span className="chain-count-pill">
                {chainLength} {chainLength === 1 ? "card" : "cards"}
              </span>
              <button
                type="button"
                className="btn btn--quiet btn--sm"
                onClick={onClearChain}
              >
                Welcome Shelf
              </button>
            </>
          )}

          <button
            type="button"
            className="btn btn--primary"
            aria-expanded={tocOpen}
            aria-controls="toc-navigation-drawer"
            onClick={onToggleToc}
          >
            Browse Library
          </button>

          {isStudyMode && (
            <button
              type="button"
              className="btn"
              onClick={() => {
                void handleCopyStudyLink();
              }}
              aria-live="polite"
            >
              {copyStatus === "copied"
                ? "Copied Link"
                : copyStatus === "fallback"
                  ? "Link Ready"
                  : "Copy Study Link"}
            </button>
          )}

          <button
            type="button"
            className="btn"
            onClick={onToggleTheme}
            aria-pressed={theme === "dark"}
            aria-label={`Switch to ${nextThemeLabel}`}
          >
            {nextThemeLabel}
          </button>
        </nav>
      </div>
    </header>
  );
}
