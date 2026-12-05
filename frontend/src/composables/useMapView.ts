// Whether the station map is laid over the page at full size: opened from
// the map's own button or from the settings pane, closed by the map.

import { ref } from "vue";

const expanded = ref(false);

export function useMapView() {
  function openFullMap(): void {
    expanded.value = true;
  }

  function closeFullMap(): void {
    expanded.value = false;
  }

  return { expanded, openFullMap, closeFullMap };
}
