// Bright or dark: the `dark` class on <html> (set before the first paint by
// index.html), remembered per browser. Chart colours come from the theme's
// CSS variables and are read again whenever the theme changes.

import { computed, ref } from "vue";

import { THEME_BRIGHT, THEME_DARK, THEME_DARK_CLASS, THEME_STORAGE_KEY } from "../config";

const dark = ref(document.documentElement.classList.contains(THEME_DARK_CLASS));

export function useTheme() {
  function toggleTheme(): void {
    dark.value = !dark.value;
    document.documentElement.classList.toggle(THEME_DARK_CLASS, dark.value);
    localStorage.setItem(THEME_STORAGE_KEY, dark.value ? THEME_DARK : THEME_BRIGHT);
  }

  function cssColor(name: string): string {
    // A colour of the active theme (style.css); reading `dark` makes callers
    // inside computed() follow a theme switch.
    void dark.value;
    return getComputedStyle(document.documentElement).getPropertyValue(name).trim();
  }

  const isDark = computed(() => dark.value);

  return { isDark, toggleTheme, cssColor };
}
