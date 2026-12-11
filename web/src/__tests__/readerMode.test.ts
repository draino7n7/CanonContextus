import { afterEach, beforeEach, describe, expect, it, vi } from "vitest";
import {
  applyReaderModeToDocument,
  getInitialReaderMode,
  isMobileViewport,
  persistReaderMode,
  READER_MODE_STORAGE_KEY,
} from "../lib/readerMode";

describe("readerMode utilities", () => {
  const originalInnerWidth = window.innerWidth;
  const originalMatchMedia = window.matchMedia;

  beforeEach(() => {
    window.localStorage.clear();
    document.documentElement.dataset.readerMode = "";
    Object.defineProperty(window, "innerWidth", {
      value: 1024,
      writable: true,
      configurable: true,
    });
    Object.defineProperty(window, "matchMedia", {
      value: undefined,
      writable: true,
      configurable: true,
    });
  });

  afterEach(() => {
    vi.restoreAllMocks();
    Object.defineProperty(window, "innerWidth", {
      value: originalInnerWidth,
      writable: true,
      configurable: true,
    });
    Object.defineProperty(window, "matchMedia", {
      value: originalMatchMedia,
      writable: true,
      configurable: true,
    });
  });

  it("defaults to read on mobile viewports (<= 767px) and study on desktop (> 767px)", () => {
    Object.defineProperty(window, "innerWidth", {
      value: 390,
      writable: true,
      configurable: true,
    });
    expect(isMobileViewport()).toBe(true);
    expect(getInitialReaderMode()).toBe("read");

    Object.defineProperty(window, "innerWidth", {
      value: 767,
      writable: true,
      configurable: true,
    });
    expect(isMobileViewport()).toBe(true);
    expect(getInitialReaderMode()).toBe("read");

    Object.defineProperty(window, "innerWidth", {
      value: 768,
      writable: true,
      configurable: true,
    });
    expect(isMobileViewport()).toBe(false);
    expect(getInitialReaderMode()).toBe("study");

    Object.defineProperty(window, "innerWidth", {
      value: 1440,
      writable: true,
      configurable: true,
    });
    expect(isMobileViewport()).toBe(false);
    expect(getInitialReaderMode()).toBe("study");
  });

  it("uses matchMedia when available and falls back cleanly", () => {
    const matchMediaMock = vi.fn().mockImplementation((query: string) => ({
      matches: query.includes("767px"),
      media: query,
      onchange: null,
      addListener: vi.fn(),
      removeListener: vi.fn(),
      addEventListener: vi.fn(),
      removeEventListener: vi.fn(),
      dispatchEvent: vi.fn(),
    }));

    Object.defineProperty(window, "matchMedia", {
      value: matchMediaMock,
      writable: true,
      configurable: true,
    });

    expect(isMobileViewport()).toBe(true);
    expect(getInitialReaderMode()).toBe("read");
    expect(matchMediaMock).toHaveBeenCalledWith("(max-width: 767px)");
  });

  it("honors explicit localStorage preference over viewport width and ignores invalid values", () => {
    Object.defineProperty(window, "innerWidth", {
      value: 390,
      writable: true,
      configurable: true,
    });
    window.localStorage.setItem(READER_MODE_STORAGE_KEY, "study");
    expect(getInitialReaderMode()).toBe("study");

    Object.defineProperty(window, "innerWidth", {
      value: 1440,
      writable: true,
      configurable: true,
    });
    window.localStorage.setItem(READER_MODE_STORAGE_KEY, "read");
    expect(getInitialReaderMode()).toBe("read");

    window.localStorage.setItem(READER_MODE_STORAGE_KEY, "unknown-mode");
    expect(getInitialReaderMode()).toBe("study");
  });

  it("persists reader mode and applies dataset attribute safely even when localStorage throws", () => {
    persistReaderMode("read");
    expect(window.localStorage.getItem(READER_MODE_STORAGE_KEY)).toBe("read");

    applyReaderModeToDocument("read");
    expect(document.documentElement.dataset.readerMode).toBe("read");

    applyReaderModeToDocument("study");
    expect(document.documentElement.dataset.readerMode).toBe("study");

    const getSpy = vi
      .spyOn(Storage.prototype, "getItem")
      .mockImplementation(() => {
        throw new Error("SecurityError");
      });
    const setSpy = vi
      .spyOn(Storage.prototype, "setItem")
      .mockImplementation(() => {
        throw new Error("QuotaExceededError");
      });

    expect(() => getInitialReaderMode()).not.toThrow();
    expect(() => persistReaderMode("study")).not.toThrow();
    expect(getSpy).toHaveBeenCalled();
    expect(setSpy).toHaveBeenCalled();
  });
});
