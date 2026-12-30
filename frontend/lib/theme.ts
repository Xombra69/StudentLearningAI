import { useSyncExternalStore } from "react";
import { SAVED } from "./apply-theme";

export type Theme = "dark" | "light";

const THEME_CHANGED = "theme-changed";

function follow(changed: () => void) {
  window.addEventListener(THEME_CHANGED, changed);
  return () => window.removeEventListener(THEME_CHANGED, changed);
}

const current = (): Theme =>
  document.documentElement.dataset.theme === "light" ? "light" : "dark";

export function useTheme() {
  return useSyncExternalStore<Theme>(follow, current, () => "dark");
}

export function setTheme(theme: Theme) {
  document.documentElement.dataset.theme = theme;
  try {
    localStorage.setItem(SAVED, theme);
  } catch {
    // Private windows can refuse. The theme then lasts until the page is closed
  }
  window.dispatchEvent(new Event(THEME_CHANGED));
}
