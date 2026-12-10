import { describe, expect, it } from "vitest";
import { createDataClient } from "../data/client";
import {
  normalizeBookKey,
  parseRomanNumeral,
  resolveCitationJump,
  resolveCitationJumpWithClient,
} from "../lib/citationJump";
import {
  createExtendedFixtureMap,
  createMockFetch,
  MOCK_VERSIFICATION,
} from "../test/mockFixtures";

describe("Dual-versification & Catechism citation jump resolver", () => {
  it("normalizes book keys and parses Roman numerals cleanly", () => {
    expect(normalizeBookKey("III Kings")).toBe("3 kings");
    expect(normalizeBookKey("St. Matt.")).toBe("st matt");
    expect(normalizeBookKey("1Cor")).toBe("1 cor");
    expect(parseRomanNumeral("vi.")).toBe(6);
    expect(parseRomanNumeral("XVI")).toBe(16);
    expect(parseRomanNumeral("cxix")).toBe(119);
    expect(parseRomanNumeral("invalid")).toBeNull();
  });

  it("surfaces disambiguated candidates for Ps 23:1 across Auto, Modern, and Vulgate modes", () => {
    const autoHits = resolveCitationJump("Ps 23:1", MOCK_VERSIFICATION, {
      schemeMode: "auto",
    });
    expect(autoHits.map((h) => h.nodeId)).toEqual([
      "douay-rheims:Ps.22.1",
      "douay-rheims:Ps.23.1",
    ]);
    expect(autoHits[0].label).toBe(
      "Psalm 22:1 (Douay-Rheims) [from Modern Ps 23:1]",
    );
    expect(autoHits[1].label).toBe("Psalm 23:1 (Douay-Rheims Vulgate)");

    const modernHits = resolveCitationJump("Ps 23:1", MOCK_VERSIFICATION, {
      schemeMode: "modern",
    });
    expect(modernHits.map((h) => h.nodeId)).toEqual(["douay-rheims:Ps.22.1"]);

    const vulgateHits = resolveCitationJump("Ps 23:1", MOCK_VERSIFICATION, {
      schemeMode: "vulgate",
    });
    expect(vulgateHits.map((h) => h.nodeId)).toEqual(["douay-rheims:Ps.23.1"]);
  });

  it("disambiguates 1 Kings 16:1 across Vulgate 1 Samuel and Modern 1 Kings (3 Kings)", () => {
    const autoHits = resolveCitationJump("1 Kings 16:1", MOCK_VERSIFICATION, {
      schemeMode: "auto",
    });
    expect(autoHits.map((h) => h.nodeId)).toEqual([
      "douay-rheims:1Sam.16.1",
      "douay-rheims:1Kgs.16.1",
    ]);
    expect(autoHits[0].label).toBe(
      "1 Kings 16:1 (Vulgate / Modern 1 Samuel 16:1)",
    );
    expect(autoHits[1].label).toBe("3 Kings 16:1 (Modern 1 Kings 16:1)");

    const modernOnly = resolveCitationJump(
      "1 Kings 16:1",
      MOCK_VERSIFICATION,
      { schemeMode: "modern" },
    );
    expect(modernOnly.map((h) => h.nodeId)).toEqual(["douay-rheims:1Kgs.16.1"]);

    const vulgateOnly = resolveCitationJump(
      "1 Kings 16:1",
      MOCK_VERSIFICATION,
      { schemeMode: "vulgate" },
    );
    expect(vulgateOnly.map((h) => h.nodeId)).toEqual([
      "douay-rheims:1Sam.16.1",
    ]);
  });

  it("resolves Arabic, Roman numeral, Prologue, deuterocanonical, and boundary fallback verses", () => {
    const john654 = resolveCitationJump("John 6:54", MOCK_VERSIFICATION, {
      schemeMode: "auto",
    });
    expect(john654[0].nodeId).toBe("douay-rheims:John.6.54");

    const jn653 = resolveCitationJump("Jn 6:53", MOCK_VERSIFICATION, {
      schemeMode: "auto",
    });
    expect(jn653.map((h) => h.nodeId)).toEqual([
      "douay-rheims:John.6.54",
      "douay-rheims:John.6.53",
    ]);
    expect(jn653[0].label).toBe("John 6:54 (Douay-Rheims) [from Modern Jn 6:53]");

    const romanJohn = resolveCitationJump("John vi. 54", MOCK_VERSIFICATION, {
      schemeMode: "auto",
    });
    expect(romanJohn).toHaveLength(1);
    expect(romanJohn[0].nodeId).toBe("douay-rheims:John.6.54");
    expect(romanJohn[0].matchedScheme).toBe("vulgate");

    const sam16 = resolveCitationJump("1 Sam 16:1", MOCK_VERSIFICATION, {
      schemeMode: "auto",
    });
    expect(sam16).toHaveLength(1);
    expect(sam16[0].nodeId).toBe("douay-rheims:1Sam.16.1");

    const eccli = resolveCitationJump("Eccli 24:1", MOCK_VERSIFICATION, {
      schemeMode: "auto",
    });
    expect(eccli).toHaveLength(1);
    expect(eccli[0].nodeId).toBe("douay-rheims:Sir.24.1");

    const sirProl = resolveCitationJump("Sir P:1", MOCK_VERSIFICATION, {
      schemeMode: "auto",
    });
    expect(sirProl).toHaveLength(1);
    expect(sirProl[0].nodeId).toBe("douay-rheims:Sir.P.1");

    const apoc = resolveCitationJump("Apoc 21:1", MOCK_VERSIFICATION, {
      schemeMode: "auto",
    });
    expect(apoc).toHaveLength(1);
    expect(apoc[0].nodeId).toBe("douay-rheims:Rev.21.1");

    const malModern = resolveCitationJump("Mal 4:5", MOCK_VERSIFICATION, {
      schemeMode: "modern",
    });
    expect(malModern).toHaveLength(1);
    expect(malModern[0].nodeId).toBe("douay-rheims:Mal.4.5");
    expect(malModern[0].exact).toBe(false);
    expect(malModern[0].schemeNote).toMatch(/boundary/i);

    const jude9 = resolveCitationJump("Jude 9", MOCK_VERSIFICATION, {
      schemeMode: "auto",
    });
    expect(jude9[0].nodeId).toBe("douay-rheims:Jude.1.9");

    const psSup = resolveCitationJump("Ps 21:1", MOCK_VERSIFICATION, {
      schemeMode: "vulgate",
    });
    expect(psSup[0].nodeId).toBe("douay-rheims:Ps.21.1");
    expect(psSup[0].schemeNote).toMatch(/superscription/i);
  });

  it("resolves book-only and chapter-only Scripture jumps with dual disambiguation", () => {
    const genesis = resolveCitationJump("Genesis", MOCK_VERSIFICATION, {
      schemeMode: "auto",
    });
    expect(genesis).toHaveLength(1);
    expect(genesis[0].nodeId).toBe("douay-rheims:Gen.1.1");

    const ps22 = resolveCitationJump("Psalm 22", MOCK_VERSIFICATION, {
      schemeMode: "auto",
    });
    expect(ps22.map((h) => h.nodeId)).toEqual([
      "douay-rheims:Ps.21",
      "douay-rheims:Ps.22",
    ]);

    const ps22Vulgate = resolveCitationJump("Psalm 22", MOCK_VERSIFICATION, {
      schemeMode: "vulgate",
    });
    expect(ps22Vulgate.map((h) => h.nodeId)).toEqual(["douay-rheims:Ps.22"]);
  });

  it("resolves direct Catechism jumps across CCC, Trent, and Baltimore (via client TOC/routes)", async () => {
    const client = createDataClient({
      baseUrl: "/data/",
      fetchFn: createMockFetch(createExtendedFixtureMap()),
    });

    const ccc = await resolveCitationJumpWithClient("CCC 1384", client);
    expect(ccc.map((h) => h.nodeId)).toEqual(["catechism-ccc:1384"]);
    expect(ccc[0].isExternal).toBe(true);

    const bareCcc = await resolveCitationJumpWithClient("1384", client);
    expect(bareCcc[0].nodeId).toBe("catechism-ccc:1384");

    const trent = await resolveCitationJumpWithClient("Trent 2.4.25", client);
    expect(trent.map((h) => h.nodeId)).toEqual(["catechism-of-trent:2.4.25"]);

    const bcQ = await resolveCitationJumpWithClient("Baltimore Q. 845", client);
    expect(bcQ.map((h) => h.nodeId)).toEqual(["baltimore-catechism:L22.Q845"]);

    const bcShort = await resolveCitationJumpWithClient("BC 845", client);
    expect(bcShort.map((h) => h.nodeId)).toEqual([
      "baltimore-catechism:L22.Q845",
    ]);

    const bcDirect = await resolveCitationJumpWithClient("L22.Q845", client);
    expect(bcDirect.map((h) => h.nodeId)).toEqual([
      "baltimore-catechism:L22.Q845",
    ]);

    const bcPrayer = await resolveCitationJumpWithClient(
      "Baltimore P.1",
      client,
    );
    expect(bcPrayer.map((h) => h.nodeId)).toEqual(["baltimore-catechism:P.1"]);
  });

  it("resolves Baltimore Q. 845 via TOC question_range even when routes map is unavailable", () => {
    const hits = resolveCitationJump("Baltimore Q. 845", null, {
      catechismContext: {
        baltimoreToc: {
          schema_version: "1.0.0",
          work: "baltimore-catechism",
          work_title: "Baltimore Catechism No. 3 (1885)",
          text_status: "public_domain",
          chunk_count: 1,
          sections: [
            {
              chunk_id: "L22",
              title: "Lesson 22: On the Holy Eucharist",
              breadcrumb: "Lesson 22",
              node_count: 30,
              first_node_id: "baltimore-catechism:L22.Q845",
              lesson: 22,
              question_range: [835, 864],
            },
          ],
        },
      },
    });
    expect(hits.map((h) => h.nodeId)).toEqual(["baltimore-catechism:L22.Q845"]);
  });
});
