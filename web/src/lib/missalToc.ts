import {
  formatMissalFeastDate,
  formatMissalSeason,
} from "../components/renderers/RomanMissalRenderer";
import type { TocSectionEntry } from "../types/corpus";

const MONTH_FULL_NAMES = [
  "January",
  "February",
  "March",
  "April",
  "May",
  "June",
  "July",
  "August",
  "September",
  "October",
  "November",
  "December",
] as const;

const MONTH_SHORT_NAMES = [
  "Jan",
  "Feb",
  "Mar",
  "Apr",
  "May",
  "Jun",
  "Jul",
  "Aug",
  "Sep",
  "Oct",
  "Nov",
  "Dec",
] as const;

export interface MissalTocSubgroup {
  key: string;
  label: string;
  sections: TocSectionEntry[];
}

export interface MissalTocVolume {
  key: string;
  label?: string;
  subgroups: MissalTocSubgroup[];
  totalCount: number;
}

export interface MissalTocGroup {
  key: string;
  division: string;
  label: string;
  sections: TocSectionEntry[];
  volumes: MissalTocVolume[];
  totalCount: number;
}

const DIVISION_ORDER: readonly string[] = [
  "intro",
  "ordo",
  "tempora",
  "sancti",
  "commune",
  "votive",
];

const DIVISION_LABELS: Record<string, string> = {
  intro: "Introductory & Calendar",
  ordo: "Ordinary of the Mass",
  tempora: "Proper of the Season",
  sancti: "Proper of the Saints",
  commune: "Common of the Saints",
  votive: "Votive & Requiem Masses",
};

export function normalizeMissalSearchText(value: string): string {
  return value
    .normalize("NFD")
    .replace(/[\u0300-\u036f]/g, "")
    .toLowerCase()
    .replace(/\s+/g, " ")
    .trim();
}

function parseFeastMonthDay(
  raw?: string,
): { month: number; day: number } | null {
  if (!raw) {
    return null;
  }
  const trimmed = raw.trim();
  const numericMatch = /^(\d{2})-(\d{2})$/.exec(trimmed);
  if (numericMatch) {
    const month = Number.parseInt(numericMatch[1], 10);
    const day = Number.parseInt(numericMatch[2], 10);
    if (month >= 1 && month <= 12 && day >= 1 && day <= 31) {
      return { month, day };
    }
    return null;
  }

  const textMatch = /^([A-Za-z]+)\.?\s+(\d{1,2})$/.exec(trimmed);
  if (textMatch) {
    const monthToken = textMatch[1].toLowerCase();
    const day = Number.parseInt(textMatch[2], 10);
    const idx = MONTH_FULL_NAMES.findIndex(
      (name, i) =>
        name.toLowerCase() === monthToken ||
        MONTH_SHORT_NAMES[i].toLowerCase() === monthToken,
    );
    if (idx >= 0 && day >= 1 && day <= 31) {
      return { month: idx + 1, day };
    }
  }
  return null;
}

export function buildFeastDateSearchTokens(feastDate?: string): string[] {
  if (!feastDate) {
    return [];
  }
  const tokens = new Set<string>();
  const trimmed = feastDate.trim();
  if (trimmed) {
    tokens.add(normalizeMissalSearchText(trimmed));
  }
  const parsed = parseFeastMonthDay(trimmed);
  if (!parsed) {
    return Array.from(tokens);
  }
  const mm = String(parsed.month).padStart(2, "0");
  const dd = String(parsed.day).padStart(2, "0");
  const fullMonth = MONTH_FULL_NAMES[parsed.month - 1].toLowerCase();
  const shortMonth = MONTH_SHORT_NAMES[parsed.month - 1].toLowerCase();

  tokens.add(`${mm}-${dd}`);
  tokens.add(`${parsed.month}-${parsed.day}`);
  tokens.add(`${mm}/${dd}`);
  tokens.add(`${parsed.month}/${parsed.day}`);
  tokens.add(`${fullMonth} ${parsed.day}`);
  tokens.add(`${fullMonth} ${dd}`);
  tokens.add(`${shortMonth} ${parsed.day}`);
  tokens.add(`${shortMonth} ${dd}`);
  tokens.add(`${shortMonth}. ${parsed.day}`);
  tokens.add(`${parsed.day} ${fullMonth}`);
  tokens.add(`${parsed.day} ${shortMonth}`);
  return Array.from(tokens);
}

export function formatMissalTocDateLabel(
  feastDate?: string,
): { display: string; title?: string } | null {
  if (!feastDate) {
    return null;
  }
  const trimmed = feastDate.trim();
  if (!trimmed) {
    return null;
  }
  if (/^\d{2}-\d{2}$/.test(trimmed)) {
    const formatted = formatMissalFeastDate(trimmed);
    return {
      display: trimmed,
      title: formatted && formatted !== trimmed ? formatted : undefined,
    };
  }
  return { display: trimmed };
}

export function matchesMissalSectionQuery(
  sec: TocSectionEntry,
  rawQuery: string,
): boolean {
  const query = normalizeMissalSearchText(rawQuery);
  if (!query) {
    return true;
  }

  const haystacks: string[] = [
    sec.title,
    sec.mass_title ?? "",
    sec.breadcrumb,
    sec.chunk_id,
    sec.first_node_id,
    sec.latin_incipit ?? "",
    sec.liturgical_color ?? "",
    sec.liturgical_rank ?? "",
    sec.division_title ?? "",
    sec.season ?? "",
    formatMissalSeason(sec.season) ?? "",
    ...buildFeastDateSearchTokens(sec.feast_date),
  ];

  return haystacks.some((value) =>
    normalizeMissalSearchText(value).includes(query),
  );
}

