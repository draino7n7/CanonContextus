import { describe, expect, it } from "vitest";
import globalCss from "../styles/global.css?raw";
import tokensCss from "../styles/tokens.css?raw";

interface RgbColor {
  r: number;
  g: number;
  b: number;
}

function extractThemeBlock(css: string, selectorHeader: string): string {
  const normalized = css.replace(/\r\n/g, "\n");
  const escaped = selectorHeader.replace(/[.*+?^${}()|[\]\\]/g, "\\$&");
  const match = new RegExp(`${escaped}\\s*\\{([\\s\\S]*?)\\}`, "m").exec(
    normalized,
  );
  if (!match || !match[1]) {
    throw new Error(`Could not locate CSS theme block for "${selectorHeader}".`);
  }
  return match[1];
}

function parseTokenMap(blockBody: string): Map<string, string> {
  const map = new Map<string, string>();
  const propPattern = /(--[a-z0-9-]+)\s*:\s*([^;]+);/gi;
  let match: RegExpExecArray | null = propPattern.exec(blockBody);
  while (match !== null) {
    const key = match[1].trim();
    const val = match[2].trim();
    map.set(key, val);
    match = propPattern.exec(blockBody);
  }
  return map;
}

function parseHexColor(hex: string): RgbColor {
  const clean = hex.trim().replace(/^#/, "");
  if (!/^[0-9a-f]{6}$/i.test(clean)) {
    throw new Error(`Expected 6-digit hex color, received "${hex}".`);
  }
  return {
    r: Number.parseInt(clean.slice(0, 2), 16),
    g: Number.parseInt(clean.slice(2, 4), 16),
    b: Number.parseInt(clean.slice(4, 6), 16),
  };
}

function compositeColorOver(colorValue: string, backgroundHex: string): RgbColor {
  const trimmed = colorValue.trim();
  if (trimmed.startsWith("#")) {
    return parseHexColor(trimmed);
  }
  const rgbaMatch =
    /^rgba?\(\s*(\d+)\s*,\s*(\d+)\s*,\s*(\d+)\s*(?:,\s*([0-9.]+)\s*)?\)$/i.exec(
      trimmed,
    );
  if (!rgbaMatch) {
    throw new Error(`Unsupported CSS color format "${colorValue}".`);
  }
  const fgR = Number.parseInt(rgbaMatch[1], 10);
  const fgG = Number.parseInt(rgbaMatch[2], 10);
  const fgB = Number.parseInt(rgbaMatch[3], 10);
  const alpha =
    rgbaMatch[4] !== undefined ? Number.parseFloat(rgbaMatch[4]) : 1;
  const bg = parseHexColor(backgroundHex);
  return {
    r: Math.round(fgR * alpha + bg.r * (1 - alpha)),
    g: Math.round(fgG * alpha + bg.g * (1 - alpha)),
    b: Math.round(fgB * alpha + bg.b * (1 - alpha)),
  };
}

function relativeLuminance(rgb: RgbColor): number {
  const linearize = (channel: number): number => {
    const srgb = channel / 255;
    return srgb <= 0.04045
      ? srgb / 12.92
      : ((srgb + 0.055) / 1.055) ** 2.4;
  };
  return (
    0.2126 * linearize(rgb.r) +
    0.7152 * linearize(rgb.g) +
    0.0722 * linearize(rgb.b)
  );
}

function contrastRatio(fg: RgbColor, bg: RgbColor): number {
  const l1 = relativeLuminance(fg);
  const l2 = relativeLuminance(bg);
  const lighter = Math.max(l1, l2);
  const darker = Math.min(l1, l2);
  return (lighter + 0.05) / (darker + 0.05);
}

function rgbDistance(a: RgbColor, b: RgbColor): number {
  return Math.hypot(a.r - b.r, a.g - b.g, a.b - b.b);
}

function requireToken(tokens: Map<string, string>, name: string): string {
  const value = tokens.get(name);
  if (!value) {
    throw new Error(`Missing required CSS custom property "${name}".`);
  }
  return value;
}

describe("Theme CSS Tokens & Contrast Hygiene", () => {
  const lightBlock = extractThemeBlock(tokensCss, ':root,\n[data-theme="light"]');
  const darkBlock = extractThemeBlock(tokensCss, '[data-theme="dark"]');
  const lightTokens = parseTokenMap(lightBlock);
  const darkTokens = parseTokenMap(darkBlock);

  it("declares native color-scheme for both light and dark themes", () => {
    expect(lightBlock).toMatch(/color-scheme:\s*light\s*;/);
    expect(darkBlock).toMatch(/color-scheme:\s*dark\s*;/);
  });

  it("removes all legacy pale-pink accents and hardcoded light-mode shadows", () => {
    const combinedCss = `${tokensCss}\n${globalCss}`.toLowerCase();
    for (const legacyPink of [
      "#e2828a",
      "#f19ea5",
      "#f3a4aa",
      "226, 130, 138",
    ]) {
      expect(combinedCss).not.toContain(legacyPink);
    }

    expect(globalCss).not.toContain("rgba(31, 26, 20");
    expect(globalCss).toContain("box-shadow: var(--shadow-card-active);");
    expect(globalCss).toContain("box-shadow: var(--shadow-drawer);");

    for (const tokens of [lightTokens, darkTokens]) {
      expect(requireToken(tokens, "--shadow-card-active")).not.toBe("");
      expect(requireToken(tokens, "--shadow-drawer")).not.toBe("");
    }
  });

  it("implements the Warm Ink and Burnished Gold dark palette with warm hue safety", () => {
    expect(requireToken(darkTokens, "--bg-canvas")).toBe("#121110");
    expect(requireToken(darkTokens, "--bg-inset")).toBe("#181614");
    expect(requireToken(darkTokens, "--bg-surface")).toBe("#1d1b18");
    expect(requireToken(darkTokens, "--bg-elevated")).toBe("#26231f");
    expect(requireToken(darkTokens, "--accent-primary")).toBe("#d8a657");
    expect(requireToken(darkTokens, "--accent-primary-hover")).toBe("#e6b86a");
    expect(requireToken(darkTokens, "--focus-ring")).toBe("#e6b86a");
    expect(requireToken(darkTokens, "--work-douay")).toBe("#c97a53");
    expect(requireToken(darkTokens, "--work-baltimore")).toBe("#7daea3");
    expect(requireToken(darkTokens, "--work-trent")).toBe("#d8a657");
    expect(requireToken(darkTokens, "--work-ccc")).toBe("#89b482");
    expect(requireToken(darkTokens, "--work-missal")).toBe("#b49272");
    expect(requireToken(darkTokens, "--missal-rubric")).toBe("#e67353");
    expect(requireToken(darkTokens, "--status-pd-text")).toBe("#a3c99c");
    expect(requireToken(darkTokens, "--status-ext-text")).toBe("#e8bf78");
    expect(requireToken(darkTokens, "--status-err-text")).toBe("#e58b73");

    // Warm dark accents must maintain strict R > G > B so no magenta/pink shift appears.
    for (const warmToken of [
      "--accent-primary",
      "--accent-primary-hover",
      "--work-douay",
      "--work-trent",
      "--work-missal",
      "--missal-rubric",
      "--status-ext-text",
      "--status-err-text",
    ]) {
      const rgb = parseHexColor(requireToken(darkTokens, warmToken));
      expect(rgb.r).toBeGreaterThan(rgb.g);
      expect(rgb.g).toBeGreaterThan(rgb.b);
    }

    // Ensure --accent-primary and --accent-gold remain visually distinct in dark theme.
    const darkPrimary = parseHexColor(requireToken(darkTokens, "--accent-primary"));
    const darkSecondary = parseHexColor(requireToken(darkTokens, "--accent-gold"));
    expect(requireToken(darkTokens, "--accent-gold")).not.toBe(
      requireToken(darkTokens, "--accent-primary"),
    );
    expect(rgbDistance(darkPrimary, darkSecondary)).toBeGreaterThanOrEqual(80);

    // Ensure focused verses, search marks, and brand mark stay cohesive in dark theme.
    expect(globalCss).toContain('[data-theme="dark"] .brand-mark');
    expect(globalCss).toContain('[data-theme="dark"] .study-node--focused');
    expect(globalCss).toContain('[data-theme="dark"] .jump-search__mark');
  });

  it("satisfies WCAG AAA primary prose and WCAG AA UI/badge contrast in both themes", () => {
    for (const [themeName, tokens] of [
      ["light", lightTokens],
      ["dark", darkTokens],
    ] as const) {
      const surfaceHex = requireToken(tokens, "--bg-surface");
      const elevatedHex = requireToken(tokens, "--bg-elevated");
      const insetHex = requireToken(tokens, "--bg-inset");
      const surfaceRgb = parseHexColor(surfaceHex);
      const elevatedRgb = parseHexColor(elevatedHex);

      const primaryText = parseHexColor(requireToken(tokens, "--text-primary"));
      expect(
        contrastRatio(primaryText, surfaceRgb),
        `${themeName} --text-primary on --bg-surface`,
      ).toBeGreaterThanOrEqual(7.0);
      expect(
        contrastRatio(primaryText, elevatedRgb),
        `${themeName} --text-primary on --bg-elevated`,
      ).toBeGreaterThanOrEqual(7.0);

      for (const uiToken of [
        "--text-secondary",
        "--text-muted",
        "--accent-primary",
        "--accent-gold",
        "--work-douay",
        "--work-baltimore",
        "--work-trent",
        "--work-ccc",
        "--work-missal",
        "--missal-rubric",
      ]) {
        const fg = parseHexColor(requireToken(tokens, uiToken));
        expect(
          contrastRatio(fg, surfaceRgb),
          `${themeName} ${uiToken} on --bg-surface`,
        ).toBeGreaterThanOrEqual(4.5);
        expect(
          contrastRatio(fg, elevatedRgb),
          `${themeName} ${uiToken} on --bg-elevated`,
        ).toBeGreaterThanOrEqual(4.5);
      }

      const accentFill = parseHexColor(requireToken(tokens, "--accent-primary"));
      const accentHoverFill = parseHexColor(
        requireToken(tokens, "--accent-primary-hover"),
      );
      const textOnAccent = parseHexColor(
        requireToken(tokens, "--text-on-accent"),
      );
      expect(
        contrastRatio(textOnAccent, accentFill),
        `${themeName} --text-on-accent on --accent-primary`,
      ).toBeGreaterThanOrEqual(7.0);
      expect(
        contrastRatio(textOnAccent, accentHoverFill),
        `${themeName} --text-on-accent on --accent-primary-hover`,
      ).toBeGreaterThanOrEqual(7.0);

      // Highlighted prose and mark highlights
      const highlightBg = compositeColorOver(
        requireToken(tokens, "--bg-highlight"),
        surfaceHex,
      );
      expect(
        contrastRatio(primaryText, highlightBg),
        `${themeName} --text-primary on --bg-highlight`,
      ).toBeGreaterThanOrEqual(7.0);

      // Versification pill on chapter banner inset background
      const goldText = parseHexColor(requireToken(tokens, "--accent-gold"));
      const versificationBg = compositeColorOver(
        requireToken(tokens, "--accent-gold-soft"),
        insetHex,
      );
      expect(
        contrastRatio(goldText, versificationBg),
        `${themeName} .versification-pill contrast`,
      ).toBeGreaterThanOrEqual(4.5);

      // Active link badge on surface
      const activeBadgeBg = compositeColorOver(
        requireToken(tokens, "--accent-primary-soft"),
        surfaceHex,
      );
      expect(
        contrastRatio(
          parseHexColor(requireToken(tokens, "--accent-primary")),
          activeBadgeBg,
        ),
        `${themeName} active badge contrast`,
      ).toBeGreaterThanOrEqual(4.5);

      // Status badges on surface and elevated
      for (const [bgKey, textKey] of [
        ["--status-pd-bg", "--status-pd-text"],
        ["--status-ext-bg", "--status-ext-text"],
        ["--status-err-bg", "--status-err-text"],
      ] as const) {
        const statusFg = parseHexColor(requireToken(tokens, textKey));
        for (const baseBg of [surfaceHex, elevatedHex]) {
          const statusBg = compositeColorOver(
            requireToken(tokens, bgKey),
            baseBg,
          );
          expect(
            contrastRatio(statusFg, statusBg),
            `${themeName} ${textKey} on ${bgKey} (${baseBg})`,
          ).toBeGreaterThanOrEqual(4.5);
        }
      }
    }
  });
});
