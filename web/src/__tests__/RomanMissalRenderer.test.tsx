import { render, screen, waitFor, within } from "@testing-library/react";
import userEvent from "@testing-library/user-event";
import { beforeEach, describe, expect, it } from "vitest";
import App from "../App";
import {
  formatMissalFeastDate,
  formatMissalSeason,
} from "../components/renderers/RomanMissalRenderer";
import { createDataClient } from "../data/client";
import { READER_SETTINGS_STORAGE_KEY } from "../lib/readerSettings";
import globalCss from "../styles/global.css?raw";
import { createMockFetch } from "../test/mockFixtures";
import type {
  CatalogData,
  ChunkLinksData,
  GenericPublicDomainChunkData,
  RoutesManifestData,
  WorkMapRouteIndex,
} from "../types/corpus";

function createMissalFixtureMap(): Record<string, unknown> {
  const catalog: CatalogData = {
    schema_version: "1.0.0",
    project: "Canon Contextus",
    website: "https://canoncontextus.org",
    license: "Unlicense",
    stats: {
      work_count: 1,
      chunk_count: 2,
      node_count: 7,
      outgoing_edge_count: 2,
      reverse_backlink_count: 2,
      link_set_count: 0,
    },
    works: [
      {
        work: "roman-missal",
        work_title: "The Roman Missal (1913/1920 Westminster Edition)",
        text_status: "public_domain",
        language: "la-en",
        citation_scheme: "vulgate",
        toc_path: "toc/roman-missal.json",
        routing_path: "routes/roman-missal.json",
        chunk_count: 2,
        node_count: 7,
        default_chunk_id: "sancti.09_15_seven_sorrows_bvm",
        default_node_id: "roman-missal:sancti.09_15_seven_sorrows_bvm.introit",
        outgoing_edge_count: 2,
        incoming_backlink_count: 2,
      },
    ],
  };

  const routesManifest: RoutesManifestData = {
    schema_version: "1.0.0",
    works: {
      "roman-missal": {
        strategy: "work_map",
        index_path: "routes/roman-missal.json",
      },
    },
  };

  const missalRoutes: WorkMapRouteIndex = {
    schema_version: "1.0.0",
    work: "roman-missal",
    work_title: "The Roman Missal (1913/1920 Westminster Edition)",
    node_count: 7,
    nodes: {
      "roman-missal:sancti.09_15_seven_sorrows_bvm.introit":
        "sancti.09_15_seven_sorrows_bvm",
      "roman-missal:sancti.09_15_seven_sorrows_bvm.sequence_01":
        "sancti.09_15_seven_sorrows_bvm",
      "roman-missal:sancti.09_15_seven_sorrows_bvm.sequence_02":
        "sancti.09_15_seven_sorrows_bvm",
      "roman-missal:sancti.09_15_seven_sorrows_bvm.collect":
        "sancti.09_15_seven_sorrows_bvm",
      "roman-missal:sancti.09_15_seven_sorrows_bvm.preface":
        "sancti.09_15_seven_sorrows_bvm",
      "roman-missal:ordo.prefaces.07_easter": "ordo.prefaces",
      "roman-missal:ordo.prefaces.01_common": "ordo.prefaces",
    },
  };

  const sorrowsChunk: GenericPublicDomainChunkData = {
    schema_version: "1.0.0",
    work: "roman-missal",
    work_title: "The Roman Missal (1913/1920 Westminster Edition)",
    text_status: "public_domain",
    chunk_id: "sancti.09_15_seven_sorrows_bvm",
    title: "The Seven Sorrows of the B. V. Mary",
    breadcrumb:
      "Proper of the Saints > The Seven Sorrows of the B. V. Mary",
    division: "sancti",
    division_title: "Proper of the Saints",
    mass_id: "sancti.09_15_seven_sorrows_bvm",
    mass_title: "The Seven Sorrows of the B. V. Mary",
    latin_incipit: "STABANT juxta Crucem Jesu",
    liturgical_rank: "Double of the 2nd Class",
    liturgical_color: "White",
    roman_station: "St. Peter's",
    feast_date: "09-15",
    season: "sancti",
    prev_chunk_id: null,
    next_chunk_id: "ordo.prefaces",
    links_path: "links/roman-missal/sancti.09_15_seven_sorrows_bvm.json",
    outgoing_count: 2,
    backlink_count: 1,
    node_count: 5,
    nodes: [
      {
        id: "roman-missal:sancti.09_15_seven_sorrows_bvm.introit",
        mass_id: "sancti.09_15_seven_sorrows_bvm",
        title: "Introit",
        latin_incipit: "STABANT juxta Crucem Jesu",
        rubrics: ["On September 15 commemorate St. Nicomedes in Low Masses."],
        latin_text:
          "STABANT juxta Crucem Jesu Mater ejus. V. Mulier, ecce filius tuus. R. Ecce mater tua.",
        text: "THERE stood by the Cross of Jesus His Mother. V. Woman, behold thy son. R. Behold thy Mother.",
        label: "The Seven Sorrows of the B. V. Mary: Introit",
        outgoing_count: 0,
        backlink_count: 1,
      },
      {
        id: "roman-missal:sancti.09_15_seven_sorrows_bvm.collect",
        mass_id: "sancti.09_15_seven_sorrows_bvm",
        title: "Collect",
        rubrics: ["Collect for Sept. 15."],
        text: "O GOD, at Whose Passion a sword of sorrow did pierce the soul of Mary: grant us the happy effect of Thy Passion.",
        notes: ["Westminster Edition note on Collect."],
        label: "The Seven Sorrows of the B. V. Mary: Collect",
        outgoing_count: 0,
        backlink_count: 0,
      },
      {
        id: "roman-missal:sancti.09_15_seven_sorrows_bvm.sequence_01",
        mass_id: "sancti.09_15_seven_sorrows_bvm",
        title: "Sequence: Stabat Mater dolorosa (Stanza 1)",
        latin_incipit: "Stabat Mater dolorosa",
        rubrics: ["In Votive Masses the following Sequence is omitted."],
        latin_text:
          "STABAT Mater dolorosa\nJuxta Crucem lacrymosa,\nDum pendebat Filius.",
        text: "At the Cross her station keeping,\nStood the mournful Mother weeping\nClose to Jesus to the last.",
        poetry: true,
        stanza_start: true,
        label:
          "The Seven Sorrows of the B. V. Mary: Sequence: Stabat Mater dolorosa (Stanza 1)",
        outgoing_count: 0,
        backlink_count: 0,
      },
      {
        id: "roman-missal:sancti.09_15_seven_sorrows_bvm.sequence_02",
        mass_id: "sancti.09_15_seven_sorrows_bvm",
        title: "Sequence: Stabat Mater dolorosa (Stanza 2)",
        latin_text:
          "O quam tristis et afflicta\nFuit illa benedicta\nMater Unigeniti.",
        text: "Oh, how sad and sore distressed\nWas that Mother highly blessed\nOf the sole-begotten One!",
        poetry: true,
        stanza_start: true,
        label:
          "The Seven Sorrows of the B. V. Mary: Sequence: Stabat Mater dolorosa (Stanza 2)",
        outgoing_count: 0,
        backlink_count: 0,
      },
      {
        id: "roman-missal:sancti.09_15_seven_sorrows_bvm.preface",
        mass_id: "sancti.09_15_seven_sorrows_bvm",
        title: "Preface",
        text: "No. 7, page 17; see also Common Preface.",
        citations: [
          {
            target: "roman-missal:ordo.prefaces.07_easter",
            display: "Preface No. 7",
          },
          {
            raw: "Preface No. 1",
            label: "Common Preface",
            scheme: "roman-missal",
            target: "roman-missal:ordo.prefaces.01_common",
          },
        ],
        label: "The Seven Sorrows of the B. V. Mary: Preface",
        outgoing_count: 2,
        backlink_count: 0,
      },
    ],
  };

  const prefacesChunk: GenericPublicDomainChunkData = {
    schema_version: "1.0.0",
    work: "roman-missal",
    work_title: "The Roman Missal (1913/1920 Westminster Edition)",
    text_status: "public_domain",
    chunk_id: "ordo.prefaces",
    title: "The Prefaces",
    breadcrumb: "Ordinary of the Mass > The Prefaces",
    division: "ordo",
    division_title: "Ordinary of the Mass",
    mass_id: "ordo.prefaces",
    mass_title: "The Prefaces",
    prev_chunk_id: "sancti.09_15_seven_sorrows_bvm",
    next_chunk_id: null,
    links_path: "links/roman-missal/ordo.prefaces.json",
    outgoing_count: 0,
    backlink_count: 2,
    node_count: 2,
    nodes: [
      {
        id: "roman-missal:ordo.prefaces.07_easter",
        mass_id: "ordo.prefaces",
        title: "Preface No. 7 (Easter)",
        latin_text: "VERE dignum et justum est, aequum et salutare.",
        text: "IT is truly meet and just, right and salutary.",
        label: "The Prefaces: Preface No. 7 (Easter)",
        outgoing_count: 0,
        backlink_count: 1,
      },
      {
        id: "roman-missal:ordo.prefaces.01_common",
        mass_id: "ordo.prefaces",
        title: "Common Preface",
        latin_text: "Per omnia saecula saeculorum. R. Amen.",
        text: "World without end. R. Amen.",
        label: "The Prefaces: Common Preface",
        outgoing_count: 0,
        backlink_count: 1,
      },
    ],
  };

  const sorrowsLinks: ChunkLinksData = {
    schema_version: "1.0.0",
    work: "roman-missal",
    work_title: "The Roman Missal (1913/1920 Westminster Edition)",
    text_status: "public_domain",
    chunk_id: "sancti.09_15_seven_sorrows_bvm",
    outgoing_count: 2,
    backlink_count: 1,
    outgoing: {
      "roman-missal:sancti.09_15_seven_sorrows_bvm.preface": [
        {
          target: "roman-missal:ordo.prefaces.07_easter",
          target_work: "roman-missal",
          target_work_title: "The Roman Missal (1913/1920 Westminster Edition)",
          target_text_status: "public_domain",
          target_chunk_id: "ordo.prefaces",
          target_label: "The Prefaces: Preface No. 7 (Easter)",
          target_breadcrumb: "Ordinary of the Mass > The Prefaces",
          relationship: "cross_reference",
          origin: "inline_citation",
          citation_label: "Preface No. 7",
          snippet: "IT is truly meet and just, right and salutary.",
        },
      ],
    },
    backlinks: {
      "roman-missal:sancti.09_15_seven_sorrows_bvm.introit": [
        {
          source: "roman-missal:ordo.prefaces.01_common",
          source_work: "roman-missal",
          source_work_title: "The Roman Missal (1913/1920 Westminster Edition)",
          source_text_status: "public_domain",
          source_chunk_id: "ordo.prefaces",
          source_label: "The Prefaces: Common Preface",
          source_breadcrumb: "Ordinary of the Mass > The Prefaces",
          relationship: "cross_reference",
          origin: "inline_citation",
          snippet: "World without end. R. Amen.",
        },
      ],
    },
  };

  return {
    "/data/catalog.json": catalog,
    "/data/routes.json": routesManifest,
    "/data/routes/roman-missal.json": missalRoutes,
    "/data/chunks/roman-missal/sancti.09_15_seven_sorrows_bvm.json":
      sorrowsChunk,
    "/data/chunks/roman-missal/ordo.prefaces.json": prefacesChunk,
    "/data/links/roman-missal/sancti.09_15_seven_sorrows_bvm.json":
      sorrowsLinks,
  };
}

