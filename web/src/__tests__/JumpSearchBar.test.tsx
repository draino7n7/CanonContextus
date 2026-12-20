import { fireEvent, render, screen, waitFor } from "@testing-library/react";
import userEvent from "@testing-library/user-event";
import { beforeEach, describe, expect, it, vi } from "vitest";
import App from "../App";
import { createDataClient } from "../data/client";
import { createPagefindClient } from "../lib/pagefindClient";
import {
  createExtendedFixtureMap,
  createFiveWorkFixtureMap,
  createMockFetch,
} from "../test/mockFixtures";
import type { PagefindModule } from "../types/search";

function createMockSearchClient(
  searchImpl?: PagefindModule["search"],
) {
  const defaultSearch: PagefindModule["search"] = async (term, options) => {
    const filterWork = options?.filters?.work;
    const requestedWork = Array.isArray(filterWork)
      ? filterWork[0]
      : filterWork;

    if (!term.toLowerCase().includes("bread")) {
      return { results: [] };
    }

    const candidates = [
      {
        work: "douay-rheims",
        chunk: "John.6",
        pageTitle: "John 6",
        nodeTitle: "John 6:35",
        nodeId: "douay-rheims:John.6.35",
        excerpt:
          "Jesus said to them: I am the <mark>bread</mark> <mark>of</mark> <mark>life</mark>.",
      },
      {
        work: "baltimore-catechism",
        chunk: "L22",
        pageTitle: "Lesson 22: On the Holy Eucharist",
        nodeTitle: "Lesson 22, Q. 845",
        nodeId: "baltimore-catechism:L22.Q845",
        excerpt:
          "under the appearances of <mark>bread</mark> and wine.",
      },
      {
        work: "catechism-of-trent",
        chunk: "2.4",
        pageTitle: "The Sacrament of the Eucharist",
        nodeTitle: "Trent 2.4.25",
        nodeId: "catechism-of-trent:2.4.25",
        excerpt:
          "Christ Our Lord instituted this <mark>bread</mark> at the Last Supper.",
      },
    ];

    const filtered = requestedWork
      ? candidates.filter((c) => c.work === requestedWork)
      : candidates;

    return {
      results: filtered.map((item, idx) => ({
        id: `hit-${idx}`,
        data: async () => ({
          url: `/${item.work}/${item.chunk}.html`,
          filters: { work: [item.work] },
          meta: {
            title: item.pageTitle,
            work: item.work,
            chunk: item.chunk,
          },
          excerpt: item.excerpt,
          sub_results: [
            {
              title: item.nodeTitle,
              url: `/${item.work}/${item.chunk}.html#${item.nodeId}`,
              anchor: {
                element: "h2",
                id: item.nodeId,
                text: item.nodeTitle,
                location: 10,
              },
              excerpt: item.excerpt,
            },
          ],
        }),
      })),
    };
  };

  return createPagefindClient({
    loader: async () => ({
      search: searchImpl ?? defaultSearch,
    }),
  });
}

