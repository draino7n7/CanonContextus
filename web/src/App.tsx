import { useEffect, useState } from "react";
import { CardDeck } from "./components/CardDeck";
import { LibraryFooter } from "./components/LibraryFooter";
import { LibraryHeader } from "./components/LibraryHeader";
import { ReadBookFrame } from "./components/ReadBookFrame";
import { TocDrawer } from "./components/TocDrawer";
import { WelcomeShelf } from "./components/WelcomeShelf";
import { dataClient, type StaticDataClient } from "./data/client";
import type { PagefindClient } from "./lib/pagefindClient";
import {
  applyReaderModeToDocument,
  getInitialReaderMode,
  persistReaderMode,
  type ReaderMode,
} from "./lib/readerMode";
import {
  applyReaderSettingsToDocument,
  getInitialReaderSettings,
  persistReaderSettings,
  type ReaderSettings,
} from "./lib/readerSettings";
import {
  applyThemeToDocument,
  getInitialTheme,
  persistTheme,
  type ThemeMode,
} from "./lib/theme";
import { useStudyChain } from "./lib/useStudyChain";
import type { CatalogData } from "./types/corpus";

export interface AppProps {
  client?: StaticDataClient;
  searchClient?: PagefindClient;
}

export function App({ client = dataClient, searchClient }: AppProps) {
  const studyChain = useStudyChain();
  const [theme, setTheme] = useState<ThemeMode>(() => getInitialTheme());
  const [readerMode, setReaderMode] = useState<ReaderMode>(() =>
    getInitialReaderMode(),
  );
  const [readerSettings, setReaderSettings] = useState<ReaderSettings>(() =>
    getInitialReaderSettings(),
  );
  const [catalog, setCatalog] = useState<CatalogData | null>(null);
  const [loadingCatalog, setLoadingCatalog] = useState<boolean>(true);
  const [catalogError, setCatalogError] = useState<string | null>(null);
  const [tocOpen, setTocOpen] = useState<boolean>(false);
  const [tocSelectedWork, setTocSelectedWork] = useState<string>("douay-rheims");

  useEffect(() => {
    applyThemeToDocument(theme);
    persistTheme(theme);
  }, [theme]);

  useEffect(() => {
    applyReaderModeToDocument(readerMode);
  }, [readerMode]);

  useEffect(() => {
    applyReaderSettingsToDocument(readerSettings);
  }, [readerSettings]);

  useEffect(() => {
    let cancelled = false;
    setLoadingCatalog(true);
    setCatalogError(null);

    client
      .getCatalog()
      .then((loaded) => {
        if (cancelled) {
          return;
        }
        setCatalog(loaded);
        setLoadingCatalog(false);
      })
      .catch((err: unknown) => {
        if (cancelled) {
          return;
        }
        const message =
          err instanceof Error ? err.message : "Failed to load catalog.json";
        setCatalogError(message);
        setLoadingCatalog(false);
      });

    return () => {
      cancelled = true;
    };
  }, [client]);

  const handleToggleTheme = () => {
    setTheme((prev) => (prev === "light" ? "dark" : "light"));
  };

  const handleChangeReaderMode = (nextMode: ReaderMode) => {
    setReaderMode(nextMode);
    persistReaderMode(nextMode);
  };

  const handleChangeReaderSettings = (nextSettings: ReaderSettings) => {
    setReaderSettings(nextSettings);
    persistReaderSettings(nextSettings);
  };

  const handleBrowseWork = (work: string) => {
    setTocSelectedWork(work);
    setTocOpen(true);
  };

  const handleSelectNode = (nodeId: string, mode: "open" | "append") => {
    if (
      mode === "append" &&
      readerMode === "study" &&
      studyChain.chain.length > 0
    ) {
      studyChain.appendNode(nodeId);
      return;
    }
    studyChain.openSingle(nodeId);
  };

  return (
    <div className="app-shell">
      <LibraryHeader
        chainLength={studyChain.chain.length}
        shareUrl={studyChain.shareUrl}
        theme={theme}
        readerMode={readerMode}
        tocOpen={tocOpen}
        client={client}
        searchClient={searchClient}
        onSelectJumpNode={handleSelectNode}
        onChangeReaderMode={handleChangeReaderMode}
        onToggleToc={() => setTocOpen((prev) => !prev)}
        onToggleTheme={handleToggleTheme}
        onClearChain={studyChain.clearChain}
      />

      <main className="app-main">
        {studyChain.chain.length === 0 ? (
          <WelcomeShelf
            catalog={catalog}
            catalogError={catalogError}
            loadingCatalog={loadingCatalog}
            readerMode={readerMode}
            onOpenChain={studyChain.openChain}
            onOpenSingle={studyChain.openSingle}
            onBrowseWork={handleBrowseWork}
            onSwitchMode={handleChangeReaderMode}
          />
        ) : readerMode === "read" ? (
          <ReadBookFrame
            chain={studyChain.chain}
            activeIndex={studyChain.activeIndex}
            client={client}
            readerSettings={readerSettings}
            onChangeReaderSettings={handleChangeReaderSettings}
            onOpenToc={handleBrowseWork}
            onReplaceNode={studyChain.replaceCardNode}
            onOpenAfterCard={studyChain.openAfterCard}
            onCloseCard={studyChain.closeCard}
            onClearChain={studyChain.clearChain}
            onReturnToStudyMode={() => handleChangeReaderMode("study")}
          />
        ) : (
          <CardDeck
            chain={studyChain.chain}
            activeIndex={studyChain.activeIndex}
            client={client}
            readerSettings={readerSettings}
            onChangeReaderSettings={handleChangeReaderSettings}
            onActivate={studyChain.setActiveIndex}
            onCloseCard={studyChain.closeCard}
            onReplaceNode={studyChain.replaceCardNode}
            onOpenAfterCard={studyChain.openAfterCard}
            onClearChain={studyChain.clearChain}
          />
        )}
      </main>

      <LibraryFooter />

      <TocDrawer
        isOpen={tocOpen}
        client={client}
        works={catalog?.works ?? []}
        selectedWork={tocSelectedWork}
        hasActiveChain={readerMode === "study" && studyChain.chain.length > 0}
        onSelectWork={setTocSelectedWork}
        onSelectNode={handleSelectNode}
        onClose={() => setTocOpen(false)}
      />
    </div>
  );
}

export default App;
