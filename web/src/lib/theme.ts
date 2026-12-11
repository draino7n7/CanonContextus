export type ThemeMode = "light" | "dark";

const THEME_STORAGE_KEY = "canon-contextus-theme";

function readStoredTheme(): ThemeMode | null {
  try {
    if (typeof window === "undefined" || !("localStorage" in window)) {
      return null;
    }
    const stored = window.localStorage.getItem(THEME_STORAGE_KEY);
    return stored === "light" || stored === "dark" ? stored : null;
  } catch {
    return null;
  }
}

export function getInitialTheme(): ThemeMode {
  return readStoredTheme() ?? "light";
}

export function persistTheme(theme: ThemeMode): void {
  try {
    if (typeof window !== "undefined" && "localStorage" in window) {
      window.localStorage.setItem(THEME_STORAGE_KEY, theme);
    }
  } catch {
    // Ignore storage errors in restricted browsing contexts.
  }
}

export function applyThemeToDocument(theme: ThemeMode): void {
  if (typeof document === "undefined") {
    return;
  }
  document.documentElement.dataset.theme = theme;
  document.documentElement.style.colorScheme = theme;
  const themeColorMeta = document.querySelector('meta[name="theme-color"]');
  if (themeColorMeta) {
    themeColorMeta.setAttribute(
      "content",
      theme === "dark" ? "#26231f" : "#7B1E26",
    );
  }
}
