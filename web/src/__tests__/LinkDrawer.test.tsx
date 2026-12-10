import { render, screen, waitFor, within } from "@testing-library/react";
import userEvent from "@testing-library/user-event";
import { beforeEach, describe, expect, it } from "vitest";
import App from "../App";
import { createDataClient } from "../data/client";
import {
  createExtendedFixtureMap,
  createMockFetch,
} from "../test/mockFixtures";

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
});
