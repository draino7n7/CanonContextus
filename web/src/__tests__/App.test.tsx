import { act, fireEvent, render, screen, waitFor } from "@testing-library/react";
import userEvent from "@testing-library/user-event";
import { beforeEach, describe, expect, it, vi } from "vitest";
import App from "../App";
import { createDataClient } from "../data/client";
import { formatReleaseTag, REPOSITORY_URL } from "../lib/releaseVersion";
import {
  createFiveWorkFixtureMap,
  createFixtureMap,
  createMockFetch,
} from "../test/mockFixtures";

describe("Reader Shell App", () => {
  beforeEach(() => {
    window.history.replaceState(null, "", "/");
    window.localStorage.clear();
    document.documentElement.dataset.theme = "";
    document.documentElement.dataset.readerMode = "";
  });

  it("renders welcome shelf on empty hash with all 4 Wave 1 works and starter chains", async () => {
    const client = createDataClient({
      baseUrl: "/data/",
      fetchFn: createMockFetch(createFixtureMap()),
    });

    render(<App client={client} />);

    expect(
      await screen.findByText("Douay-Rheims Catholic Bible (1899)"),
    ).toBeInTheDocument();
    expect(
      screen.getByText("Baltimore Catechism No. 3 (1885)"),
    ).toBeInTheDocument();
    expect(
      screen.getByText("Catechism of the Council of Trent (1923)"),
    ).toBeInTheDocument();
    expect(
      screen.getByText(
        "Catechism of the Catholic Church (1992 Citation Index)",
      ),
    ).toBeInTheDocument();
    expect(screen.getByText("390,612")).toBeInTheDocument();
    expect(
      screen.getByRole("link", { name: "Vatican.va Index" }),
    ).toHaveAttribute(
      "href",
      "https://www.vatican.va/archive/ENG0015/_INDEX.HTM",
    );
    expect(
      screen.getByRole("link", { name: "GitHub Repository" }),
    ).toHaveAttribute("href", "https://github.com/draino7n7/CanonContextus");
    expect(
      screen.getByRole("link", { name: "contact@canoncontextus.org" }),
    ).toHaveAttribute("href", "mailto:contact@canoncontextus.org");

    const expectedTag = formatReleaseTag(__APP_VERSION__);
    const releaseLink = screen.getByRole("link", { name: expectedTag });
    expect(releaseLink).toHaveAttribute(
      "href",
      `${REPOSITORY_URL}/releases/tag/${expectedTag}`,
    );
    expect(releaseLink).toHaveAttribute("target", "_blank");
    expect(releaseLink).toHaveAttribute("rel", "noopener noreferrer");

    if (!__APP_IS_EXACT_RELEASE__ && __APP_COMMIT_SHA__.length >= 7) {
      const shortSha = __APP_COMMIT_SHA__.slice(0, 7);
      const commitLink = screen.getByRole("link", {
        name: `Deployed commit ${shortSha} on GitHub`,
      });
      expect(commitLink).toHaveTextContent(`(${shortSha})`);
      expect(commitLink).toHaveAttribute(
        "href",
        `${REPOSITORY_URL}/commit/${__APP_COMMIT_SHA__}`,
      );
      expect(commitLink).toHaveAttribute("target", "_blank");
      expect(commitLink).toHaveAttribute("rel", "noopener noreferrer");
    }
  });

  it("toggles parchment light and dark themes and persists selection", async () => {
    const user = userEvent.setup();
    const meta = document.createElement("meta");
    meta.name = "theme-color";
    meta.content = "#7B1E26";
    document.head.appendChild(meta);

    const client = createDataClient({
      baseUrl: "/data/",
      fetchFn: createMockFetch(createFixtureMap()),
    });

    try {
      render(<App client={client} />);
      await screen.findByText("Douay-Rheims Catholic Bible (1899)");

      const toggleButton = screen.getByRole("button", {
        name: /Switch to Dark Theme/i,
      });
      expect(document.documentElement.dataset.theme).toBe("light");
      expect(document.documentElement.style.colorScheme).toBe("light");
      expect(meta.getAttribute("content")).toBe("#7B1E26");

      await user.click(toggleButton);
      expect(document.documentElement.dataset.theme).toBe("dark");
      expect(document.documentElement.style.colorScheme).toBe("dark");
      expect(meta.getAttribute("content")).toBe("#26231f");
      expect(window.localStorage.getItem("canon-contextus-theme")).toBe("dark");
    } finally {
      meta.remove();
    }
  });

  it("loads a multi-work URL hash study chain and handles external_copyrighted metadata", async () => {
    window.location.hash =
      "#douay-rheims:John.6.54|catechism-of-trent:2.4.25|catechism-ccc:1384";

    const client = createDataClient({
      baseUrl: "/data/",
      fetchFn: createMockFetch(createFixtureMap()),
    });

    render(<App client={client} />);

    expect(
      await screen.findByText(/Except you eat the flesh of the Son of man/i),
    ).toBeInTheDocument();
    expect(screen.getByText("John 6:54 (Modern Jn 6:53)")).toBeInTheDocument();
    expect(
      await screen.findByText(/instituted this/i),
    ).toBeInTheDocument();
    expect(
      await screen.findByRole("link", {
        name: "Read CCC 1384 on Vatican.va",
      }),
    ).toHaveAttribute("href", "https://www.vatican.va/archive/ENG0015/__P42.HTM");
    expect(screen.getByText("3 cards")).toBeInTheDocument();
  });

  it("browses TOC across works, opens passages, copies study link, and syncs hashchange", async () => {
    const user = userEvent.setup();
    const writeText = vi.fn().mockResolvedValue(undefined);
    Object.defineProperty(navigator, "clipboard", {
      value: { writeText },
      configurable: true,
    });

    const client = createDataClient({
      baseUrl: "/data/",
      fetchFn: createMockFetch(createFixtureMap()),
    });

    render(<App client={client} />);
    await screen.findByText("Douay-Rheims Catholic Bible (1899)");

    await user.click(screen.getByRole("button", { name: "Browse Library" }));
    expect(
      await screen.findByRole("dialog", { name: "Table of Contents" }),
    ).toBeInTheDocument();

    await user.click(
      screen.getByRole("tab", {
        name: "Baltimore Catechism No. 3 (1885)",
      }),
    );

    const lessonButton = await screen.findByRole("button", {
      name: /Lesson 23: On the Ends for which the Holy Eucharist was Instituted/i,
    });
    await user.click(lessonButton);

    await waitFor(() => {
      expect(window.location.hash).toBe("#baltimore-catechism:L23.Q905");
    });
    expect(
      await screen.findByText(/How should we prepare to receive Holy Communion/i),
    ).toBeInTheDocument();

    await user.click(screen.getByRole("button", { name: "Copy Study Link" }));
    expect(writeText).toHaveBeenCalledWith(
      expect.stringContaining("#baltimore-catechism:L23.Q905"),
    );
    expect(await screen.findByText("Copied Link")).toBeInTheDocument();

    act(() => {
      window.location.hash = "#douay-rheims:John.6.54";
      fireEvent(window, new HashChangeEvent("hashchange"));
    });
    expect(
      await screen.findByText(/Except you eat the flesh of the Son of man/i),
    ).toBeInTheDocument();

    // Step to prev chunk (John.5) via Prev button
    await user.click(screen.getByRole("button", { name: "Prev" }));
    await waitFor(() => {
      expect(window.location.hash).toBe("#douay-rheims:John.5.1");
    });
    expect(
      await screen.findByText(/After these things was a festival day/i),
    ).toBeInTheDocument();
  });

  it("displays an error card for unknown hash targets and allows dismissing", async () => {
    const user = userEvent.setup();
    window.location.hash = "#douay-rheims:John.99.99";

    const client = createDataClient({
      baseUrl: "/data/",
      fetchFn: createMockFetch(createFixtureMap()),
    });

    render(<App client={client} />);

    expect(await screen.findByRole("alert")).toHaveTextContent(
      /douay-rheims:John\.99\.99/i,
    );

    await user.click(screen.getByRole("button", { name: "Dismiss Card" }));
    await waitFor(() => {
      expect(window.location.hash).toBe("");
    });
    expect(screen.getByRole("heading", { name: "Canon Contextus" })).toBeInTheDocument();
  });

  it("supports Douay-Rheims chapter TOC navigation, citation card spawning, appending, and closing", async () => {
    const user = userEvent.setup();
    const client = createDataClient({
      baseUrl: "/data/",
      fetchFn: createMockFetch(createFixtureMap()),
    });

    render(<App client={client} />);
    await screen.findByText("Douay-Rheims Catholic Bible (1899)");

    // Open Douay-Rheims TOC and open Sirach Prologue
    await user.click(screen.getByRole("button", { name: "Browse Library" }));
    const sirachBookBtn = await screen.findByRole("button", {
      name: /Ecclesiasticus \(Modern: Sirach\)/i,
    });
    await user.click(sirachBookBtn);
    await user.click(screen.getByRole("button", { name: "Prologue" }));

    await waitFor(() => {
      expect(window.location.hash).toBe("#douay-rheims:Sir.P.1");
    });
    expect(
      await screen.findByText(/The knowledge of many and great things/i),
    ).toBeInTheDocument();

    // Append Catechism of Trent via TOC "+ Add" button
    await user.click(screen.getByRole("button", { name: "Browse Library" }));
    await user.click(
      screen.getByRole("tab", {
        name: "Catechism of the Council of Trent (1923)",
      }),
    );
    const addTrentBtn = await screen.findByRole("button", {
      name: /Add The Sacrament of the Eucharist to study chain/i,
    });
    await user.click(addTrentBtn);

    await waitFor(() => {
      expect(window.location.hash).toBe(
        "#douay-rheims:Sir.P.1|catechism-of-trent:2.4.25",
      );
    });
    expect(
      await screen.findByText(/instituted this/i),
    ).toBeInTheDocument();

    // Click inline citation chip inside Trent card to open John 6:54 in next card slot
    await user.click(screen.getByRole("button", { name: "John 6:54" }));
    await waitFor(() => {
      expect(window.location.hash).toBe(
        "#douay-rheims:Sir.P.1|catechism-of-trent:2.4.25|douay-rheims:John.6.54",
      );
    });
    expect(
      await screen.findByText(/Except you eat the flesh of the Son of man/i),
    ).toBeInTheDocument();

    // Close middle card and verify hash updates cleanly
    await user.click(
      screen.getByRole("button", { name: "Close The Sacrament of the Eucharist" }),
    );
    await waitFor(() => {
      expect(window.location.hash).toBe(
        "#douay-rheims:Sir.P.1|douay-rheims:John.6.54",
      );
    });
  });

  it("toggles between Study and Read modes from LibraryHeader and syncs document dataset", async () => {
    const user = userEvent.setup();
    const client = createDataClient({
      baseUrl: "/data/",
      fetchFn: createMockFetch(createFixtureMap()),
    });

    render(<App client={client} />);
    await screen.findByText("Douay-Rheims Catholic Bible (1899)");

    expect(document.documentElement.dataset.readerMode).toBe("study");
    expect(
      screen.getByRole("heading", { name: "Curated Starter Study Chains" }),
    ).toBeInTheDocument();

    await user.click(screen.getByRole("button", { name: "Read" }));
    expect(document.documentElement.dataset.readerMode).toBe("read");
    expect(window.localStorage.getItem("canon-contextus-reader-mode")).toBe(
      "read",
    );
    expect(
      screen.getByRole("heading", { name: "Library Bookshelf" }),
    ).toBeInTheDocument();
    expect(
      screen.queryByRole("heading", { name: "Curated Starter Study Chains" }),
    ).not.toBeInTheDocument();

    await user.click(screen.getByRole("button", { name: "Study" }));
    expect(document.documentElement.dataset.readerMode).toBe("study");
    expect(window.localStorage.getItem("canon-contextus-reader-mode")).toBe(
      "study",
    );
    expect(
      screen.getByRole("heading", { name: "Curated Starter Study Chains" }),
    ).toBeInTheDocument();
  });

  it("renders 5-work WelcomeShelf with balanced grid class and launches the 5-work Eucharistic study chain", async () => {
    const user = userEvent.setup();
    const client = createDataClient({
      baseUrl: "/data/",
      fetchFn: createMockFetch(createFiveWorkFixtureMap()),
    });

    render(<App client={client} />);

    expect(
      await screen.findByText("The Roman Missal (1913/1920 Westminster Edition)"),
    ).toBeInTheDocument();
    expect(
      screen.getByRole("heading", { name: "Library Works" }),
    ).toBeInTheDocument();
    expect(screen.getByText("396,872")).toBeInTheDocument();

    const worksGrid = document.querySelector(".works-grid");
    expect(worksGrid).toHaveClass("works-grid--5");
    expect(worksGrid).toHaveAttribute("data-work-count", "5");

    const openFiveCardBtn = screen.getByRole("button", {
      name: "Open Study Chain (5 cards)",
    });
    await user.click(openFiveCardBtn);

    await waitFor(() => {
      expect(window.location.hash).toBe(
        "#douay-rheims:John.6.54|roman-missal:corpus_christi.gospel|catechism-of-trent:2.4.25|baltimore-catechism:L23.Q905|catechism-ccc:1384",
      );
    });
    expect(
      await screen.findByText(/My Flesh is meat indeed/i),
    ).toBeInTheDocument();
    expect(screen.getByText("5 cards")).toBeInTheDocument();
  });
});
