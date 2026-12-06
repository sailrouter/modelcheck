// Which tab of the station pane is open: the station (map, description) or
// the local situation (SR.Intelligence's explanation). Shared, so the
// station tab's button can open the explanation.

import { ref } from "vue";

import { PANE_STATION, type PaneTab } from "../config";

const paneTab = ref<PaneTab>(PANE_STATION);

export function usePane() {
  return { paneTab };
}
