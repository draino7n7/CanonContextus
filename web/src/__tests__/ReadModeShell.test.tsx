import { render, screen, waitFor, within } from "@testing-library/react";
import userEvent from "@testing-library/user-event";
import { afterEach, beforeEach, describe, expect, it } from "vitest";
import App from "../App";
import { createDataClient } from "../data/client";
import { READER_MODE_STORAGE_KEY } from "../lib/readerMode";
import {
  createExtendedFixtureMap,
  createFiveWorkFixtureMap,
  createMockFetch,
} from "../test/mockFixtures";

describe("Read Mode & Study Mode Shell", () => {
  const originalInnerWidth = window.innerWidth;

  beforeEach(() => {
    window.history.replaceState(null, "", "/");
    window.localStorage.clear();
    document.documentElement.dataset.theme = "";
    document.documentElement.dataset.readerMode = "";
    Object.defineProperty(window, "innerWidth", {
      value: 1440,
      writable: true,
      configurable: true,
    });
  });

  afterEach(() => {
    Object.defineProperty(window, "innerWidth", {
      value: originalInnerWidth,
      writable: true,
      configurable: true,
    });
  });

  it("defaults to simplified Read Mode Bookshelf on mobile (390px) and toggles cleanly to Study Mode", async () => {
    const user = userEvent.setup();
    Object.defineProperty(window, "innerWidth", {
      value: 390,
      writable: true,
      configurable: true,
    });

    const client = createDataClient({
      baseUrl: "/data/",
      fetchFn: createMockFetch(createExtendedFixtureMap()),
    });

    render(<App client={client} />);

    expect(
      await screen.findByText("Douay-Rheims Catholic Bible (1899)"),
    ).toBeInTheDocument();
    expect(document.documentElement.dataset.readerMode).toBe("read");

    const modeGroup = screen.getByRole("group", { name: "Reader Mode" });
    const readBtn = within(modeGroup).getByRole("button", { name: "Read" });
    const studyBtn = within(modeGroup).getByRole("button", { name: "Study" });
    expect(readBtn).toHaveAttribute("aria-pressed", "true");
    expect(studyBtn).toHaveAttribute("aria-pressed", "false");

    // Simplified Read Mode Bookshelf omits graph stats, starter chains, and Copy Study Link
    expect(
      screen.getByRole("heading", { name: "Library Bookshelf" }),
    ).toBeInTheDocument();
    expect(
      screen.getByRole("button", { name: "Browse Table of Contents" }),
    ).toBeInTheDocument();
    expect(screen.queryByText("390,612")).not.toBeInTheDocument();
    expect(screen.queryByText("Reader Chunks")).not.toBeInTheDocument();
    expect(
      screen.queryByRole("button", { name: "Open Featured Study Chain" }),
    ).not.toBeInTheDocument();
    expect(
      screen.queryByRole("heading", { name: "Curated Starter Study Chains" }),
    ).not.toBeInTheDocument();
    expect(screen.queryByText(/1,336 chunks/i)).not.toBeInTheDocument();
    expect(
      screen.queryByRole("button", { name: "Copy Study Link" }),
    ).not.toBeInTheDocument();

    // Public-domain books offer Browse Chapters; CCC offers Vatican.va + Switch to Study Mode
    expect(screen.getAllByRole("button", { name: "Start Reading" })).toHaveLength(
      3,
    );
    expect(screen.getAllByRole("button", { name: "Browse Chapters" })).toHaveLength(
      3,
    );
    expect(
      screen.getByRole("link", { name: "Vatican.va Index" }),
    ).toHaveAttribute(
      "href",
      "https://www.vatican.va/archive/ENG0015/_INDEX.HTM",
    );

    // Clicking "Switch to Study Mode" from CCC card activates Study Mode and persists preference
    await user.click(
      screen.getByRole("button", { name: "Switch to Study Mode" }),
    );

    expect(document.documentElement.dataset.readerMode).toBe("study");
    expect(window.localStorage.getItem(READER_MODE_STORAGE_KEY)).toBe("study");
    expect(studyBtn).toHaveAttribute("aria-pressed", "true");
    expect(
      screen.getByRole("heading", { name: "Curated Starter Study Chains" }),
    ).toBeInTheDocument();
    expect(screen.getByText("390,612")).toBeInTheDocument();
    expect(
      screen.getByRole("button", { name: "Copy Study Link" }),
    ).toBeInTheDocument();
  });

  it("renders single-column ReadBookFrame with top/bottom Previous & Next and suppresses + Card / + Add", async () => {
    const user = userEvent.setup();
    Object.defineProperty(window, "innerWidth", {
      value: 390,
      writable: true,
      configurable: true,
    });
    window.location.hash = "#douay-rheims:John.6.54";

    const client = createDataClient({
      baseUrl: "/data/",
      fetchFn: createMockFetch(createExtendedFixtureMap()),
    });

    render(<App client={client} />);

    // Single-column ReadBookFrame renders instead of CardDeck
    expect(
      await screen.findByText(/Except you eat the flesh of the Son of man/i),
    ).toBeInTheDocument();
    expect(
      screen.getByRole("region", { name: "Single-Column Book Reader" }),
    ).toBeInTheDocument();
    expect(
      screen.queryByLabelText("Horizontal Card Deck"),
    ).not.toBeInTheDocument();

    // Header hides N cards pill, Welcome Shelf, and Copy Study Link in Read Mode
    expect(screen.queryByText("1 card")).not.toBeInTheDocument();
    expect(
      screen.queryByRole("button", { name: "Welcome Shelf" }),
    ).not.toBeInTheDocument();
    expect(
      screen.queryByRole("button", { name: "Copy Study Link" }),
    ).not.toBeInTheDocument();

    // Single passage does NOT show multi-card study chain bar
    expect(
      screen.queryByRole("button", { name: "Return to Study Chain" }),
    ).not.toBeInTheDocument();

    // Both top and bottom Previous / Next buttons exist and step chunks cleanly
    const prevButtons = screen.getAllByRole("button", { name: "Previous" });
    const nextButtons = screen.getAllByRole("button", { name: "Next" });
    expect(prevButtons).toHaveLength(2);
    expect(nextButtons).toHaveLength(2);
    expect(nextButtons[0]).toBeDisabled();
    expect(nextButtons[1]).toBeDisabled();

    await user.click(prevButtons[0]);
    await waitFor(() => {
      expect(window.location.hash).toBe("#douay-rheims:John.5.1");
    });
    expect(
      await screen.findByText(/After these things was a festival day/i),
    ).toBeInTheDocument();
    expect(screen.getAllByRole("button", { name: "Previous" })[0]).toBeDisabled();

    await user.click(screen.getAllByRole("button", { name: "Next" })[1]);
    await waitFor(() => {
      expect(window.location.hash).toBe("#douay-rheims:John.6.54");
    });

    // JumpSearchBar suppresses "+ Card" in Read Mode
    const searchInput = screen.getByRole("combobox", {
      name: /Citation jump and full-text search/i,
    });
    await user.click(searchInput);
    await user.type(searchInput, "Ps 23:1");
    expect(
      await screen.findByText("Psalm 22:1 (Douay-Rheims) [from Modern Ps 23:1]"),
    ).toBeInTheDocument();
    expect(
      screen.queryByRole("button", { name: "+ Card" }),
    ).not.toBeInTheDocument();
    await user.keyboard("{Escape}");

    // TocDrawer suppresses "+ Add" in Read Mode
    await user.click(screen.getByRole("button", { name: "Browse Library" }));
    await user.click(
      await screen.findByRole("tab", { name: "Baltimore Catechism No. 3 (1885)" }),
    );
    const lessonBtn = await screen.findByRole("button", {
      name: /Lesson 23: On the Ends for which the Holy Eucharist was Instituted/i,
    });
    expect(lessonBtn).toBeInTheDocument();
    expect(
      screen.queryByRole("button", { name: "+ Add" }),
    ).not.toBeInTheDocument();

    await user.click(lessonBtn);
    await waitFor(() => {
      expect(window.location.hash).toBe("#baltimore-catechism:L23.Q905");
    });
    expect(
      await screen.findByText(/How should we prepare to receive Holy Communion/i),
    ).toBeInTheDocument();
  });

  it("preserves a 3-card study chain and active card index across Study -> Read -> Study toggles", async () => {
    const user = userEvent.setup();
    window.location.hash =
      "#douay-rheims:John.6.54|catechism-of-trent:2.4.25|catechism-ccc:1384";

    const client = createDataClient({
      baseUrl: "/data/",
      fetchFn: createMockFetch(createExtendedFixtureMap()),
    });

    render(<App client={client} />);

    // Desktop defaults to Study Mode with 3 cards open
    expect(
      await screen.findByText(/Except you eat the flesh of the Son of man/i),
    ).toBeInTheDocument();
    expect(await screen.findByText(/instituted this/i)).toBeInTheDocument();
    expect(
      await screen.findByRole("link", { name: "Read CCC 1384 on Vatican.va" }),
    ).toBeInTheDocument();

    // Activate card 2 (index 1: Catechism of Trent)
    const breadcrumbsNav = screen.getByLabelText("Open Study Cards");
    const crumbs = within(breadcrumbsNav).getAllByRole("button");
    await user.click(crumbs[1]);
    const track = screen.getByLabelText("Horizontal Card Deck");
    const cards = track.querySelectorAll("article.study-card");
    expect(cards[1]).toHaveClass("study-card--active");

    // Toggle to Read Mode via LibraryHeader
    const modeGroup = screen.getByRole("group", { name: "Reader Mode" });
    await user.click(within(modeGroup).getByRole("button", { name: "Read" }));

    expect(document.documentElement.dataset.readerMode).toBe("read");
    expect(window.localStorage.getItem(READER_MODE_STORAGE_KEY)).toBe("read");
    expect(
      screen.queryByLabelText("Horizontal Card Deck"),
    ).not.toBeInTheDocument();

    // ReadBookFrame displays card 2 and unobtrusive study chain bar while preserving all 3 hash tokens
    expect(
      await screen.findByText("Viewing card 2 of 3 from your study chain"),
    ).toBeInTheDocument();
    expect(
      screen.getByRole("heading", { name: "The Sacrament of the Eucharist" }),
    ).toBeInTheDocument();
    expect(window.location.hash).toBe(
      "#douay-rheims:John.6.54|catechism-of-trent:2.4.25|catechism-ccc:1384",
    );

    // Return to Study Chain restores all 3 cards and active index 1
    await user.click(
      screen.getByRole("button", { name: "Return to Study Chain" }),
    );

    expect(document.documentElement.dataset.readerMode).toBe("study");
    expect(window.localStorage.getItem(READER_MODE_STORAGE_KEY)).toBe("study");
    const restoredTrack = await screen.findByLabelText("Horizontal Card Deck");
    const restoredCards = restoredTrack.querySelectorAll("article.study-card");
    expect(restoredCards).toHaveLength(3);
    expect(restoredCards[1]).toHaveClass("study-card--active");
    expect(screen.getByText("3 cards")).toBeInTheDocument();
    expect(window.location.hash).toBe(
      "#douay-rheims:John.6.54|catechism-of-trent:2.4.25|catechism-ccc:1384",
    );

    // Step chunk inside Read Mode on card 1 (index 0) and confirm cards 2 & 3 stay intact on Study return
    const restoredCrumbs = within(screen.getByLabelText("Open Study Cards")).getAllByRole("button");
    await user.click(restoredCrumbs[0]);
    await user.click(within(modeGroup).getByRole("button", { name: "Read" }));
    expect(
      await screen.findByText("Viewing card 1 of 3 from your study chain"),
    ).toBeInTheDocument();
    await user.click(screen.getAllByRole("button", { name: "Previous" })[0]);
    await waitFor(() => {
      expect(window.location.hash).toBe(
        "#douay-rheims:John.5.1|catechism-of-trent:2.4.25|catechism-ccc:1384",
      );
    });
    await user.click(
      screen.getByRole("button", { name: "Return to Study Chain" }),
    );
    expect(
      await screen.findByText(/After these things was a festival day/i),
    ).toBeInTheDocument();
    expect(screen.getByText("3 cards")).toBeInTheDocument();
  });

  it("handles invalid hash error recovery cleanly inside ReadBookFrame", async () => {
    const user = userEvent.setup();
    Object.defineProperty(window, "innerWidth", {
      value: 390,
      writable: true,
      configurable: true,
    });
    window.location.hash = "#douay-rheims:John.99.99";

    const client = createDataClient({
      baseUrl: "/data/",
      fetchFn: createMockFetch(createExtendedFixtureMap()),
    });

    render(<App client={client} />);

    expect(await screen.findByRole("alert")).toHaveTextContent(
      /douay-rheims:John\.99\.99/i,
    );

    await user.click(
      screen.getByRole("button", { name: "Return to Bookshelf" }),
    );
    await waitFor(() => {
      expect(window.location.hash).toBe("");
    });
    expect(
      screen.getByRole("heading", { name: "Library Bookshelf" }),
    ).toBeInTheDocument();
  });

  it("renders 5-work Read Mode Bookshelf with Browse Masses on Roman Missal and balanced grid", async () => {
    const user = userEvent.setup();
    Object.defineProperty(window, "innerWidth", {
      value: 390,
      writable: true,
      configurable: true,
    });

    const client = createDataClient({
      baseUrl: "/data/",
      fetchFn: createMockFetch(createFiveWorkFixtureMap()),
    });

    render(<App client={client} />);

    expect(
      await screen.findByText("The Roman Missal (1913/1920 Westminster Edition)"),
    ).toBeInTheDocument();
    const worksGrid = document.querySelector(".works-grid--read");
    expect(worksGrid).toHaveClass("works-grid--5");
    expect(worksGrid).toHaveAttribute("data-work-count", "5");

    expect(screen.getAllByRole("button", { name: "Start Reading" })).toHaveLength(
      4,
    );
    expect(screen.getAllByRole("button", { name: "Browse Chapters" })).toHaveLength(
      3,
    );
    const browseMassesBtn = screen.getByRole("button", {
      name: "Browse Masses",
    });
    await user.click(browseMassesBtn);

    expect(
      await screen.findByRole("dialog", { name: "Table of Contents" }),
    ).toBeInTheDocument();
    expect(
      await screen.findByRole("button", { name: /Proper of the Saints/i }),
    ).toBeInTheDocument();
    expect(
      screen.queryByRole("button", { name: /\+ Add/i }),
    ).not.toBeInTheDocument();
  });
});