function getTemporaSubgroupLabel(divisionTitle?: string): string {
  if (!divisionTitle) {
    return "Liturgical Season";
  }
  return divisionTitle.replace(/^The Proper of the Season:\s*/i, "").trim();
}

function getSanctiVolumeLabel(divisionTitle?: string): string {
  if (!divisionTitle) {
    return "Proper of the Saints";
  }
  const match = /^Proper of the Saints\s*\(([^)]+)\)\s*$/i.exec(divisionTitle);
  return match ? match[1].trim() : divisionTitle;
}

function getSanctiMonthLabel(
  sec: TocSectionEntry,
  divisionTitle: string,
): { monthKey: string; monthLabel: string } {
  const parsed = parseFeastMonthDay(sec.feast_date);
  if (!parsed) {
    return { monthKey: "other", monthLabel: "Other Feasts" };
  }
  const mm = String(parsed.month).padStart(2, "0");
  const fullMonth = MONTH_FULL_NAMES[parsed.month - 1];
  const isWinterSpring = /winter-spring/i.test(divisionTitle);
  const isSummerAutumn = /summer-autumn/i.test(divisionTitle);

  if (parsed.month === 11 && isWinterSpring) {
    return { monthKey: "11-late", monthLabel: "November (29-30)" };
  }
  if (parsed.month === 11 && isSummerAutumn) {
    return { monthKey: "11-early", monthLabel: "November (1-28)" };
  }
  return { monthKey: mm, monthLabel: fullMonth };
}

function inferDivision(sec: TocSectionEntry): string {
  if (sec.division && sec.division.trim().length > 0) {
    return sec.division.trim().toLowerCase();
  }
  const prefix = sec.chunk_id.split(".", 1)[0]?.toLowerCase() ?? "";
  if (DIVISION_ORDER.includes(prefix)) {
    return prefix;
  }
  return "other";
}

function buildTemporaVolumes(
  sections: readonly TocSectionEntry[],
): MissalTocVolume[] {
  const byTitle = new Map<string, TocSectionEntry[]>();
  for (const sec of sections) {
    const rawTitle = sec.division_title?.trim() || "Proper of the Season";
    const list = byTitle.get(rawTitle);
    if (list) {
      list.push(sec);
    } else {
      byTitle.set(rawTitle, [sec]);
    }
  }

  const subgroups: MissalTocSubgroup[] = [];
  for (const [rawTitle, items] of byTitle.entries()) {
    subgroups.push({
      key: `tempora:${normalizeMissalSearchText(rawTitle)}`,
      label: getTemporaSubgroupLabel(rawTitle),
      sections: items,
    });
  }

  if (subgroups.length <= 1) {
    return [];
  }
  return [
    {
      key: "tempora-volumes",
      subgroups,
      totalCount: sections.length,
    },
  ];
}

function buildSanctiVolumes(
  sections: readonly TocSectionEntry[],
): MissalTocVolume[] {
  const volumeOrder: string[] = [];
  const volumeMap = new Map<
    string,
    { label: string; months: Map<string, MissalTocSubgroup>; count: number }
  >();

  for (const sec of sections) {
    const rawTitle = sec.division_title?.trim() || "Proper of the Saints";
    let vol = volumeMap.get(rawTitle);
    if (!vol) {
      vol = {
        label: getSanctiVolumeLabel(rawTitle),
        months: new Map<string, MissalTocSubgroup>(),
        count: 0,
      };
      volumeMap.set(rawTitle, vol);
      volumeOrder.push(rawTitle);
    }
    const { monthKey, monthLabel } = getSanctiMonthLabel(sec, rawTitle);
    const fullSubKey = `sancti:${normalizeMissalSearchText(rawTitle)}:${monthKey}`;
    const existing = vol.months.get(fullSubKey);
    if (existing) {
      existing.sections.push(sec);
    } else {
      vol.months.set(fullSubKey, {
        key: fullSubKey,
        label: monthLabel,
        sections: [sec],
      });
    }
    vol.count += 1;
  }

  return volumeOrder.map((rawTitle) => {
    const vol = volumeMap.get(rawTitle)!;
    return {
      key: `sancti-vol:${normalizeMissalSearchText(rawTitle)}`,
      label: volumeOrder.length > 1 ? vol.label : undefined,
      subgroups: Array.from(vol.months.values()),
      totalCount: vol.count,
    };
  });
}

export function groupRomanMissalSections(
  sections: readonly TocSectionEntry[],
): MissalTocGroup[] {
  const buckets = new Map<
    string,
    { division: string; fallbackTitle?: string; sections: TocSectionEntry[] }
  >();

  for (const sec of sections) {
    const division = inferDivision(sec);
    const existing = buckets.get(division);
    if (existing) {
      existing.sections.push(sec);
    } else {
      buckets.set(division, {
        division,
        fallbackTitle: sec.division_title,
        sections: [sec],
      });
    }
  }

  const orderedKeys = [
    ...DIVISION_ORDER.filter((key) => buckets.has(key)),
    ...Array.from(buckets.keys()).filter((key) => !DIVISION_ORDER.includes(key)),
  ];

  return orderedKeys.map((division) => {
    const bucket = buckets.get(division)!;
    const label =
      DIVISION_LABELS[division] ?? bucket.fallbackTitle ?? "Additional Sections";
    const volumes =
      division === "tempora"
        ? buildTemporaVolumes(bucket.sections)
        : division === "sancti"
          ? buildSanctiVolumes(bucket.sections)
          : [];

    return {
      key: `missal-div:${division}`,
      division,
      label,
      sections: bucket.sections,
      volumes,
      totalCount: bucket.sections.length,
    };
  });
}
