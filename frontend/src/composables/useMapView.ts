// Whether the station map is laid over the page at full size: opened from
// the settings pane (showing the station's sea area) or by a click on the
// small map (centred on the station), closed by the map.

import { ref } from "vue";

const expanded = ref(false);
// True when the large map should centre on the selected station.
const centred = ref(false);

export function useMapView() {
  function openFullMap(onStation = false): void {
    centred.value = onStation;
    expanded.value = true;
  }

  function closeFullMap(): void {
    expanded.value = false;
  }

  return { expanded, centred, openFullMap, closeFullMap };
}
