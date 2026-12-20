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
import type { NodeWorkTocData, WorkMapRouteIndex } from "../types/corpus";

const MISSAL_JUMP_TOC: NodeWorkTocData = {
  schema_version: "1.0.0",
  work: "roman-missal",
  work_title: "The Roman Missal (1913/1920 Westminster Edition)",
  text_status: "public_domain",
  chunk_count: 10,
  sections: [
    {
      chunk_id: "ordo.preparatory",
      title:
        "Preparatory Prayers, Kyrie, Gloria, Collects, Epistle, Gospel, and Creed",
      breadcrumb: "The Ordinary and Canon of the Mass > Preparatory Prayers",
      node_count: 8,
      first_node_id: "roman-missal:ordo.preparatory.00_devotions_before_mass",
      division: "ordo",
      division_title: "The Ordinary and Canon of the Mass",
      mass_id: "ordo.preparatory",
      mass_title:
        "Preparatory Prayers, Kyrie, Gloria, Collects, Epistle, Gospel, and Creed",
    },
    {
      chunk_id: "christmas_midnight",
      title:
        "Nativity of Our Lord: First or Midnight Mass: Rubrics and Station",
      breadcrumb:
        "The Proper of the Season > Nativity of Our Lord: First or Midnight Mass",
      node_count: 10,
      first_node_id: "roman-missal:christmas_midnight.intro",
      division: "tempora",
      mass_id: "christmas_midnight",
    },
    {
      chunk_id: "christmas_dawn",
      title:
        "Nativity of Our Lord: Second Mass, at Break of Day: Rubrics and Station",
      breadcrumb:
        "The Proper of the Season > Nativity of Our Lord: Second Mass, at Break of Day",
      node_count: 10,
      first_node_id: "roman-missal:christmas_dawn.intro",
      division: "tempora",
      mass_id: "christmas_dawn",
    },
    {
      chunk_id: "christmas_day",
      title:
        "Nativity of Our Lord: Third Mass, in the Day-Time: Rubrics and Station",
      breadcrumb:
        "The Proper of the Season > Nativity of Our Lord: Third Mass, in the Day-Time",
      node_count: 10,
      first_node_id: "roman-missal:christmas_day.intro",
      division: "tempora",
      mass_id: "christmas_day",
    },
    {
      chunk_id: "sancti.02_11_apparition_bvm_lourdes",
      title: "Apparition of the Blessed Virgin Mary at Lourdes",
      breadcrumb:
        "Proper of the Saints > Apparition of the Blessed Virgin Mary at Lourdes",
      node_count: 1,
      first_node_id:
        "roman-missal:sancti.02_11_apparition_bvm_lourdes.mass_reference",
      division: "sancti",
      mass_id: "sancti.02_11_apparition_bvm_lourdes",
      mass_title: "Apparition of the Blessed Virgin Mary at Lourdes",
      feast_date: "02-11",
      season: "sancti",
    },
    {
      chunk_id: "ordo.canon",
      title: "The Canon of the Mass (Te Igitur through Per Ipsum)",
      breadcrumb: "The Ordinary and Canon of the Mass > The Canon of the Mass",
      node_count: 7,
      first_node_id: "roman-missal:ordo.canon.01_te_igitur_and_memento_living",
      division: "ordo",
      division_title: "The Ordinary and Canon of the Mass",
      mass_id: "ordo.canon",
      mass_title: "The Canon of the Mass (Te Igitur through Per Ipsum)",
      latin_incipit: "Te igitur, clementissime Pater",
    },
    {
      chunk_id: "lent_4_sunday",
      title: "Fourth Sunday in Lent (Laetare Sunday): Rubrics and Station",
      breadcrumb:
        "The Proper of the Season > Fourth Sunday in Lent (Laetare Sunday)",
      node_count: 10,
      first_node_id: "roman-missal:lent_4_sunday.intro",
      division: "tempora",
      mass_id: "lent_4_sunday",
      latin_incipit: "LAETARE Jerusalem et conventum",
    },
    {
      chunk_id: "easter_sunday",
      title:
        "Easter Sunday (The Resurrection of Our Lord): Rubrics and Station",
      breadcrumb: "The Proper of the Season > Easter Sunday",
      node_count: 15,
      first_node_id: "roman-missal:easter_sunday.intro",
      division: "tempora",
      mass_id: "easter_sunday",
      mass_title: "Easter Sunday (The Resurrection of Our Lord)",
      latin_incipit: "RESURREXI et adhuc tecum",
    },
    {
      chunk_id: "pentecost",
      title: "Whit-Sunday (Pentecost): Rubrics and Station",
      breadcrumb: "The Proper of the Season > Whit-Sunday (Pentecost)",
      node_count: 16,
      first_node_id: "roman-missal:pentecost.intro",
      division: "tempora",
      mass_id: "pentecost",
      mass_title: "Whit-Sunday (Pentecost)",
    },
    {
      chunk_id: "corpus_christi",
      title: "Feast of Corpus Christi: Rubrics and Station",
      breadcrumb: "The Proper of the Season > Feast of Corpus Christi",
      node_count: 23,
      first_node_id: "roman-missal:corpus_christi.intro",
      division: "tempora",
      mass_id: "corpus_christi",
      mass_title: "Feast of Corpus Christi",
      latin_incipit: "CIBAVIT eos ex adipe",
    },
    {
      chunk_id: "sancti.08_15_assumption_bvm",
      title: "The Assumption of the B. V. Mary",
      breadcrumb: "Proper of the Saints > The Assumption of the B. V. Mary",
      node_count: 9,
      first_node_id: "roman-missal:sancti.08_15_assumption_bvm.introit",
      division: "sancti",
      mass_id: "sancti.08_15_assumption_bvm",
      mass_title: "The Assumption of the B. V. Mary",
      latin_incipit: "GAUDEAMUS omnes in Domino",
      feast_date: "08-15",
      season: "sancti",
    },
    {
      chunk_id: "sancti.09_15_seven_sorrows_bvm",
      title: "The Seven Sorrows of the B. V. Mary",
      breadcrumb: "Proper of the Saints > The Seven Sorrows of the B. V. Mary",
      node_count: 24,
      first_node_id: "roman-missal:sancti.09_15_seven_sorrows_bvm.introit",
      division: "sancti",
      mass_id: "sancti.09_15_seven_sorrows_bvm",
      mass_title: "The Seven Sorrows of the B. V. Mary",
      feast_date: "09-15",
      season: "sancti",
    },
    {
      chunk_id: "sancti.11_02_all_souls",
      title:
        "All Souls' Day: Solemn Commemoration of all the Faithful Departed",
      breadcrumb: "Proper of the Saints > All Souls' Day",
      node_count: 1,
      first_node_id: "roman-missal:sancti.11_02_all_souls.mass_reference",
      division: "sancti",
      mass_id: "sancti.11_02_all_souls",
      mass_title:
        "All Souls' Day: Solemn Commemoration of all the Faithful Departed",
      feast_date: "11-02",
      season: "sancti",
    },
    {
      chunk_id: "commune.confessor_bishop_1",
      title: "Common of a Confessor that is a Bishop: Mass I (Statuit)",
      breadcrumb: "Common of Saints > Confessor Bishop I",
      node_count: 10,
      first_node_id: "roman-missal:commune.confessor_bishop_1.introit",
      division: "commune",
      mass_id: "commune.confessor_bishop_1",
      latin_incipit: "STATUIT ei Dominus testamentum",
    },
    {
      chunk_id: "votive.requiem",
      title:
        "Masses for the Dead (Requiem Mass, Common and Particular Occasions)",
      breadcrumb: "Votive Masses > Requiem Mass",
      node_count: 69,
      first_node_id: "roman-missal:votive.requiem.intro",
      division: "votive",
      mass_id: "votive.requiem",
      latin_incipit: "REQUIEM aeternam dona eis",
      season: "dead",
    },
    {
      chunk_id: "votive.all_souls_day",
      title:
        "All Souls' Day (Nov. 2): Commemoration of all the Faithful Departed (Three Masses)",
      breadcrumb: "Votive Masses > All Souls' Day",
      node_count: 9,
      first_node_id: "roman-missal:votive.all_souls_day.intro",
      division: "votive",
      mass_id: "votive.all_souls_day",
      feast_date: "November 2",
      season: "dead",
    },
  ],
};

