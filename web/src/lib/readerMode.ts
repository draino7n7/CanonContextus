export type ReaderMode = "read" | "study";

export const READER_MODE_STORAGE_KEY = "canon-contextus-reader-mode";
export const MOBILE_VIEWPORT_MAX_WIDTH = 767;

export function readStoredReaderMode(): ReaderMode | null {
  try {
    if (typeof window === "undefined" || !("localStorage" in window)) {
      return null;
    }
    const stored = window.localStorage.getItem(READER_MODE_STORAGE_KEY);
    return stored === "read" || stored === "study" ? stored : null;
  } catch {
    return null;
  }
}

export function isMobileViewport(): boolean {
  if (typeof window === "undefined") {
    return false;
  }
  if (typeof window.matchMedia === "function") {
    const queryResult = window.matchMedia(
      `(max-width: ${MOBILE_VIEWPORT_MAX_WIDTH}px)`,
    );
    if (queryResult && typeof queryResult.matches === "boolean") {
      return queryResult.matches;
    }
  }
  return window.innerWidth <= MOBILE_VIEWPORT_MAX_WIDTH;
}

export function getInitialReaderMode(): ReaderMode {
  const stored = readStoredReaderMode();
  if (stored !== null) {
    return stored;
  }
  return isMobileViewport() ? "read" : "study";
}

export function persistReaderMode(mode: ReaderMode): void {
  try {
    if (typeof window !== "undefined" && "localStorage" in window) {
      window.localStorage.setItem(READER_MODE_STORAGE_KEY, mode);
    }
  } catch {
    // Ignore storage errors in restricted browsing contexts.
  }
}

export function applyReaderModeToDocument(mode: ReaderMode): void {
  if (typeof document === "undefined") {
    return;
  }
  document.documentElement.dataset.readerMode = mode;
}
