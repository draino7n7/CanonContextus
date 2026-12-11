import { fireEvent, render, screen, waitFor } from "@testing-library/react";
import userEvent from "@testing-library/user-event";
import { beforeEach, describe, expect, it, vi } from "vitest";
import App from "../App";
import { createDataClient } from "../data/client";
import {
  createExtendedFixtureMap,
  createMockFetch,
} from "../test/mockFixtures";

describe("CardDeck Layout, Stack Mutations, Left Spines & Mobile Switcher", () => {
  beforeEach(() => {
    window.history.replaceState(null, "", "/");
    window.localStorage.clear();
    Object.defineProperty(window, "innerWidth", {
      value: 1440,
      writable: true,
      configurable: true,
    });
  });

  it("opens target in card k+1, replaces downstream cards > k, appends at end, steps prev/next, and closes cards", async () => {
    const user = userEvent.setup();
    window.location.hash =
      "#douay-rheims:John.6.54|catechism-of-trent:2.4.25|catechism-ccc:1384";

    const client = createDataClient({
      baseUrl: "/data/",
      fetchFn: createMockFetch(createExtendedFixtureMap()),
    });

    render(<App client={client} />);

    // Wait for all 3 initial cards to finish loading.
    expect(
      await screen.findByText(/Except you eat the flesh of the Son of man/i),
    ).toBeInTheDocument();
    expect(
      await screen.findByRole("link", { name: "Read CCC 1384 on Vatican.va" }),
    ).toBeInTheDocument();

    // Appending at end of stack: click "CCC 2835" inside card 2 (CCC 1384).
    await user.click(screen.getByRole("button", { name: "CCC 2835" }));
    await waitFor(() => {
      expect(window.location.hash).toBe(
        "#douay-rheims:John.6.54|catechism-of-trent:2.4.25|catechism-ccc:1384|catechism-ccc:2835",
      );
    });
    expect(
      await screen.findByRole("link", { name: "Read CCC 2835 on Vatican.va" }),
    ).toBeInTheDocument();
    expect(screen.getByText("4 cards")).toBeInTheDocument();

    // Close card 3 cleanly and verify hash shrinks back to 3 cards.
    await user.click(
      screen.getByRole("button", {
        name: 'Close IV. "Give Us This Day Our Daily Bread"',
      }),
    );
    await waitFor(() => {
      expect(window.location.hash).toBe(
        "#douay-rheims:John.6.54|catechism-of-trent:2.4.25|catechism-ccc:1384",
      );
    });

    // Step Prev on card 0 (John.6 -> John.5), verifying Next enables and hash updates.
    const prevButtons = screen.getAllByRole("button", { name: "Prev" });
    await user.click(prevButtons[0]);
    await waitFor(() => {
      expect(window.location.hash).toBe(
        "#douay-rheims:John.5.1|catechism-of-trent:2.4.25|catechism-ccc:1384",
      );
    });
    expect(
      await screen.findByText(/After these things was a festival day/i),
    ).toBeInTheDocument();

    // Disabled state check on prev/next when null.
    const updatedPrevButtons = screen.getAllByRole("button", { name: "Prev" });
    expect(updatedPrevButtons[0]).toBeDisabled();

    // Step Next back to John.6.
    const nextButtons = screen.getAllByRole("button", { name: "Next" });
    await user.click(nextButtons[0]);
    await waitFor(() => {
      expect(window.location.hash).toBe(
        "#douay-rheims:John.6.54|catechism-of-trent:2.4.25|catechism-ccc:1384",
      );
    });
  });

  it("replaces stale downstream cards when opening a citation from an earlier card k", async () => {
    const user = userEvent.setup();
    window.location.hash =
      "#catechism-of-trent:1.2.1|baltimore-catechism:L23.Q905|catechism-ccc:1384";

    const client = createDataClient({
      baseUrl: "/data/",
      fetchFn: createMockFetch(createExtendedFixtureMap()),
    });

    render(<App client={client} />);

    expect(
      await screen.findByText(/I believe with certainty in God the Father Almighty/i),
    ).toBeInTheDocument();
    expect(
      await screen.findByRole("link", { name: "Read CCC 1384 on Vatican.va" }),
    ).toBeInTheDocument();

    // Click Psalm 22:1 citation inside card 0 -> replaces cards 1 and 2 with Ps.22.1 at slot 1!
    await user.click(screen.getByRole("button", { name: "Psalm 22:1" }));

    await waitFor(() => {
      expect(window.location.hash).toBe(
        "#catechism-of-trent:1.2.1|douay-rheims:Ps.22.1",
      );
    });
    expect(screen.getByText("2 cards")).toBeInTheDocument();
    expect(
      await screen.findByText(/The Lord/i),
    ).toBeInTheDocument();
  });

  it("collapses scrolled-left cards into clickable vertical spines and scrolls back on click", async () => {
    window.location.hash =
      "#douay-rheims:John.6.54|catechism-of-trent:2.4.25|baltimore-catechism:L23.Q905|catechism-ccc:1384";

    const client = createDataClient({
      baseUrl: "/data/",
      fetchFn: createMockFetch(createExtendedFixtureMap()),
    });

    render(<App client={client} />);
    await screen.findByText(/Except you eat the flesh of the Son of man/i);
    await screen.findByText(/How should we prepare to receive Holy Communion/i);

    const track = screen.getByLabelText("Horizontal Card Deck");
    const cards = track.querySelectorAll("article.study-card");
    expect(cards).toHaveLength(4);

    let mockScrollLeft = 0;
    const scrollToSpy = vi.fn((options?: ScrollToOptions) => {
      if (options && typeof options.left === "number") {
        mockScrollLeft = options.left;
      }
    });

    Object.defineProperty(track, "clientWidth", {
      value: 1000,
      configurable: true,
    });
    Object.defineProperty(track, "scrollWidth", {
      value: 1680,
      configurable: true,
    });
    Object.defineProperty(track, "scrollLeft", {
      get: () => mockScrollLeft,
      set: (val: number) => {
        mockScrollLeft = val;
      },
      configurable: true,
    });
    Object.defineProperty(track, "scrollTo", {
      value: scrollToSpy,
      configurable: true,
    });

    track.getBoundingClientRect = () =>
      ({
        left: 0,
        right: 1000,
        top: 0,
        bottom: 600,
        width: 1000,
        height: 600,
        x: 0,
        y: 0,
        toJSON: () => ({}),
      }) as DOMRect;

    // Simulate scrolling right by 440px so card 0 (width 400) is fully off-screen left.
    mockScrollLeft = 440;
    cards.forEach((card, idx) => {
      const left = idx * 420 - mockScrollLeft;
      (card as HTMLElement).getBoundingClientRect = () =>
        ({
          left,
          right: left + 400,
          top: 0,
          bottom: 600,
          width: 400,
          height: 600,
          x: left,
          y: 0,
          toJSON: () => ({}),
        }) as DOMRect;
    });

    fireEvent.scroll(track);

    const spinesAside = await screen.findByLabelText(
      "Collapsed Off-Screen Cards",
    );
    expect(spinesAside).toBeInTheDocument();

    const firstSpine = screen.getByRole("button", {
      name: /Scroll back to card 1: Douay-Rheims \| John 6/i,
    });
    expect(firstSpine).toBeInTheDocument();

    fireEvent.click(firstSpine);
    expect(scrollToSpy).toHaveBeenCalledWith(
      expect.objectContaining({ left: 0, behavior: "smooth" }),
    );
    expect(cards[0]).toHaveClass("study-card--active");
  });

  it("supports mobile compact chain breadcrumb switcher navigation when switching into Study Mode", async () => {
    const user = userEvent.setup();
    Object.defineProperty(window, "innerWidth", {
      value: 390,
      writable: true,
      configurable: true,
    });

    window.location.hash =
      "#douay-rheims:John.6.54|catechism-of-trent:2.4.25|catechism-ccc:1384";

    const client = createDataClient({
      baseUrl: "/data/",
      fetchFn: createMockFetch(createExtendedFixtureMap()),
    });

    render(<App client={client} />);
    await screen.findByText(/Except you eat the flesh of the Son of man/i);

    // Mobile defaults to Read Mode; return to Study Chain to access mobile CardDeck switcher
    await user.click(
      await screen.findByRole("button", { name: "Return to Study Chain" }),
    );
    await screen.findByRole("link", { name: "Read CCC 1384 on Vatican.va" });

    const track = screen.getByLabelText("Horizontal Card Deck");
    const cards = track.querySelectorAll("article.study-card");
    const scrollIntoViewMock = vi.fn();
    (cards[2] as HTMLElement).scrollIntoView = scrollIntoViewMock;

    const breadcrumbsNav = screen.getByLabelText("Open Study Cards");
    const crumbs = breadcrumbsNav.querySelectorAll("button.chain-crumb");
    expect(crumbs).toHaveLength(3);

    await user.click(crumbs[2]);
    expect(scrollIntoViewMock).toHaveBeenCalledWith({
      behavior: "smooth",
      block: "start",
    });
    expect(cards[2]).toHaveClass("study-card--active");
  });
});