const MISSAL_JUMP_ROUTES: WorkMapRouteIndex = {
  schema_version: "1.0.0",
  work: "roman-missal",
  work_title: "The Roman Missal (1913/1920 Westminster Edition)",
  node_count: 18,
  nodes: {
    "roman-missal:christmas_midnight.intro": "christmas_midnight",
    "roman-missal:christmas_dawn.intro": "christmas_dawn",
    "roman-missal:christmas_day.intro": "christmas_day",
    "roman-missal:sancti.02_11_apparition_bvm_lourdes.mass_reference":
      "sancti.02_11_apparition_bvm_lourdes",
    "roman-missal:ordo.preparatory.03_introit_and_kyrie": "ordo.preparatory",
    "roman-missal:ordo.preparatory.04_gloria_in_excelsis": "ordo.preparatory",
    "roman-missal:ordo.preparatory.07_nicene_creed": "ordo.preparatory",
    "roman-missal:ordo.canon.01_te_igitur_and_memento_living": "ordo.canon",
    "roman-missal:ordo.canon.04_consecration": "ordo.canon",
    "roman-missal:ordo.concluding.03_last_gospel": "ordo.concluding",
    "roman-missal:easter_sunday.intro": "easter_sunday",
    "roman-missal:easter_sunday.gospel": "easter_sunday",
    "roman-missal:easter_sunday.sequence_01": "easter_sunday",
    "roman-missal:pentecost.sequence_01": "pentecost",
    "roman-missal:corpus_christi.intro": "corpus_christi",
    "roman-missal:corpus_christi.gospel": "corpus_christi",
    "roman-missal:corpus_christi.sequence_01": "corpus_christi",
    "roman-missal:sancti.08_15_assumption_bvm.introit":
      "sancti.08_15_assumption_bvm",
    "roman-missal:sancti.09_15_seven_sorrows_bvm.sequence_01":
      "sancti.09_15_seven_sorrows_bvm",
    "roman-missal:votive.requiem.intro": "votive.requiem",
    "roman-missal:votive.requiem.sequence_01": "votive.requiem",
    "roman-missal:votive.all_souls_day.intro": "votive.all_souls_day",
  },
};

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

  it("resolves Roman Missal feast, date, incipit, Ordinary, Sequence, canonical ID, and proper-part queries", () => {
    const missalContext = {
      missalToc: MISSAL_JUMP_TOC,
      missalRoutes: MISSAL_JUMP_ROUTES,
    };

    const easter = resolveCitationJump("Missal Easter Sunday", null, {
      missalContext,
    });
    expect(easter[0].nodeId).toBe("roman-missal:easter_sunday.intro");
    expect(easter[0].kind).toBe("liturgy");
    expect(easter[0].matchedScheme).toBe("liturgy");

    const easterGospel = resolveCitationJump(
      "Missal Easter Sunday Gospel",
      null,
      { missalContext },
    );
    expect(easterGospel[0].nodeId).toBe("roman-missal:easter_sunday.gospel");
    expect(easterGospel[0].label).toContain("Gospel");

    const corpus = resolveCitationJump("Roman Missal Corpus Christi", null, {
      missalContext,
    });
    expect(corpus[0].nodeId).toBe("roman-missal:corpus_christi.intro");

    const corpusSeq = resolveCitationJump(
      "Missal Corpus Christi Sequence",
      null,
      { missalContext },
    );
    expect(corpusSeq[0].nodeId).toBe(
      "roman-missal:corpus_christi.sequence_01",
    );

    const feastCorpus = resolveCitationJump("Feast of Corpus Christi", null, {
      missalContext,
    });
    expect(feastCorpus[0].nodeId).toBe("roman-missal:corpus_christi.intro");

    const aug15 = resolveCitationJump("Missal Aug 15", null, { missalContext });
    expect(aug15[0].nodeId).toBe(
      "roman-missal:sancti.08_15_assumption_bvm.introit",
    );
    expect(aug15[0].secondaryLabel).toContain("August 15");

    const numericDate = resolveCitationJump("Missal 08-15", null, {
      missalContext,
    });
    expect(numericDate[0].nodeId).toBe(
      "roman-missal:sancti.08_15_assumption_bvm.introit",
    );

    const slashDate = resolveCitationJump("Missal 8/15", null, {
      missalContext,
    });
    expect(slashDate[0].nodeId).toBe(
      "roman-missal:sancti.08_15_assumption_bvm.introit",
    );

    const massAssumption = resolveCitationJump("Mass of the Assumption", null, {
      missalContext,
    });
    expect(massAssumption[0].nodeId).toBe(
      "roman-missal:sancti.08_15_assumption_bvm.introit",
    );

    const nov2 = resolveCitationJump("Missal Nov 2", null, { missalContext });
    expect(nov2.map((h) => h.nodeId)).toEqual([
      "roman-missal:votive.all_souls_day.intro",
      "roman-missal:sancti.11_02_all_souls.mass_reference",
    ]);

    const nov2Numeric = resolveCitationJump("Missal 11-02", null, {
      missalContext,
    });
    expect(nov2Numeric.map((h) => h.nodeId)).toEqual([
      "roman-missal:votive.all_souls_day.intro",
      "roman-missal:sancti.11_02_all_souls.mass_reference",
    ]);

    const dec25 = resolveCitationJump("Missal Dec 25", null, { missalContext });
    expect(dec25.map((h) => h.nodeId)).toEqual([
      "roman-missal:christmas_day.intro",
      "roman-missal:christmas_midnight.intro",
      "roman-missal:christmas_dawn.intro",
    ]);

    const christmas = resolveCitationJump("Missal Christmas", null, {
      missalContext,
    });
    expect(christmas[0].nodeId).toBe("roman-missal:christmas_day.intro");

    const statuit = resolveCitationJump("Missal Statuit", null, {
      missalContext,
    });
    expect(statuit[0].nodeId).toBe(
      "roman-missal:commune.confessor_bishop_1.introit",
    );

    const laetare = resolveCitationJump("Missal Laetare", null, {
      missalContext,
    });
    expect(laetare[0].nodeId).toBe("roman-missal:lent_4_sunday.intro");

    const ordoCanon = resolveCitationJump("Ordo Canon", null, {
      missalContext,
    });
    expect(ordoCanon.map((h) => h.nodeId)).toEqual([
      "roman-missal:ordo.canon.01_te_igitur_and_memento_living",
    ]);

    const ordoKyrie = resolveCitationJump("Ordo Kyrie", null, {
      missalContext,
    });
    expect(ordoKyrie[0].nodeId).toBe(
      "roman-missal:ordo.preparatory.03_introit_and_kyrie",
    );

    const ordoLastGospel = resolveCitationJump("Missal Last Gospel", null, {
      missalContext,
    });
    expect(ordoLastGospel[0].nodeId).toBe(
      "roman-missal:ordo.concluding.03_last_gospel",
    );

    const diesIrae = resolveCitationJump("Dies irae", null, { missalContext });
    expect(diesIrae[0].nodeId).toBe("roman-missal:votive.requiem.sequence_01");

    const stabat = resolveCitationJump("Stabat Mater", null, { missalContext });
    expect(stabat[0].nodeId).toBe(
      "roman-missal:sancti.09_15_seven_sorrows_bvm.sequence_01",
    );

    const lauda = resolveCitationJump("Lauda, Sion", null, { missalContext });
    expect(lauda[0].nodeId).toBe("roman-missal:corpus_christi.sequence_01");

    const veni = resolveCitationJump("Veni Sancte Spiritus", null, {
      missalContext,
    });
    expect(veni[0].nodeId).toBe("roman-missal:pentecost.sequence_01");

    const victimae = resolveCitationJump("Victimae paschali", null, {
      missalContext,
    });
    expect(victimae[0].nodeId).toBe("roman-missal:easter_sunday.sequence_01");

    const directCanon = resolveCitationJump(
      "roman-missal:corpus_christi.gospel",
      null,
      { missalContext },
    );
    expect(directCanon).toHaveLength(1);
    expect(directCanon[0].nodeId).toBe("roman-missal:corpus_christi.gospel");
    expect(directCanon[0].label).toBe("Feast of Corpus Christi: Gospel");

    const missingDirect = resolveCitationJump(
      "roman-missal:does_not_exist.gospel",
      null,
      { missalContext },
    );
    expect(missingDirect).toEqual([]);
  });

  it("loads roman-missal TOC/routes lazily only for Missal jump queries", async () => {
    const calls: string[] = [];
    const fixtures = {
      ...createExtendedFixtureMap(),
      "/data/toc/roman-missal.json": MISSAL_JUMP_TOC,
      "/data/routes/roman-missal.json": MISSAL_JUMP_ROUTES,
    };
    const client = createDataClient({
      baseUrl: "/data/",
      fetchFn: createMockFetch(fixtures, calls),
    });

    await resolveCitationJumpWithClient("John 6:54", client);
    expect(calls.some((u) => u.includes("roman-missal"))).toBe(false);

    const missalHits = await resolveCitationJumpWithClient(
      "Missal Aug 15",
      client,
    );
    expect(missalHits[0].nodeId).toBe(
      "roman-missal:sancti.08_15_assumption_bvm.introit",
    );
    expect(calls).toContain("/data/toc/roman-missal.json");
    expect(calls).toContain("/data/routes/roman-missal.json");
  });
});
