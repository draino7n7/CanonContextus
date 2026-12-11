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
  });

  afterEach(() => {
    vi.restoreAllMocks();
  });

  it("returns default Read Mode preferences when localStorage is empty", () => {
    expect(getInitialReaderSettings()).toEqual({
      fontSize: "md",
      showNumbers: false,
      showFootnotes: true,
    });
  });

  it("persists and reloads valid settings under canon-contextus-reader-settings", () => {
    const custom = {
      fontSize: "lg" as const,
      showNumbers: true,
      showFootnotes: false,
    };
    persistReaderSettings(custom);

    expect(
      window.localStorage.getItem(READER_SETTINGS_STORAGE_KEY),
    ).toBe(JSON.stringify(custom));
    expect(readStoredReaderSettings()).toEqual(custom);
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
      }),
    );
    expect(readStoredReaderSettings()).toEqual({
      fontSize: "md",
      showNumbers: false,
      showFootnotes: false,
    });

    expect(sanitizeReaderSettings(null)).toEqual(DEFAULT_READER_SETTINGS);
  });

  it("degrades safely when localStorage throws and applies fontSize to document", () => {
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
      }),
    ).not.toThrow();

    applyReaderSettingsToDocument({
      fontSize: "xl",
      showNumbers: true,
      showFootnotes: false,
    });
    expect(document.documentElement.dataset.readerFontSize).toBe("xl");
  });
});
