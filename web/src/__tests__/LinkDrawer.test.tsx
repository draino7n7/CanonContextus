import { render, screen, waitFor, within } from "@testing-library/react";
import userEvent from "@testing-library/user-event";
import { beforeEach, describe, expect, it } from "vitest";
import App from "../App";
import { createDataClient } from "../data/client";
import {
  createExtendedFixtureMap,
  createFiveWorkFixtureMap,
  createMockFetch,
} from "../test/mockFixtures";
import type { ChunkLinksData } from "../types/corpus";

describe("Lazy-Loaded Interactive Citation & Backlink Drawer", () => {
  beforeEach(() => {
    window.history.replaceState(null, "", "/");
    window.localStorage.clear();
  });

  it("defers fetching links/<work>/<chunk>.json until badge click, separates Cited By vs Outgoing, prioritizes Catechisms, and opens peer in k+1", async () => {
    const user = userEvent.setup();
    const calls: string[] = [];
    window.location.hash = "#douay-rheims:Ps.22.1";

    const client = createDataClient({
      baseUrl: "/data/",
      fetchFn: createMockFetch(createExtendedFixtureMap(), calls),
    });

    render(<App client={client} />);

    expect(
      await screen.findByText("Psalm 22 (Modern Ps 23)"),
    ).toBeInTheDocument();

    // Critical invariant: ZERO links/*.json fetches during initial chunk card render!
    expect(calls.some((url) => url.includes("/links/"))).toBe(false);

    // Click verse connection badge for Psalm 22:1
    const verseBadge = screen.getByRole("button", {
      name: /Connections for Psalm 22:1 \(Modern Ps 23:1\): 2 outgoing, 2 backlinks/i,
    });
    await user.click(verseBadge);

    // Now links/douay-rheims/Ps.22.json is fetched lazily
    await waitFor(() => {
      expect(calls).toContain("/data/links/douay-rheims/Ps.22.json");
    });

    const drawer = await screen.findByRole("region", {
      name: /Connections for Psalm 22:1/i,
    });

    // Separate Cited By (Backlinks) and Outgoing Citations headings
    expect(
      within(drawer).getByRole("heading", { name: "Cited By (Backlinks) (2)" }),
    ).toBeInTheDocument();
    expect(
      within(drawer).getByRole("heading", { name: "Outgoing Citations (2)" }),
    ).toBeInTheDocument();

    // Verify Catechism/Magisterial links appear BEFORE TSK Scripture cross-references in DOM order!
    const peerButtons = within(drawer)
      .getAllByRole("button")
      .filter((btn) => btn.classList.contains("link-peer-card__trigger"));
    // Backlinks: Trent 2.4.25 (priority 0) must come before 1 Kings 16:1 (priority 3),
    // even though mock fixture placed 1Sam.16.1 first in raw JSON!
    expect(peerButtons[0]).toHaveTextContent("Trent 2.4.25");
    expect(peerButtons[1]).toHaveTextContent("1 Kings 16:1 (Modern 1 Sm 16:1)");
    // Outgoing: CCC 1384 (priority 2) must come before John 6:54 (priority 3)!
    expect(peerButtons[2]).toHaveTextContent("CCC 1384");
    expect(peerButtons[3]).toHaveTextContent("John 6:54 (Modern Jn 6:53)");

    // Public-domain snippets render; CCC peer has zero prose and valid Vatican.va link
    expect(
      within(drawer).getByText(/instituted this/i),
    ).toBeInTheDocument();
    expect(
      within(drawer).getByText("External Citation Index (zero prose stored)"),
    ).toBeInTheDocument();
    const vaticanExt = within(drawer).getByRole("link", {
      name: "Open CCC 1384 on Vatican.va",
    });
    expect(vaticanExt).toHaveAttribute(
      "href",
      "https://www.vatican.va/archive/ENG0015/__P42.HTM",
    );
    expect(vaticanExt).toHaveAttribute("target", "_blank");
    expect(vaticanExt).toHaveAttribute("rel", "noopener noreferrer");

    // Direction tabs filter Cited By vs Outgoing cleanly
    await user.click(
      within(drawer).getByRole("button", { name: /^Cited By \(2\)$/i }),
    );
    expect(
      within(drawer).queryByRole("heading", { name: /Outgoing Citations/i }),
    ).not.toBeInTheDocument();
    await user.click(
      within(drawer).getByRole("button", { name: /^Both \(4\)$/i }),
    );

    // Work filter pills work cleanly
    await user.click(
      within(drawer).getByRole("button", {
        name: /Catechisms & Magisterium \(2\)/i,
      }),
    );
    expect(
      within(drawer).getByRole("heading", { name: "Cited By (Backlinks) (1)" }),
    ).toBeInTheDocument();
    expect(
      within(drawer).getByRole("heading", { name: "Outgoing Citations (1)" }),
    ).toBeInTheDocument();

    // Reset filter and click Trent 2.4.25 to open it in card k + 1
    await user.click(
      within(drawer).getByRole("button", { name: /All Works \(4\)/i }),
    );
    await user.click(
      within(drawer).getByRole("button", { name: /Trent 2\.4\.25/i }),
    );

    await waitFor(() => {
      expect(window.location.hash).toBe(
        "#douay-rheims:Ps.22.1|catechism-of-trent:2.4.25",
      );
    });
    expect(
      await screen.findByRole("heading", {
        name: "The Sacrament of the Eucharist",
      }),
    ).toBeInTheDocument();
  });

  it("handles chapter-level backlink node IDs (douay-rheims:Ps.22)", async () => {
    const user = userEvent.setup();
    window.location.hash = "#douay-rheims:Ps.22.1";

    const client = createDataClient({
      baseUrl: "/data/",
      fetchFn: createMockFetch(createExtendedFixtureMap()),
    });

    render(<App client={client} />);

    const chapterTrigger = await screen.findByRole("button", {
      name: "Chapter Cited By (1)",
    });
    await user.click(chapterTrigger);

    const drawer = await screen.findByRole("region", {
      name: /Connections for Psalm 22 \(Modern Ps 23\)/i,
    });
    expect(
      within(drawer).getByRole("heading", { name: "Cited By (Backlinks) (1)" }),
    ).toBeInTheDocument();
    expect(within(drawer).getByText("CCC 1384")).toBeInTheDocument();
    expect(
      within(drawer).getByText(/Cited as: Psalm 23/i),
    ).toBeInTheDocument();
  });

  it("displays loading and error retry states when links fetch fails then recovers", async () => {
    const user = userEvent.setup();
    const fixtures = createExtendedFixtureMap();
    let linkRequests = 0;

    const client = createDataClient({
      baseUrl: "/data/",
      fetchFn: async (input) => {
        const url = typeof input === "string" ? input : input.toString();
        if (url === "/data/links/douay-rheims/Ps.22.json") {
          linkRequests += 1;
          if (linkRequests === 1) {
            return new Response("Server Error", {
              status: 500,
              statusText: "Internal Server Error",
            });
          }
        }
        return createMockFetch(fixtures)(input);
      },
    });

    window.location.hash = "#douay-rheims:Ps.22.1";
    render(<App client={client} />);

    const verseBadge = await screen.findByRole("button", {
      name: /Connections for Psalm 22:1/i,
    });
    await user.click(verseBadge);

    const alert = await screen.findByRole("alert");
    expect(alert).toHaveTextContent(/500/i);

    await user.click(screen.getByRole("button", { name: "Retry" }));

    expect(
      await screen.findByRole("heading", { name: "Cited By (Backlinks) (2)" }),
    ).toBeInTheDocument();
    expect(linkRequests).toBe(2);
  });

  it("prioritizes roman-missal correctly and filters cleanly via the Roman Missal work pill", async () => {
    const user = userEvent.setup();
    const fixtures = createFiveWorkFixtureMap();
    const fiveWorkLinks: ChunkLinksData = {
      schema_version: "1.0.0",
      work: "douay-rheims",
      work_title: "Douay-Rheims Catholic Bible (1899)",
      text_status: "public_domain",
      chunk_id: "John.6",
      outgoing_count: 1,
      backlink_count: 4,
      outgoing: {
        "douay-rheims:John.6.54": [
          {
            target: "douay-rheims:John.5.1",
            target_work: "douay-rheims",
            target_work_title: "Douay-Rheims Catholic Bible (1899)",
            target_text_status: "public_domain",
            target_chunk_id: "John.5",
            target_label: "John 5:1",
            target_breadcrumb: "John > John 5",
            relationship: "cross_reference",
            origin: "standalone_link_set",
            snippet: "After these things was a festival day of the Jews.",
          },
        ],
      },
      backlinks: {
        "douay-rheims:John.6.54": [
          {
            source: "catechism-ccc:1384",
            source_work: "catechism-ccc",
            source_work_title: "Catechism of the Catholic Church (1992 Citation Index)",
            source_text_status: "external_copyrighted",
            source_chunk_id: "1382-1401",
            source_label: "CCC 1384",
            source_breadcrumb: "Part II > VI. The Paschal Banquet",
            relationship: "citation",
            origin: "inline_citation",
            external_url: "https://www.vatican.va/archive/ENG0015/__P42.HTM",
          },
          {
            source: "roman-missal:corpus_christi.gospel",
            source_work: "roman-missal",
            source_work_title: "The Roman Missal (1913/1920 Westminster Edition)",
            source_text_status: "public_domain",
            source_chunk_id: "corpus_christi",
            source_label: "Feast of Corpus Christi: Gospel",
            source_breadcrumb: "Proper of the Season > Feast of Corpus Christi",
            relationship: "citation",
            origin: "inline_citation",
            snippet: "My Flesh is meat indeed, and my Blood is drink indeed.",
          },
          {
            source: "baltimore-catechism:L23.Q905",
            source_work: "baltimore-catechism",
            source_work_title: "Baltimore Catechism No. 3 (1885)",
            source_text_status: "public_domain",
            source_chunk_id: "L23",
            source_label: "Lesson 23, Q. 905",
            source_breadcrumb: "Lesson 23",
            relationship: "citation",
            origin: "inline_citation",
            snippet: "To receive Holy Communion worthily...",
          },
          {
            source: "catechism-of-trent:2.4.25",
            source_work: "catechism-of-trent",
            source_work_title: "Catechism of the Council of Trent (1923)",
            source_text_status: "public_domain",
            source_chunk_id: "2.4",
            source_label: "Trent 2.4.25",
            source_breadcrumb: "Part II > The Sacrament of the Eucharist",
            relationship: "citation",
            origin: "inline_citation",
            snippet: "Christ Our Lord instituted this Sacrament.",
          },
        ],
      },
    };
    const johnChunk = fixtures["/data/chunks/douay-rheims/John.6.json"] as {
      nodes: Array<{ backlink_count: number; outgoing_count: number }>;
    };
    fixtures["/data/chunks/douay-rheims/John.6.json"] = {
      ...johnChunk,
      backlink_count: 4,
      outgoing_count: 1,
      nodes: johnChunk.nodes.map((n) => ({
        ...n,
        backlink_count: 4,
        outgoing_count: 1,
      })),
    };
    fixtures["/data/links/douay-rheims/John.6.json"] = fiveWorkLinks;

    window.location.hash = "#douay-rheims:John.6.54";
    const client = createDataClient({
      baseUrl: "/data/",
      fetchFn: createMockFetch(fixtures),
    });

    render(<App client={client} />);

    const badge = await screen.findByRole("button", {
      name: /Connections for John 6:54/i,
    });
    await user.click(badge);

    const drawer = await screen.findByRole("region", {
      name: /Connections for John 6:54/i,
    });

    // Priority order: Trent (0), Baltimore (1), Roman Missal (2), CCC (3), Douay-Rheims (4)
    const peerButtons = within(drawer)
      .getAllByRole("button")
      .filter((btn) => btn.classList.contains("link-peer-card__trigger"));
    expect(peerButtons[0]).toHaveTextContent("Trent 2.4.25");
    expect(peerButtons[1]).toHaveTextContent("Lesson 23, Q. 905");
    expect(peerButtons[2]).toHaveTextContent("Feast of Corpus Christi: Gospel");
    expect(peerButtons[3]).toHaveTextContent("CCC 1384");
    expect(peerButtons[4]).toHaveTextContent("John 5:1");

    // Roman Missal work filter pill isolates the liturgical link
    const missalPill = within(drawer).getByRole("button", {
      name: "Roman Missal (1)",
    });
    expect(missalPill).toHaveClass("filter-pill--magisterial");
    await user.click(missalPill);

    expect(
      within(drawer).getByRole("heading", { name: "Cited By (Backlinks) (1)" }),
    ).toBeInTheDocument();
    expect(
      within(drawer).getByRole("heading", { name: "Outgoing Citations (0)" }),
    ).toBeInTheDocument();
    expect(
      within(drawer).getByText("Feast of Corpus Christi: Gospel"),
    ).toBeInTheDocument();
    expect(within(drawer).queryByText("Trent 2.4.25")).not.toBeInTheDocument();
  });
});
