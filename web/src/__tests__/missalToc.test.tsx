import { render, screen, waitFor, within } from "@testing-library/react";
import userEvent from "@testing-library/user-event";
import { describe, expect, it, vi } from "vitest";
import { TocDrawer } from "../components/TocDrawer";
import { createDataClient } from "../data/client";
import {
  buildFeastDateSearchTokens,
  formatMissalTocDateLabel,
  groupRomanMissalSections,
  matchesMissalSectionQuery,
} from "../lib/missalToc";
import {
  createFiveWorkFixtureMap,
  createMockFetch,
  MOCK_ROMAN_MISSAL_TOC,
} from "../test/mockFixtures";
import type { CatalogData, TocSectionEntry } from "../types/corpus";

describe("Roman Missal TOC Grouping & Filtering Helpers", () => {
  it("groups all 8 Roman Missal divisions into 6 canonical liturgical groups in order", () => {
    const groups = groupRomanMissalSections(MOCK_ROMAN_MISSAL_TOC.sections);
    expect(groups.map((g) => g.label)).toEqual([
      "Introductory & Calendar",
      "Ordinary of the Mass",
      "Proper of the Season",
      "Proper of the Saints",
      "Common of the Saints",
      "Votive & Requiem Masses",
    ]);

    const tempora = groups[2];
    expect(tempora.totalCount).toBe(2);
    expect(tempora.volumes).toHaveLength(1);
    expect(tempora.volumes[0].subgroups.map((s) => s.label)).toEqual([
      "Advent Sunday to Holy Saturday",
      "Easter Sunday to the 24th Sunday after Pentecost",
    ]);

    const sancti = groups[3];
    expect(sancti.totalCount).toBe(4);
    expect(sancti.volumes.map((v) => v.label)).toEqual([
      "Winter-Spring: November 29 to June 30",
      "Summer-Autumn: July 1 to November 28",
    ]);
    expect(sancti.volumes[0].subgroups.map((m) => m.label)).toEqual([
      "November (29-30)",
      "January",
    ]);
    expect(sancti.volumes[1].subgroups.map((m) => m.label)).toEqual([
      "August",
      "November (1-28)",
    ]);
  });

  it("handles unknown divisions gracefully without dropping sections", () => {
    const extra: TocSectionEntry = {
      chunk_id: "appendix.england",
      title: "Supplement for England",
      breadcrumb: "Appendix > Supplement for England",
      node_count: 2,
      first_node_id: "roman-missal:appendix.england.intro",
      division: "appendix",
      division_title: "Appendix and Local Supplements",
    };
    const groups = groupRomanMissalSections([
      ...MOCK_ROMAN_MISSAL_TOC.sections,
      extra,
    ]);
    expect(groups.at(-1)?.label).toBe("Appendix and Local Supplements");
    expect(groups.at(-1)?.totalCount).toBe(1);
  });

  it("formats MM-DD feast dates with full tooltips and builds searchable date tokens", () => {
    expect(formatMissalTocDateLabel("08-15")).toEqual({
      display: "08-15",
      title: "August 15",
    });
    expect(formatMissalTocDateLabel("November 2")).toEqual({
      display: "November 2",
    });

    const augTokens = buildFeastDateSearchTokens("08-15");
    expect(augTokens).toContain("08-15");
    expect(augTokens).toContain("aug 15");
    expect(augTokens).toContain("august 15");
    expect(augTokens).toContain("8/15");

    const novTokens = buildFeastDateSearchTokens("November 2");
    expect(novTokens).toContain("11-02");
    expect(novTokens).toContain("nov 2");
    expect(novTokens).toContain("november 2");
  });

  it("matches title, latin_incipit, feast date, color, and rank queries", () => {
    const laetare = MOCK_ROMAN_MISSAL_TOC.sections.find(
      (s) => s.chunk_id === "lent_4_sunday",
    )!;
    const assumption = MOCK_ROMAN_MISSAL_TOC.sections.find(
      (s) => s.chunk_id === "sancti.08_15_assumption_bvm",
    )!;
    const statuitSancti = MOCK_ROMAN_MISSAL_TOC.sections.find(
      (s) => s.chunk_id === "sancti.01_18_st_peters_chair_at_rome",
    )!;

    expect(matchesMissalSectionQuery(laetare, "Laetare")).toBe(true);
    expect(matchesMissalSectionQuery(laetare, "laetáre")).toBe(true);
    expect(matchesMissalSectionQuery(laetare, "08-15")).toBe(false);

    expect(matchesMissalSectionQuery(assumption, "Aug 15")).toBe(true);
    expect(matchesMissalSectionQuery(assumption, "08-15")).toBe(true);
    expect(matchesMissalSectionQuery(assumption, "gaudeamus")).toBe(true);

    expect(matchesMissalSectionQuery(statuitSancti, "Statuit")).toBe(true);
    expect(matchesMissalSectionQuery(statuitSancti, "Greater Double")).toBe(true);
  });
});

