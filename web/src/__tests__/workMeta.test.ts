import { describe, expect, it } from "vitest";
import {
  formatCardSummaryFromChunk,
  getWorkDisplayMeta,
  getWorkPriority,
  isMagisterialWork,
} from "../lib/workMeta";
import type { GenericPublicDomainChunkData } from "../types/corpus";

describe("workMeta roman-missal registration", () => {
  it("registers roman-missal metadata, priority, and magisterial classification", () => {
    expect(getWorkDisplayMeta("roman-missal")).toEqual({
      shortLabel: "Roman Missal",
      badgeLabel: "Roman Missal",
      categoryLabel: "Liturgy",
      priority: 2,
      isMagisterial: true,
    });
    expect(isMagisterialWork("roman-missal")).toBe(true);
    expect(getWorkPriority("catechism-of-trent")).toBeLessThan(
      getWorkPriority("roman-missal"),
    );
    expect(getWorkPriority("baltimore-catechism")).toBeLessThan(
      getWorkPriority("roman-missal"),
    );
    expect(getWorkPriority("roman-missal")).toBeLessThan(
      getWorkPriority("catechism-ccc"),
    );
    expect(getWorkPriority("catechism-ccc")).toBeLessThan(
      getWorkPriority("douay-rheims"),
    );
  });

  it("formats card summaries using mass_title with fallback to section title", () => {
    const baseChunk: GenericPublicDomainChunkData = {
      schema_version: "1.0.0",
      work: "roman-missal",
      work_title: "The Roman Missal (1913/1920 Westminster Edition)",
      text_status: "public_domain",
      chunk_id: "ordo.canon",
      title: "Canon of the Mass",
      breadcrumb: "The Ordinary and Canon of the Mass > Canon of the Mass",
      division: "ordo",
      division_title: "The Ordinary and Canon of the Mass",
      mass_id: "ordo.canon",
      mass_title: "The Canon of the Mass (Te Igitur through Per Ipsum)",
      prev_chunk_id: "ordo.prefaces",
      next_chunk_id: "ordo.communion",
      links_path: "links/roman-missal/ordo.canon.json",
      outgoing_count: 1,
      backlink_count: 2,
      node_count: 1,
      nodes: [
        {
          id: "roman-missal:ordo.canon.04_consecration",
          label: "Consecration",
          mass_id: "ordo.canon",
          latin_incipit: "Qui pridie",
          latin_text: "Qui pridie quam pateretur.",
          rubrics: ["Taking the Host into His hands."],
          text: "Who the day before He suffered.",
          outgoing_count: 1,
          backlink_count: 2,
        },
      ],
    };

    expect(
      formatCardSummaryFromChunk(
        baseChunk,
        "roman-missal:ordo.canon.04_consecration",
      ),
    ).toEqual({
      work: "roman-missal",
      workTitle: "The Roman Missal (1913/1920 Westminster Edition)",
      shortWorkLabel: "Roman Missal",
      passageLabel: "The Canon of the Mass (Te Igitur through Per Ipsum)",
      fullTitle:
        "The Roman Missal (1913/1920 Westminster Edition): Canon of the Mass",
    });

    const withoutMassTitle: GenericPublicDomainChunkData = {
      ...baseChunk,
      mass_title: undefined,
      title: "Ordinary Prayers",
    };
    expect(
      formatCardSummaryFromChunk(
        withoutMassTitle,
        "roman-missal:ordo.canon.04_consecration",
      ).passageLabel,
    ).toBe("Ordinary Prayers");
  });
});
