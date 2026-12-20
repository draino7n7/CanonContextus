import { describe, expect, it, vi } from "vitest";
import {
  createPagefindClient,
  normalizePagefindFragment,
  parseHighlightedExcerpt,
} from "../lib/pagefindClient";
import type { PagefindModule } from "../types/search";

describe("Pagefind static full-text search client", () => {
  it("loads pagefind dynamically once, passes work filters, and maps sub_results to canonical node IDs", async () => {
    const searchMock = vi.fn(async () => ({
      results: [
        {
          id: "doc-1",
          data: async () => ({
            url: "/douay-rheims/John.6.html",
            filters: { work: ["douay-rheims"] },
            meta: {
              title: "John 6",
              work: "douay-rheims",
              chunk: "John.6",
            },
            excerpt: "I am the <mark>bread</mark> <mark>of</mark> <mark>life</mark>.",
            sub_results: [
              {
                title: "John 6",
                url: "/douay-rheims/John.6.html",
                excerpt: "Chapter heading",
              },
              {
                title: "John 6:35",
                url: "/douay-rheims/John.6.html#douay-rheims:John.6.35",
                anchor: {
                  element: "h2",
                  id: "douay-rheims:John.6.35",
                  text: "John 6:35",
                  location: 20,
                },
                excerpt:
                  "I am the <mark>bread</mark> <mark>of</mark> <mark>life</mark>.",
              },
              {
                title: "John 6:48",
                url: "/douay-rheims/John.6.html#douay-rheims:John.6.48",
                anchor: {
                  element: "h2",
                  id: "douay-rheims:John.6.48",
                  text: "John 6:48",
                  location: 42,
                },
                excerpt:
                  "I am the <mark>bread</mark> <mark>of</mark> <mark>life</mark>.",
              },
            ],
          }),
        },
        {
          id: "doc-2",
          data: async () => ({
            url: "/catechism-of-trent/2.4.html",
            filters: { work: ["catechism-of-trent"] },
            meta: {
              title: "The Sacrament of the Eucharist",
              work: "catechism-of-trent",
              chunk: "2.4",
            },
            excerpt: "Eucharist <mark>bread</mark>.",
            sub_results: [
              {
                title: "Trent 2.4.25",
                url: "/catechism-of-trent/2.4.html#catechism-of-trent:2.4.25",
                excerpt: "Christ instituted this <mark>bread</mark>.",
              },
            ],
          }),
        },
      ],
    }));

    const initMock = vi.fn(async () => {});
    const loader = vi.fn(async (): Promise<PagefindModule> => ({
      init: initMock,
      search: searchMock,
    }));

    const pf = createPagefindClient({
      pagefindUrl: "/custom-base/pagefind/pagefind.js",
      loader,
    });

    const outcomeAll = await pf.search("bread of life");
    expect(loader).toHaveBeenCalledTimes(1);
    expect(loader).toHaveBeenCalledWith("/custom-base/pagefind/pagefind.js");
    expect(initMock).toHaveBeenCalledTimes(1);
    expect(searchMock).toHaveBeenCalledWith("bread of life", undefined);
    expect(outcomeAll.status).toBe("ready");
    expect(outcomeAll.hits.map((h) => h.nodeId)).toEqual([
      "douay-rheims:John.6.35",
      "douay-rheims:John.6.48",
      "catechism-of-trent:2.4.25",
    ]);

    await pf.search("bread of life", { workFilter: "baltimore-catechism" });
    expect(loader).toHaveBeenCalledTimes(1);
    expect(searchMock).toHaveBeenLastCalledWith("bread of life", {
      filters: { work: "baltimore-catechism" },
    });

    await pf.search("cibavit", { workFilter: "roman-missal" });
    expect(searchMock).toHaveBeenLastCalledWith("cibavit", {
      filters: { work: "roman-missal" },
    });
  });

  it("assigns canonical workTitle for Roman Missal Pagefind hits", () => {
    const hits = normalizePagefindFragment({
      url: "/roman-missal/corpus_christi.html",
      filters: { work: ["roman-missal"] },
      meta: {
        title: "Feast of Corpus Christi",
        work: "roman-missal",
        chunk: "corpus_christi",
      },
      excerpt: "<mark>Cibavit</mark> eos ex adipe.",
      sub_results: [
        {
          title: "Feast of Corpus Christi: Introit",
          url: "/roman-missal/corpus_christi.html#roman-missal:corpus_christi.introit",
          excerpt: "<mark>Cibavit</mark> eos ex adipe.",
        },
      ],
    });
    expect(hits).toHaveLength(1);
    expect(hits[0].work).toBe("roman-missal");
    expect(hits[0].workTitle).toBe(
      "The Roman Missal (1913/1920 Westminster Edition)",
    );
  });

  it("enforces REQ-ARCH-03 by rejecting any external_copyrighted catechism-ccc fragments", async () => {
    const normalized = normalizePagefindFragment({
      url: "/catechism-ccc/1382-1401.html",
      filters: { work: ["catechism-ccc"] },
      meta: { title: "CCC 1384", work: "catechism-ccc", chunk: "1382-1401" },
      excerpt: "Prohibited <mark>bread</mark>",
      sub_results: [
        {
          title: "CCC 1384",
          url: "/catechism-ccc/1382-1401.html#catechism-ccc:1384",
          excerpt: "Prohibited <mark>bread</mark>",
        },
      ],
    });
    expect(normalized).toEqual([]);

    const pf = createPagefindClient({
      loader: async () => ({
        search: async () => ({
          results: [
            {
              id: "ccc-leak",
              data: async () => ({
                url: "/douay-rheims/John.6.html",
                meta: { title: "Leak", work: "douay-rheims", chunk: "John.6" },
                excerpt: "Leak",
                sub_results: [
                  {
                    title: "CCC 1384",
                    url: "/#catechism-ccc:1384",
                    excerpt: "Prohibited",
                  },
                ],
              }),
            },
          ],
        }),
      }),
    });

    const outcome = await pf.search("bread");
    expect(outcome.status).toBe("ready");
    expect(outcome.hits).toEqual([]);
  });

  it("falls back to weighted_locations and anchors when sub_results lack anchors", () => {
    const normalized = normalizePagefindFragment({
      url: "/douay-rheims/John.6.html",
      filters: { work: ["douay-rheims"] },
      meta: { title: "John 6", work: "douay-rheims,chunk:John.6" },
      excerpt: "I am the <mark>bread</mark> of life.",
      anchors: [
        { element: "article", id: "douay-rheims:John.6.1", text: "", location: 5 },
        { element: "article", id: "douay-rheims:John.6.35", text: "", location: 40 },
      ],
      weighted_locations: [{ weight: 3, balanced_score: 100, location: 45 }],
      sub_results: [
        {
          title: "John 6",
          url: "/douay-rheims/John.6.html",
          excerpt: "I am the <mark>bread</mark> of life.",
        },
      ],
    });
    expect(normalized).toHaveLength(1);
    expect(normalized[0].nodeId).toBe("douay-rheims:John.6.35");
    expect(normalized[0].chunkId).toBe("John.6");
  });

  it("parses <mark> excerpts safely and strips unexpected HTML tags", () => {
    const segments = parseHighlightedExcerpt(
      'I am the <mark>bread</mark> &amp; <script>alert(1)</script><mark>life</mark> &#x27;forever&#39;.',
    );
    expect(segments).toEqual([
      { text: "I am the ", highlighted: false },
      { text: "bread", highlighted: true },
      { text: " & alert(1)", highlighted: false },
      { text: "life", highlighted: true },
      { text: " 'forever'.", highlighted: false },
    ]);
  });

  it("degrades gracefully when /pagefind/pagefind.js is missing in local dev", async () => {
    const loader = vi.fn(async () => {
      throw new Error("404 Not Found: /pagefind/pagefind.js");
    });
    const pf = createPagefindClient({ loader });

    const first = await pf.search("bread of life");
    expect(first.status).toBe("unavailable");
    expect(first.hits).toEqual([]);
    expect(first.message).toMatch(/build:search/i);

    // Subsequent queries do not spam repeated module imports while unavailable
    const second = await pf.search("eucharist");
    expect(second.status).toBe("unavailable");
    expect(loader).toHaveBeenCalledTimes(1);
  });

  it("ranks sub_results with multiple substantive <mark> tokens higher and caps hits per page", async () => {
    const pf = createPagefindClient({
      loader: async () => ({
        search: async () => ({
          results: [
            {
              id: "page-1",
              data: async () => ({
                url: "/douay-rheims/John.6.html",
                filters: { work: ["douay-rheims"] },
                meta: { title: "John 6", work: "douay-rheims", chunk: "John.6" },
                excerpt: "I am the <mark>bread</mark> <mark>of</mark> <mark>life</mark>",
                sub_results: [
                  {
                    title: "John 6:10",
                    url: "/#douay-rheims:John.6.10",
                    excerpt: "the men <mark>of</mark> the place",
                  },
                  {
                    title: "John 6:23",
                    url: "/#douay-rheims:John.6.23",
                    excerpt: "eaten the <mark>bread</mark> <mark>of</mark> thanksgiving",
                  },
                  {
                    title: "John 6:35",
                    url: "/#douay-rheims:John.6.35",
                    excerpt:
                      "I am the <mark>bread</mark> <mark>of</mark> <mark>life</mark>.",
                  },
                  {
                    title: "John 6:48",
                    url: "/#douay-rheims:John.6.48",
                    excerpt:
                      "I am the <mark>bread</mark> <mark>of</mark> <mark>life</mark>.",
                  },
                ],
              }),
            },
            {
              id: "page-2",
              data: async () => ({
                url: "/catechism-of-trent/2.4.html",
                filters: { work: ["catechism-of-trent"] },
                meta: {
                  title: "Eucharist",
                  work: "catechism-of-trent",
                  chunk: "2.4",
                },
                excerpt: "living <mark>bread</mark>",
                sub_results: [
                  {
                    title: "Trent 2.4.25",
                    url: "/#catechism-of-trent:2.4.25",
                    excerpt: "living <mark>bread</mark> <mark>of</mark> <mark>life</mark>",
                  },
                ],
              }),
            },
          ],
        }),
      }),
    });

    const outcome = await pf.search("bread of life");
    expect(outcome.hits.map((h) => h.nodeId)).toEqual([
      "douay-rheims:John.6.35",
      "douay-rheims:John.6.48",
      "douay-rheims:John.6.23",
      "catechism-of-trent:2.4.25",
    ]);
  });
});
