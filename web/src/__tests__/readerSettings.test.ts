import { afterEach, beforeEach, describe, expect, it, vi } from "vitest";
import {
  applyReaderSettingsToDocument,
  DEFAULT_READER_SETTINGS,
  getInitialReaderSettings,
  persistReaderSettings,
  READER_SETTINGS_STORAGE_KEY,
  readStoredReaderSettings,
  sanitizeReaderSettings,
} from "../lib/readerSettings";

describe("readerSettings", () => {
  beforeEach(() => {
    window.localStorage.clear();
    document.documentElement.dataset.readerFontSize = "";
    document.documentElement.dataset.missalLanguage = "";
  });

  afterEach(() => {
    vi.restoreAllMocks();
  });

  it("returns default Read Mode preferences when localStorage is empty", () => {
    expect(getInitialReaderSettings()).toEqual({
      fontSize: "md",
      showNumbers: false,
      showFootnotes: true,
      missalLanguage: "bilingual",
    });
  });

  it("persists and reloads valid settings under canon-contextus-reader-settings", () => {
    const custom = {
      fontSize: "lg" as const,
      showNumbers: true,
      showFootnotes: false,
      missalLanguage: "latin" as const,
    };
    persistReaderSettings(custom);

    expect(
      window.localStorage.getItem(READER_SETTINGS_STORAGE_KEY),
    ).toBe(JSON.stringify(custom));
    expect(readStoredReaderSettings()).toEqual(custom);

    const english = {
      ...custom,
      missalLanguage: "english" as const,
    };
    persistReaderSettings(english);
    expect(readStoredReaderSettings()).toEqual(english);
  });

  it("migrates legacy stored settings without missalLanguage gracefully", () => {
    const legacy = {
      fontSize: "lg",
      showNumbers: true,
      showFootnotes: false,
    };
    window.localStorage.setItem(
      READER_SETTINGS_STORAGE_KEY,
      JSON.stringify(legacy),
    );

    expect(readStoredReaderSettings()).toEqual({
      fontSize: "lg",
      showNumbers: true,
      showFootnotes: false,
      missalLanguage: "bilingual",
    });
    expect(sanitizeReaderSettings(legacy)).toEqual({
      fontSize: "lg",
      showNumbers: true,
      showFootnotes: false,
      missalLanguage: "bilingual",
    });
  });

  it("sanitizes invalid or partial stored JSON safely", () => {
    window.localStorage.setItem(READER_SETTINGS_STORAGE_KEY, "{not-valid-json");
    expect(readStoredReaderSettings()).toEqual(DEFAULT_READER_SETTINGS);

    window.localStorage.setItem(
      READER_SETTINGS_STORAGE_KEY,
      JSON.stringify({
        fontSize: "huge",
        showNumbers: "yes",
        showFootnotes: false,
        missalLanguage: "greek",
      }),
    );
    expect(readStoredReaderSettings()).toEqual({
      fontSize: "md",
      showNumbers: false,
      showFootnotes: false,
      missalLanguage: "bilingual",
    });

    expect(sanitizeReaderSettings({ missalLanguage: 123 })).toEqual(
      DEFAULT_READER_SETTINGS,
    );
    expect(sanitizeReaderSettings(null)).toEqual(DEFAULT_READER_SETTINGS);
  });

  it("degrades safely when localStorage throws and applies fontSize and missalLanguage to document", () => {
    vi.spyOn(Storage.prototype, "getItem").mockImplementation(() => {
      throw new Error("Storage disabled");
    });
    vi.spyOn(Storage.prototype, "setItem").mockImplementation(() => {
      throw new Error("Storage disabled");
    });

    expect(getInitialReaderSettings()).toEqual(DEFAULT_READER_SETTINGS);
    expect(() =>
      persistReaderSettings({
        fontSize: "xl",
        showNumbers: true,
        showFootnotes: true,
        missalLanguage: "latin",
      }),
    ).not.toThrow();

    applyReaderSettingsToDocument({
      fontSize: "xl",
      showNumbers: true,
      showFootnotes: false,
      missalLanguage: "latin",
    });
    expect(document.documentElement.dataset.readerFontSize).toBe("xl");
    expect(document.documentElement.dataset.missalLanguage).toBe("latin");
  });
});