describe("TocDrawer Grouped Roman Missal UI", () => {
  it("includes roman-missal in fallback tabs when catalog works are empty", () => {
    const client = createDataClient({
      baseUrl: "/data/",
      fetchFn: createMockFetch(createFiveWorkFixtureMap()),
    });

    render(
      <TocDrawer
        isOpen={true}
        client={client}
        works={[]}
        selectedWork="roman-missal"
        hasActiveChain={false}
        onSelectWork={vi.fn()}
        onSelectNode={vi.fn()}
        onClose={vi.fn()}
      />,
    );

    expect(
      screen.getByRole("tab", {
        name: "The Roman Missal (1913/1920 Westminster Edition)",
      }),
    ).toHaveAttribute("aria-selected", "true");
  });

  it("renders collapsed liturgical groups, expands hierarchically, shows MM-DD badges, and opens or appends Masses", async () => {
    const user = userEvent.setup();
    const fixtures = createFiveWorkFixtureMap();
    const catalog = fixtures["/data/catalog.json"] as CatalogData;
    const onSelectNode = vi.fn();
    const onClose = vi.fn();

    const client = createDataClient({
      baseUrl: "/data/",
      fetchFn: createMockFetch(fixtures),
    });

    render(
      <TocDrawer
        isOpen={true}
        client={client}
        works={catalog.works}
        selectedWork="roman-missal"
        hasActiveChain={true}
        onSelectWork={vi.fn()}
        onSelectNode={onSelectNode}
        onClose={onClose}
      />,
    );

    // Wait for grouped divisions; all 6 start collapsed
    const sanctiTrigger = await screen.findByRole("button", {
      name: /Proper of the Saints/i,
    });
    expect(sanctiTrigger).toHaveAttribute("aria-expanded", "false");
    expect(
      screen.queryByText("The Assumption of the B. V. Mary"),
    ).not.toBeInTheDocument();

    // Expand Proper of the Saints -> displays volume headers and collapsed month subgroups
    await user.click(sanctiTrigger);
    expect(sanctiTrigger).toHaveAttribute("aria-expanded", "true");
    expect(
      screen.getByText("Winter-Spring: November 29 to June 30"),
    ).toBeInTheDocument();
    expect(
      screen.getByText("Summer-Autumn: July 1 to November 28"),
    ).toBeInTheDocument();

    // Expand August subgroup -> displays MM-DD feast badge and Assumption row
    const augustTrigger = screen.getByRole("button", { name: /August/i });
    expect(augustTrigger).toHaveAttribute("aria-expanded", "false");
    await user.click(augustTrigger);
    expect(augustTrigger).toHaveAttribute("aria-expanded", "true");

    const assumptionBtn = screen.getByRole("button", {
      name: /08-15.*The Assumption of the B\. V\. Mary/i,
    });
    expect(within(assumptionBtn).getByText("08-15")).toHaveAttribute(
      "title",
      "August 15",
    );
    expect(
      within(assumptionBtn).getByText("GAUDEAMUS omnes in Domino"),
    ).toBeInTheDocument();

    // "+ Add" appends when hasActiveChain is true
    await user.click(
      screen.getByRole("button", {
        name: "Add The Assumption of the B. V. Mary to study chain",
      }),
    );
    expect(onSelectNode).toHaveBeenCalledWith(
      "roman-missal:sancti.08_15_assumption_bvm.introit",
      "append",
    );
    expect(onClose).toHaveBeenCalledTimes(1);

    // Click row directly to open
    await user.click(assumptionBtn);
    expect(onSelectNode).toHaveBeenCalledWith(
      "roman-missal:sancti.08_15_assumption_bvm.introit",
      "open",
    );
  });

  it("auto-expands matching groups when filtering by latin_incipit or feast date", async () => {
    const user = userEvent.setup();
    const fixtures = createFiveWorkFixtureMap();
    const catalog = fixtures["/data/catalog.json"] as CatalogData;

    const client = createDataClient({
      baseUrl: "/data/",
      fetchFn: createMockFetch(fixtures),
    });

    render(
      <TocDrawer
        isOpen={true}
        client={client}
        works={catalog.works}
        selectedWork="roman-missal"
        hasActiveChain={false}
        onSelectWork={vi.fn()}
        onSelectNode={vi.fn()}
        onClose={vi.fn()}
      />,
    );

    const filterInput = await screen.findByRole("searchbox", {
      name: "Filter Table of Contents",
    });

    // Wait until TOC sections finish loading
    await screen.findByRole("button", { name: /Proper of the Season/i });

    // Filter by Latin incipit "Laetare"
    await user.type(filterInput, "Laetare");
    expect(screen.getByText(/Showing 1 of 10/i)).toBeInTheDocument();
    expect(
      screen.getByRole("button", { name: /Fourth Sunday in Lent/i }),
    ).toBeInTheDocument();
    expect(
      screen.queryByRole("button", { name: /\+ Add/i }),
    ).not.toBeInTheDocument();

    // Filter by Latin incipit "Statuit" -> expands both Sancti and Commune
    await user.clear(filterInput);
    await user.type(filterInput, "Statuit");
    await waitFor(() => {
      expect(screen.getByText(/Showing 2 of 10/i)).toBeInTheDocument();
    });
    expect(
      screen.getByRole("button", { name: /St\. Peter's Chair at Rome/i }),
    ).toBeInTheDocument();
    expect(
      screen.getByRole("button", {
        name: /Common of a Confessor that is a Bishop/i,
      }),
    ).toBeInTheDocument();

    // Filter by human feast date "Aug 15"
    await user.clear(filterInput);
    await user.type(filterInput, "Aug 15");
    expect(screen.getByText(/Showing 1 of 10/i)).toBeInTheDocument();
    expect(
      screen.getByRole("button", {
        name: /The Assumption of the B\. V\. Mary/i,
      }),
    ).toBeInTheDocument();

    // Filter by numeric feast date "08-15"
    await user.clear(filterInput);
    await user.type(filterInput, "08-15");
    expect(screen.getByText(/Showing 1 of 10/i)).toBeInTheDocument();
    expect(
      screen.getByRole("button", {
        name: /The Assumption of the B\. V\. Mary/i,
      }),
    ).toBeInTheDocument();

    // Unmatched query displays helpful empty state
    await user.clear(filterInput);
    await user.type(filterInput, "zzzznonexistent");
    expect(
      screen.getByText(/No Masses or sections match "zzzznonexistent"\./i),
    ).toBeInTheDocument();
  });
});