describe("JumpSearchBar & App Integration", () => {
  beforeEach(() => {
    window.history.replaceState(null, "", "/");
    window.localStorage.clear();
    Object.defineProperty(window, "innerWidth", {
      value: 1440,
      writable: true,
      configurable: true,
    });
  });

  it("supports / and Ctrl+K global shortcuts while ignoring / when typing in another input", async () => {
    const user = userEvent.setup();
    const client = createDataClient({
      baseUrl: "/data/",
      fetchFn: createMockFetch(createExtendedFixtureMap()),
    });

    render(<App client={client} searchClient={createMockSearchClient()} />);
    await screen.findByText("Douay-Rheims Catholic Bible (1899)");

    const searchInput = screen.getByRole("combobox", {
      name: /Citation jump and full-text search/i,
    });

    // "/" focuses search bar from welcome view
    fireEvent.keyDown(document.body, { key: "/" });
    expect(searchInput).toHaveFocus();
    expect(screen.getByText(/Direct Citation Jump/i)).toBeInTheDocument();

    // Escape closes dropdown
    await user.keyboard("{Escape}");
    expect(screen.queryByText(/Direct Citation Jump/i)).not.toBeInTheDocument();

    // Open TOC drawer and focus its filter input; "/" must NOT hijack typing
    await user.click(screen.getByRole("button", { name: "Browse Library" }));
    const tocFilter = await screen.findByRole("searchbox", {
      name: "Filter Table of Contents",
    });
    tocFilter.focus();
    fireEvent.keyDown(tocFilter, { key: "/" });
    expect(tocFilter).toHaveFocus();

    await user.keyboard("{Escape}");

    // Ctrl+K focuses search input cleanly
    fireEvent.keyDown(document.body, { key: "k", ctrlKey: true });
    expect(searchInput).toHaveFocus();
  });

  it("resolves Ps 23:1 disambiguation, toggles Modern/Vulgate schemes, and opens/appends via keyboard", async () => {
    const user = userEvent.setup();
    const client = createDataClient({
      baseUrl: "/data/",
      fetchFn: createMockFetch(createExtendedFixtureMap()),
    });

    render(<App client={client} searchClient={createMockSearchClient()} />);
    await screen.findByText("Douay-Rheims Catholic Bible (1899)");

    const searchInput = screen.getByRole("combobox", {
      name: /Citation jump and full-text search/i,
    });
    await user.click(searchInput);
    await user.type(searchInput, "Ps 23:1");

    expect(
      await screen.findByText(
        "Psalm 22:1 (Douay-Rheims) [from Modern Ps 23:1]",
      ),
    ).toBeInTheDocument();
    expect(
      screen.getByText("Psalm 23:1 (Douay-Rheims Vulgate)"),
    ).toBeInTheDocument();

    // Switch to Vulgate mode -> only Ps 23:1 Vulgate appears
    await user.click(
      screen.getByRole("button", { name: "Vulgate / Douay-Rheims" }),
    );
    expect(
      screen.queryByText("Psalm 22:1 (Douay-Rheims) [from Modern Ps 23:1]"),
    ).not.toBeInTheDocument();
    expect(
      screen.getByText("Psalm 23:1 (Douay-Rheims Vulgate)"),
    ).toBeInTheDocument();

    // Switch back to Auto / Both and open first match via Enter -> douay-rheims:Ps.22.1
    await user.click(screen.getByRole("button", { name: "Auto / Both" }));
    expect(
      await screen.findByText(
        "Psalm 22:1 (Douay-Rheims) [from Modern Ps 23:1]",
      ),
    ).toBeInTheDocument();

    await user.click(searchInput);
    await user.keyboard("{Enter}");

    await waitFor(() => {
      expect(window.location.hash).toBe("#douay-rheims:Ps.22.1");
    });
    expect(await screen.findByText(/The Lord/i)).toBeInTheDocument();

    // Now test ArrowDown + Shift+Enter to append CCC 1384 to the right of active chain
    await user.clear(searchInput);
    await user.type(searchInput, "1384");
    expect(await screen.findByText("CCC 1384")).toBeInTheDocument();

    await user.keyboard("{Shift>}{Enter}{/Shift}");
    await waitFor(() => {
      expect(window.location.hash).toBe(
        "#douay-rheims:Ps.22.1|catechism-ccc:1384",
      );
    });
    expect(
      await screen.findByRole("link", { name: "Read CCC 1384 on Vatican.va" }),
    ).toBeInTheDocument();
  });

  it("handles 1 Kings 16:1 disambiguation and + Card append button", async () => {
    const user = userEvent.setup();
    window.location.hash = "#douay-rheims:John.6.54";

    const client = createDataClient({
      baseUrl: "/data/",
      fetchFn: createMockFetch(createExtendedFixtureMap()),
    });

    render(<App client={client} searchClient={createMockSearchClient()} />);
    await screen.findByText(/Except you eat the flesh of the Son of man/i);

    const searchInput = screen.getByRole("combobox", {
      name: /Citation jump and full-text search/i,
    });
    await user.click(searchInput);
    await user.type(searchInput, "1 Kings 16:1");

    expect(
      await screen.findByText("1 Kings 16:1 (Vulgate / Modern 1 Samuel 16:1)"),
    ).toBeInTheDocument();
    expect(
      screen.getByText("3 Kings 16:1 (Modern 1 Kings 16:1)"),
    ).toBeInTheDocument();

    // Append 3 Kings 16:1 (Modern 1 Kings 16:1) via explicit "+ Card" button
    await user.click(
      screen.getByRole("button", {
        name: "Append 3 Kings 16:1 (Modern 1 Kings 16:1) to study chain",
      }),
    );

    await waitFor(() => {
      expect(window.location.hash).toBe(
        "#douay-rheims:John.6.54|douay-rheims:1Kgs.16.1",
      );
    });
    expect(
      await screen.findByText(/word of the Lord came to Jehu/i),
    ).toBeInTheDocument();
  });

  it("searches public-domain works via Pagefind, filters by work pill, highlights <mark>, and opens hits", async () => {
    const user = userEvent.setup();
    const searchSpy = vi.fn(createMockSearchClient().search);
    void searchSpy;

    const client = createDataClient({
      baseUrl: "/data/",
      fetchFn: createMockFetch(createExtendedFixtureMap()),
    });
    const mockSearch = createMockSearchClient();

    render(<App client={client} searchClient={mockSearch} />);
    await screen.findByText("Douay-Rheims Catholic Bible (1899)");

    const searchInput = screen.getByRole("combobox", {
      name: /Citation jump and full-text search/i,
    });
    await user.click(searchInput);
    await user.type(searchInput, "bread of life");

    expect(await screen.findByText("John 6:35")).toBeInTheDocument();
    expect(screen.getByText("Lesson 22, Q. 845")).toBeInTheDocument();
    expect(screen.getByText("Trent 2.4.25")).toBeInTheDocument();

    // Verify <mark> highlight rendering inside excerpt
    const marks = document.querySelectorAll("mark.jump-search__mark");
    expect(marks.length).toBeGreaterThan(0);

    // Filter to Baltimore Catechism
    await user.click(
      screen.getByRole("button", { name: "Baltimore Catechism" }),
    );
    await waitFor(() => {
      expect(screen.queryByText("John 6:35")).not.toBeInTheDocument();
    });
    expect(screen.getByText("Lesson 22, Q. 845")).toBeInTheDocument();

    // Click result to open in reader
    await user.click(screen.getByText("Lesson 22, Q. 845"));
    await waitFor(() => {
      expect(window.location.hash).toBe("#baltimore-catechism:L22.Q845");
    });
    expect(
      await screen.findByText(/What is the Holy Eucharist/i),
    ).toBeInTheDocument();
  });

  it("keeps citation jumps functional with a graceful notice when Pagefind index is missing", async () => {
    const user = userEvent.setup();
    const client = createDataClient({
      baseUrl: "/data/",
      fetchFn: createMockFetch(createExtendedFixtureMap()),
    });
    const missingSearch = createPagefindClient({
      loader: async () => {
        throw new Error("404 Not Found");
      },
    });

    render(<App client={client} searchClient={missingSearch} />);
    await screen.findByText("Douay-Rheims Catholic Bible (1899)");

    const searchInput = screen.getByRole("combobox", {
      name: /Citation jump and full-text search/i,
    });
    await user.click(searchInput);
    await user.type(searchInput, "John vi. 54");

    // Citation jump still resolves cleanly
    expect(
      await screen.findByText("John 6:54 (Douay-Rheims Vulgate)"),
    ).toBeInTheDocument();
    // Non-crashing Pagefind unavailable status hint appears
    expect(await screen.findByText(/npm run build:search/i)).toBeInTheDocument();

    await user.click(screen.getByText("John 6:54 (Douay-Rheims Vulgate)"));
    await waitFor(() => {
      expect(window.location.hash).toBe("#douay-rheims:John.6.54");
    });
  });

  it("surfaces Roman Missal jump candidates and forwards the roman-missal Pagefind filter pill", async () => {
    const user = userEvent.setup();
    const searchSpy = vi.fn<PagefindModule["search"]>(async (term, options) => {
      const requestedWork = Array.isArray(options?.filters?.work)
        ? options.filters.work[0]
        : options?.filters?.work;
      if (
        term.toLowerCase().includes("cibavit") &&
        (!requestedWork || requestedWork === "roman-missal")
      ) {
        return {
          results: [
            {
              id: "missal-hit-1",
              data: async () => ({
                url: "/roman-missal/corpus_christi.html",
                filters: { work: ["roman-missal"] },
                meta: {
                  title: "Feast of Corpus Christi",
                  work: "roman-missal",
                  chunk: "corpus_christi",
                },
                excerpt: "<mark>Cibavit</mark> eos ex adipe frumenti.",
                sub_results: [
                  {
                    title: "Feast of Corpus Christi: Introit",
                    url: "/roman-missal/corpus_christi.html#roman-missal:corpus_christi.intro",
                    anchor: {
                      element: "h2",
                      id: "roman-missal:corpus_christi.intro",
                      text: "Feast of Corpus Christi: Introit",
                      location: 1,
                    },
                    excerpt: "<mark>Cibavit</mark> eos ex adipe frumenti.",
                  },
                ],
              }),
            },
          ],
        };
      }
      return { results: [] };
    });

    const client = createDataClient({
      baseUrl: "/data/",
      fetchFn: createMockFetch(createFiveWorkFixtureMap()),
    });

    render(
      <App
        client={client}
        searchClient={createMockSearchClient(searchSpy)}
      />,
    );
    await screen.findByText("The Roman Missal (1913/1920 Westminster Edition)");

    const searchInput = screen.getByRole("combobox", {
      name: /Citation jump and full-text search/i,
    });
    await user.click(searchInput);
    await user.type(searchInput, "Missal Aug 15");

    expect(
      await screen.findByText("The Assumption of the B. V. Mary"),
    ).toBeInTheDocument();

    await user.clear(searchInput);
    await user.type(searchInput, "Ordo Canon");
    expect(await screen.findByText("The Canon of the Mass")).toBeInTheDocument();

    // Filter full-text search to Roman Missal and verify Latin hit forwarding
    await user.clear(searchInput);
    await user.click(screen.getByRole("button", { name: "Roman Missal" }));
    await user.type(searchInput, "cibavit");

    expect(
      await screen.findByText("Feast of Corpus Christi: Introit"),
    ).toBeInTheDocument();
    expect(searchSpy).toHaveBeenCalledWith("cibavit", {
      filters: { work: "roman-missal" },
    });

    await user.click(screen.getByText("Feast of Corpus Christi: Introit"));
    await waitFor(() => {
      expect(window.location.hash).toBe("#roman-missal:corpus_christi.intro");
    });
  });
});
