export type ReaderFontSize = "sm" | "md" | "lg" | "xl";

export interface ReaderSettings {
  fontSize: ReaderFontSize;
  showNumbers: boolean;
  showFootnotes: boolean;
}

export const READER_SETTINGS_STORAGE_KEY = "canon-contextus-reader-settings";

export const DEFAULT_READER_SETTINGS: ReaderSettings = {
  fontSize: "md",
  showNumbers: false,
  showFootnotes: true,
};

export const READER_FONT_SIZE_OPTIONS: ReadonlyArray<{
  value: ReaderFontSize;
  label: string;
  shortLabel: string;
}> = [
  { value: "sm", label: "Small", shortLabel: "Sm" },
  { value: "md", label: "Medium", shortLabel: "Md" },
  { value: "lg", label: "Large", shortLabel: "Lg" },
  { value: "xl", label: "Extra Large", shortLabel: "XL" },
];

export function isReaderFontSize(value: unknown): value is ReaderFontSize {
  return value === "sm" || value === "md" || value === "lg" || value === "xl";
}

export function sanitizeReaderSettings(raw: unknown): ReaderSettings {
  if (!raw || typeof raw !== "object") {
    return { ...DEFAULT_READER_SETTINGS };
  }
  const candidate = raw as Record<string, unknown>;
  return {
    fontSize: isReaderFontSize(candidate.fontSize)
      ? candidate.fontSize
      : DEFAULT_READER_SETTINGS.fontSize,
    showNumbers:
      typeof candidate.showNumbers === "boolean"
        ? candidate.showNumbers
        : DEFAULT_READER_SETTINGS.showNumbers,
    showFootnotes:
      typeof candidate.showFootnotes === "boolean"
        ? candidate.showFootnotes
        : DEFAULT_READER_SETTINGS.showFootnotes,
  };
}

export function readStoredReaderSettings(): ReaderSettings {
  try {
    if (typeof window === "undefined" || !("localStorage" in window)) {
      return { ...DEFAULT_READER_SETTINGS };
    }
    const raw = window.localStorage.getItem(READER_SETTINGS_STORAGE_KEY);
    if (!raw) {
      return { ...DEFAULT_READER_SETTINGS };
    }
    const parsed: unknown = JSON.parse(raw);
    return sanitizeReaderSettings(parsed);
  } catch {
    return { ...DEFAULT_READER_SETTINGS };
  }
}

export function getInitialReaderSettings(): ReaderSettings {
  return readStoredReaderSettings();
}

export function persistReaderSettings(settings: ReaderSettings): void {
  try {
    if (typeof window !== "undefined" && "localStorage" in window) {
      window.localStorage.setItem(
        READER_SETTINGS_STORAGE_KEY,
        JSON.stringify(settings),
      );
    }
  } catch {
    // Ignore storage errors in restricted browsing contexts.
  }
}

export function applyReaderSettingsToDocument(settings: ReaderSettings): void {
  if (typeof document === "undefined") {
    return;
  }
  document.documentElement.dataset.readerFontSize = settings.fontSize;
}
