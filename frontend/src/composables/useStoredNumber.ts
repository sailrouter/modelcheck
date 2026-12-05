// A number kept per browser (a pane's width, the list's height), or null.

import { ref, watch } from "vue";

export function useStoredNumber(key: string) {
  const saved = Number(localStorage.getItem(key));
  const value = ref<number | null>(saved > 0 ? saved : null);
  watch(value, (next) => {
    if (next !== null) localStorage.setItem(key, String(Math.round(next)));
  });
  return value;
}
