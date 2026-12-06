// Whether the window is phone-sized (MOBILE_MAX_PX or narrower): the page then
// shows its phone layout. Follows the window as it is resized or turned.

import { ref } from "vue";

import { MOBILE_MAX_PX } from "../config";

const query = typeof window.matchMedia === "function" ? window.matchMedia(`(max-width: ${MOBILE_MAX_PX}px)`) : null;
const narrow = ref(query?.matches ?? false);

function onChange(event: MediaQueryListEvent): void {
  narrow.value = event.matches;
}

query?.addEventListener("change", onChange);

export function useNarrow() {
  return { narrow };
}