describe("RomanMissalRenderer", () => {
  beforeEach(() => {
    window.history.replaceState(null, "", "/");
    window.localStorage.clear();
    document.documentElement.dataset.readerMode = "study";
    delete document.documentElement.dataset.missalLanguage;
  });

  it("formats feast dates and liturgical seasons cleanly", () => {
    expect(formatMissalFeastDate("09-15")).toBe("September 15");
    expect(formatMissalFeastDate("04-25")).toBe("April 25");
    expect(formatMissalFeastDate("movable")).toBe("movable");
    expect(formatMissalFeastDate(undefined)).toBeNull();

    expect(formatMissalSeason("after_pentecost")).toBe("Time after Pentecost");
    expect(formatMissalSeason("dead")).toBe("Masses for the Dead");
    expect(formatMissalSeason("easter")).toBe("Eastertide");
    expect(formatMissalSeason("custom_season")).toBe("Custom Season");
    expect(formatMissalSeason(undefined)).toBeNull();
  });

  it("declares responsive 92ch parallel spread CSS rules for desktop Read Mode", () => {
    expect(globalCss).toContain(
      '.read-book__paper--roman-missal[data-missal-language="bilingual"]',
    );
    expect(globalCss).toContain("max-width: 92ch;");
    expect(globalCss).toContain(
      "grid-template-columns: minmax(0, 1fr) minmax(0, 1fr);",
    );
    expect(globalCss).toContain("grid-column: 1 / -1;");
  });

  it("renders Read Mode bilingual spread, metadata banner, rubrics, versicles, poetry stanzas, and non-Latin fallback", async () => {
    window.localStorage.setItem("canon-contextus-reader-mode", "read");
    window.location.hash =
      "#roman-missal:sancti.09_15_seven_sorrows_bvm.introit";

    const client = createDataClient({
      baseUrl: "/data/",
      fetchFn: createMockFetch(createMissalFixtureMap()),
    });

    const { container } = render(<App client={client} />);

    // Metadata banner
    const banner = await screen.findByRole("region", {
      name: "Mass Metadata and Language",
    });
    expect(
      within(banner).getByText("STABANT juxta Crucem Jesu"),
    ).toBeInTheDocument();
    expect(within(banner).getByText("White")).toBeInTheDocument();
    expect(
      within(banner).getByText("Double of the 2nd Class"),
    ).toBeInTheDocument();
    expect(within(banner).getByText("September 15")).toBeInTheDocument();
    expect(
      within(banner).getByText("Proper of the Saints"),
    ).toBeInTheDocument();
    expect(within(banner).getByText("Station: St. Peter's")).toBeInTheDocument();

    // Paper element exposes data-missal-language="bilingual"
    const paper = container.querySelector(".read-book__paper--roman-missal");
    expect(paper).toHaveAttribute("data-missal-language", "bilingual");

    // Introit has parallel Latin and English columns with rubric and V./R. markers
    const introitEl = container.querySelector(
      '[data-node-id="roman-missal:sancti.09_15_seven_sorrows_bvm.introit"]',
    );
    expect(introitEl).not.toBeNull();
    expect(
      introitEl?.querySelector(".missal-node__columns--parallel"),
    ).not.toBeNull();
    expect(introitEl?.querySelector(".missal-col--latin")).not.toBeNull();
    expect(introitEl?.querySelector(".missal-col--english")).not.toBeNull();
    expect(
      within(introitEl as HTMLElement).getByText(
        "On September 15 commemorate St. Nicomedes in Low Masses.",
      ),
    ).toBeInTheDocument();
    const versicles = introitEl?.querySelectorAll(".missal-versicle") ?? [];
    expect(versicles.length).toBeGreaterThanOrEqual(3);

    // Non-Latin Collect falls back gracefully to single column without empty Latin block
    const collectEl = container.querySelector(
      '[data-node-id="roman-missal:sancti.09_15_seven_sorrows_bvm.collect"]',
    );
    expect(
      collectEl?.querySelector(".missal-node__columns--single"),
    ).not.toBeNull();
    expect(collectEl?.querySelector(".missal-col--latin")).toBeNull();

    // Sequence renders single grouped heading and stanza lines
    expect(
      screen.getAllByRole("heading", {
        name: "Sequence: Stabat Mater dolorosa",
      }),
    ).toHaveLength(1);
    const stanza1 = container.querySelector(
      '[data-node-id="roman-missal:sancti.09_15_seven_sorrows_bvm.sequence_01"]',
    );
    expect(stanza1).toHaveClass("missal-node--poetry", "missal-node--stanza-start");
    expect(
      stanza1?.querySelectorAll(".missal-col--latin .missal-poetry__line"),
    ).toHaveLength(3);
    expect(
      stanza1?.querySelectorAll(".missal-col--english .missal-poetry__line"),
    ).toHaveLength(3);
    expect(
      container.querySelector(
        '[data-node-id="roman-missal:sancti.09_15_seven_sorrows_bvm.sequence_02"]',
      ),
    ).toHaveClass("missal-node--poetry-cont");

    // Distraction-free Read Mode omits study badges & inline citation chips, keeps endnotes
    expect(container.querySelector(".node-links-badge")).toBeNull();
    expect(container.querySelector(".study-node__citations")).toBeNull();
    expect(
      screen.getByText("Westminster Edition note on Collect."),
    ).toBeInTheDocument();
  });

  it("syncs Parallel | English | Latin toggles between Missal banner, Aa menu, localStorage, and Study Mode", async () => {
    const user = userEvent.setup();
    window.localStorage.setItem("canon-contextus-reader-mode", "read");
    window.location.hash =
      "#roman-missal:sancti.09_15_seven_sorrows_bvm.introit";

    const client = createDataClient({
      baseUrl: "/data/",
      fetchFn: createMockFetch(createMissalFixtureMap()),
    });

    const { container } = render(<App client={client} />);
    await screen.findByRole("region", { name: "Mass Metadata and Language" });

    // Switch to English via Missal banner
    const englishBtn = screen.getByRole("button", {
      name: "Missal language English",
    });
    await user.click(englishBtn);

    const paper = container.querySelector(".read-book__paper--roman-missal");
    expect(paper).toHaveAttribute("data-missal-language", "english");
    expect(document.documentElement.dataset.missalLanguage).toBe("english");
    expect(
      JSON.parse(
        window.localStorage.getItem(READER_SETTINGS_STORAGE_KEY) ?? "{}",
      ).missalLanguage,
    ).toBe("english");
    expect(container.querySelector(".missal-col--latin")).toBeNull();
    expect(container.querySelectorAll(".missal-col--english").length).toBe(5);

    // Open Aa menu and verify English is active, then switch to Latin
    await user.click(screen.getByRole("button", { name: "Aa Display Options" }));
    const dialog = screen.getByRole("dialog", { name: "Display Options" });
    expect(
      within(dialog).getByRole("button", { name: "Missal language English" }),
    ).toHaveAttribute("aria-pressed", "true");
    await user.click(
      within(dialog).getByRole("button", { name: "Missal language Latin" }),
    );
    await user.keyboard("{Escape}");

    expect(paper).toHaveAttribute("data-missal-language", "latin");
    // Bilingual Introit shows Latin only
    const introitEl = container.querySelector(
      '[data-node-id="roman-missal:sancti.09_15_seven_sorrows_bvm.introit"]',
    );
    expect(introitEl?.querySelector(".missal-col--latin")).not.toBeNull();
    expect(introitEl?.querySelector(".missal-col--english")).toBeNull();
    // Non-Latin Collect falls back gracefully to English with quiet badge
    const collectEl = container.querySelector(
      '[data-node-id="roman-missal:sancti.09_15_seven_sorrows_bvm.collect"]',
    );
    expect(collectEl?.querySelector(".missal-col--english")).not.toBeNull();
    expect(
      within(collectEl as HTMLElement).getByText("English only"),
    ).toBeInTheDocument();

    // Switch to Study Mode and confirm Latin setting carried over
    await user.click(screen.getByRole("button", { name: "Study" }));
    const studyRenderer = container.querySelector(
      ".renderer-roman-missal--study",
    );
    expect(studyRenderer).toHaveAttribute("data-missal-language", "latin");

    // Toggle back to Parallel inside Study Mode
    await user.click(
      screen.getByRole("button", { name: "Missal language Parallel" }),
    );
    expect(studyRenderer).toHaveAttribute("data-missal-language", "bilingual");
    expect(
      JSON.parse(
        window.localStorage.getItem(READER_SETTINGS_STORAGE_KEY) ?? "{}",
      ).missalLanguage,
    ).toBe("bilingual");
  });

  it("renders Study Mode stacked bilingual nodes, NodeLinkBadge backlinks, and clickable intra-Missal display/label citation chips", async () => {
    const user = userEvent.setup();
    window.localStorage.setItem("canon-contextus-reader-mode", "study");
    window.location.hash =
      "#roman-missal:sancti.09_15_seven_sorrows_bvm.introit";

    const client = createDataClient({
      baseUrl: "/data/",
      fetchFn: createMockFetch(createMissalFixtureMap()),
    });

    const { container } = render(<App client={client} />);
    await screen.findByRole("region", { name: "Mass Metadata and Language" });

    // Study Mode renders Latin and English stacked with column labels
    const introitEl = container.querySelector(
      '[data-node-id="roman-missal:sancti.09_15_seven_sorrows_bvm.introit"]',
    );
    expect(
      within(introitEl as HTMLElement).getByText("Latin"),
    ).toBeInTheDocument();
    expect(
      within(introitEl as HTMLElement).getByText("English"),
    ).toBeInTheDocument();

    // NodeLinkBadge displays backlink count for Introit (0 out | 1 back)
    expect(
      screen.getByRole("button", {
        name: /Connections for The Seven Sorrows of the B\. V\. Mary: Introit: 0 outgoing, 1 backlinks/i,
      }),
    ).toBeInTheDocument();

    // Both `{ display, target }` and `{ label, target }` intra-Missal chips render non-empty labels
    const prefaceNo7Chip = screen.getByRole("button", {
      name: "Preface No. 7",
    });
    expect(prefaceNo7Chip).toHaveClass("citation-chip--missal");
    expect(
      screen.getByRole("button", { name: "Common Preface" }),
    ).toBeInTheDocument();

    // Clicking intra-Missal chip opens target node in card k + 1
    await user.click(prefaceNo7Chip);
    await waitFor(() => {
      expect(window.location.hash).toBe(
        "#roman-missal:sancti.09_15_seven_sorrows_bvm.introit|roman-missal:ordo.prefaces.07_easter",
      );
    });
    expect(
      await screen.findByRole("heading", { name: "The Prefaces" }),
    ).toBeInTheDocument();
  });
});
