// The selection lives in the address too, so a copied link opens the same
// view: read once at start, written (without new history entries) on change.

import { watch } from "vue";

import { DEFAULT_STATION, PERIOD_DAYS, VIEW_EASY, VIEW_SCI } from "../config";
import { readUrlState, urlSearch } from "../utils/urlState";
import { useCatalogue } from "./useCatalogue";
import { rememberSearch, usePage } from "./usePage";
import { useSelection } from "./useSelection";

export function takeUrlState(): string {
  // A shared link's selection (checked against what exists); returns the
  // station to open: the link's, else DEFAULT_STATION, or the most recently
  // viewed one while the default is silent (then the server leaves it out).
  const url = readUrlState(location.search);
  const selection = useSelection();
  const catalogue = useCatalogue();
  if (url.days !== null && PERIOD_DAYS.includes(url.days)) selection.days.value = url.days;
  if (url.bucket !== null && url.bucket <= catalogue.buckets.value.length) selection.bucket.value = url.bucket;
  if (url.variable && catalogue.variables.value.has(url.variable)) selection.variable.value = url.variable;
  if (url.view === VIEW_SCI || url.view === VIEW_EASY) selection.setView(url.view);
  if (url.station && catalogue.stationsById.value.has(url.station)) return url.station;
  if (catalogue.stationsById.value.has(DEFAULT_STATION)) return DEFAULT_STATION;
  return catalogue.tracked.value[0] ?? DEFAULT_STATION;
}

export function installUrlSync(): void {
  const selection = useSelection();
  const { isAbout } = usePage();
  watch([selection.station, selection.variable, selection.days, selection.bucket, selection.view],
    ([station, variable, days, bucket, view]) => {
      if (!station) return;
      const search = urlSearch({ station: station.id, variable, days, bucket, view });
      rememberSearch(search);
      // The about page keeps its own address.
      if (!isAbout.value) history.replaceState(null, "", `${location.pathname}${search}`);
    });
}
