import { render, screen, waitFor } from "@testing-library/react";
import userEvent from "@testing-library/user-event";
import { beforeEach, describe, expect, it } from "vitest";
import App from "../App";
import { createDataClient } from "../data/client";
import {
  createExtendedFixtureMap,
  createMockFetch,
} from "../test/mockFixtures";

describe("Wave 1 Work Renderers", () => {
  beforeEach(() => {
    window.history.replaceState(null, "", "/");
    window.localStorage.clear();
  });

  it("renders Douay-Rheims with *italics*, dual chapter & verse headers, superscriptions, footnotes, and chapter backlinks", async () => {
    const user = userEvent.setup();
    window.location.hash = "#douay-rheims:Ps.22.1|douay-rheims:1Sam.16.1";

    const client = createDataClient({
      baseUrl: "/data/",
      fetchFn: createMockFetch(createExtendedFixtureMap()),
    });

    render(<App client={client} />);

    // Dual chapter headers
    expect(
      await screen.findByText("Psalm 22 (Modern Ps 23)"),
    ).toBeInTheDocument();
    expect(
      await screen.findByText("1 Kings 16 (Modern 1 Samuel 16)"),
    ).toBeInTheDocument();

    // RichText *italics* rendered safely as <em>
    const italicWord = screen.getByText("ruleth");
    expect(italicWord.tagName).toBe("EM");

    // Per-verse dual_label and superscription badge
    expect(screen.getByText("Psalm 22:1 (Modern Ps 23:1)")).toBeInTheDocument();
    expect(screen.getByText("Psalm 22:4 (Modern Ps 23 Title)")).toBeInTheDocument();
    expect(screen.getByText("Title / Superscription")).toBeInTheDocument();
    expect(screen.getByText("1 Kings 16:1 (Modern 1 Sm 16:1)")).toBeInTheDocument();

    // Chapter-level backlink trigger
    expect(
      screen.getByRole("button", { name: "Chapter Cited By (1)" }),
    ).toBeInTheDocument();

    // Focused verse Challoner footnote defaults open, unfocused verse footnote toggles on click
    expect(screen.getByText(/Is my shepherd/i)).toBeInTheDocument();
    expect(
      screen.queryByText(/A dark and dangerous valley/i),
    ).not.toBeInTheDocument();

    const footnoteToggles = screen.getAllByRole("button", {
      name: /Challoner Footnote \(1\)/i,
    });
    expect(footnoteToggles[0]).toHaveAttribute("aria-expanded", "true");
    expect(footnoteToggles[1]).toHaveAttribute("aria-expanded", "false");

    await user.click(footnoteToggles[1]);
    expect(footnoteToggles[1]).toHaveAttribute("aria-expanded", "true");
    expect(
      screen.getByText(/A dark and dangerous valley/i),
    ).toBeInTheDocument();

    // Extracted footnote citation opens target in card k + 1
    await user.click(screen.getByRole("button", { name: "John 10:11" }));
    await waitFor(() => {
      expect(window.location.hash).toBe(
        "#douay-rheims:Ps.22.1|douay-rheims:John.6.54",
      );
    });
  });

  it("renders Baltimore Catechism prayers, lesson intros, Q&A typography, section dividers, Council Q., and Kinkead notes", async () => {
    const user = userEvent.setup();
    window.location.hash =
      "#baltimore-catechism:P.1|baltimore-catechism:L1.Q130";

    const client = createDataClient({
      baseUrl: "/data/",
      fetchFn: createMockFetch(createExtendedFixtureMap()),
    });

    render(<App client={client} />);

    // Preliminary Prayer
    expect(await screen.findByText("The Lord's Prayer")).toBeInTheDocument();
    expect(screen.getByText("Prayer 1")).toBeInTheDocument();

    // Lesson Intro + Question Range
    expect(
      await screen.findByText("Lesson 1 Introduction"),
    ).toBeInTheDocument();
    expect(screen.getByText("Lesson Introduction")).toBeInTheDocument();
    expect(screen.getByText("Questions 126 to 161")).toBeInTheDocument();

    // Section divider appears once for "Creation and God" (not duplicated on Q130 & Q131)
    expect(
      screen.getAllByRole("heading", { name: "Creation and God" }),
    ).toHaveLength(1);

    // Council Q. badge and distinct Q. / A. markers
    expect(screen.getByText("Council Q. 1")).toBeInTheDocument();
    expect(screen.getByText("Who made the world?")).toBeInTheDocument();
    expect(screen.getByText("God made the world.")).toBeInTheDocument();

    // Kinkead 1891 notes default open on focused Q130, collapsed on unfocused Q131
    expect(
      screen.getByText(/everything we can see and the whole universe/i),
    ).toBeInTheDocument();
    expect(
      screen.queryByText(/Second note paragraph on world/i),
    ).not.toBeInTheDocument();

    const noteButtons = screen.getAllByRole("button", {
      name: /1891 Kinkead Explanation \(1\)/i,
    });
    await user.click(noteButtons[1]);
    expect(
      screen.getByText(/Second note paragraph on world/i),
    ).toBeInTheDocument();

    // Click inline citation inside Baltimore Catechism card to spawn next card
    await user.click(screen.getByRole("button", { name: "Psalm 22:1" }));
    await waitFor(() => {
      expect(window.location.hash).toBe(
        "#baltimore-catechism:P.1|baltimore-catechism:L1.Q130|douay-rheims:Ps.22.1",
      );
    });
  });

  it("renders Catechism of Trent headings, chapter_quote, section dividers, numbered paragraphs, and McHugh & Callan footnotes", async () => {
    const user = userEvent.setup();
    window.location.hash = "#catechism-of-trent:1.2.1";

    const client = createDataClient({
      baseUrl: "/data/",
      fetchFn: createMockFetch(createExtendedFixtureMap()),
    });

    render(<App client={client} />);

    expect(
      await screen.findByText("Chapter 2: Article I: The Father Almighty"),
    ).toBeInTheDocument();
    expect(
      screen.getByText(
        '"I believe in God, the Father Almighty, Creator of heaven and earth."',
      ),
    ).toBeInTheDocument();
    expect(
      screen.getAllByRole("heading", { name: "Meaning of This Article" }),
    ).toHaveLength(1);
    expect(screen.getByText("Paragraph 1")).toBeInTheDocument();
    expect(screen.getByText("Paragraph 2")).toBeInTheDocument();

    // Footnote on focused paragraph 1 is visible, unfocused paragraph 2 toggles
    expect(
      screen.getByText(/See St\. Thomas, Summa Theol\. i\. q\. 25\./i),
    ).toBeInTheDocument();
    expect(
      screen.queryByText(/Second footnote on paragraph 2/i),
    ).not.toBeInTheDocument();

    const trentFootnotes = screen.getAllByRole("button", {
      name: /McHugh & Callan Footnote \(1923\) \(1\)/i,
    });
    await user.click(trentFootnotes[1]);
    expect(
      screen.getByText(/Second footnote on paragraph 2/i),
    ).toBeInTheDocument();
  });

  it("enforces REQ-ARCH-03 zero-prose rendering on catechism-ccc with hierarchy, internal/Scripture citations, and Vatican.va links", async () => {
    window.location.hash = "#catechism-ccc:1384";

    const fixtures = createExtendedFixtureMap();
    const client = createDataClient({
      baseUrl: "/data/",
      fetchFn: createMockFetch(fixtures),
    });

    render(<App client={client} />);

    expect(
      await screen.findByText(/External Citation Index \(REQ-ARCH-03\)/i),
    ).toBeInTheDocument();
    expect(screen.getByText("Paragraphs 1382 to 1401")).toBeInTheDocument();
    expect(screen.getByText("Index Metadata Only")).toBeInTheDocument();
    expect(screen.getByText("Scripture Citations:")).toBeInTheDocument();
    expect(screen.getByText("CCC Cross-References:")).toBeInTheDocument();

    const paraLink = screen.getByRole("link", {
      name: "Read CCC 1384 on Vatican.va",
    });
    expect(paraLink).toHaveAttribute(
      "href",
      "https://www.vatican.va/archive/ENG0015/__P42.HTM",
    );
    expect(paraLink).toHaveAttribute("target", "_blank");
    expect(paraLink).toHaveAttribute("rel", "noopener noreferrer");

    const sectionLink = screen.getByRole("link", {
      name: "Open Section on Vatican.va",
    });
    expect(sectionLink).toHaveAttribute(
      "href",
      "https://www.vatican.va/archive/ENG0015/__P42.HTM",
    );
    expect(sectionLink).toHaveAttribute("target", "_blank");
    expect(sectionLink).toHaveAttribute("rel", "noopener noreferrer");
  });
});
