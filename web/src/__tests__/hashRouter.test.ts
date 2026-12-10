import { describe, expect, it } from "vitest";
import {
  buildStudyShareUrl,
  isValidCanonicalNodeId,
  parseStudyChainHash,
  serializeStudyChainHash,
  studyChainsEqual,
} from "../lib/hashRouter";

describe("hashRouter", () => {
  it("parses empty and trivial hashes cleanly", () => {
    expect(parseStudyChainHash("")).toEqual([]);
    expect(parseStudyChainHash("#")).toEqual([]);
    expect(parseStudyChainHash("   #   ")).toEqual([]);
  });

  it("parses multi-work pipe-delimited study chains", () => {
    const hash =
      "#douay-rheims:John.6.54|catechism-of-trent:2.4.25|baltimore-catechism:L23.Q905|catechism-ccc:1384";
    expect(parseStudyChainHash(hash)).toEqual([
      "douay-rheims:John.6.54",
      "catechism-of-trent:2.4.25",
      "baltimore-catechism:L23.Q905",
      "catechism-ccc:1384",
    ]);
  });

  it("supports percent-encoded separators and colons", () => {
    const encoded = "#douay-rheims%3AJohn.6.54%7Ccatechism-ccc%3A1384";
    expect(parseStudyChainHash(encoded)).toEqual([
      "douay-rheims:John.6.54",
      "catechism-ccc:1384",
    ]);
  });

  it("filters empty, duplicate, and malformed tokens while preserving order", () => {
    const messy =
      "#|douay-rheims:John.6.54||not-a-node|:missing-work|catechism-ccc:|douay-rheims:../../etc|catechism-ccc:1384|douay-rheims:John.6.54|";
    expect(parseStudyChainHash(messy)).toEqual([
      "douay-rheims:John.6.54",
      "catechism-ccc:1384",
    ]);
  });

  it("validates canonical node ID syntax safely", () => {
    expect(isValidCanonicalNodeId("douay-rheims:Sir.P.1")).toBe(true);
    expect(isValidCanonicalNodeId("baltimore-catechism:L0.Intro")).toBe(true);
    expect(isValidCanonicalNodeId("catechism-ccc:1384")).toBe(true);
    expect(isValidCanonicalNodeId("bad work:123")).toBe(false);
    expect(isValidCanonicalNodeId("douay-rheims:../secret")).toBe(false);
    expect(isValidCanonicalNodeId("missingcolon")).toBe(false);
  });

  it("serializes study chains deterministically without duplicate or invalid IDs", () => {
    expect(serializeStudyChainHash([])).toBe("");
    expect(
      serializeStudyChainHash([
        "douay-rheims:John.6.54",
        "invalid",
        "catechism-of-trent:2.4.25",
        "douay-rheims:John.6.54",
        "catechism-ccc:1384",
      ]),
    ).toBe("#douay-rheims:John.6.54|catechism-of-trent:2.4.25|catechism-ccc:1384");
  });

  it("builds shareable URLs and compares study chains", () => {
    const url = buildStudyShareUrl(
      ["douay-rheims:John.6.54", "catechism-ccc:1384"],
      {
        origin: "https://canoncontextus.org",
        pathname: "/",
        search: "",
      },
    );
    expect(url).toBe(
      "https://canoncontextus.org/#douay-rheims:John.6.54|catechism-ccc:1384",
    );
    expect(
      studyChainsEqual(["douay-rheims:John.6.54"], ["douay-rheims:John.6.54"]),
    ).toBe(true);
    expect(
      studyChainsEqual(["douay-rheims:John.6.54"], ["catechism-ccc:1384"]),
    ).toBe(false);
  });
});
